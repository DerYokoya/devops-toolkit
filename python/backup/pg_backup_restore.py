#!/usr/bin/env python3
"""Create compressed PostgreSQL dumps and restore them with pg_restore."""

import argparse
import gzip
import logging
import re
import shutil
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

LOGGER = logging.getLogger("pg_backup_restore")
DEFAULT_TIMEOUT = 300.0


def safe_database_name(database):
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", database).strip("._-")
    return cleaned or "database"


def create_backup(database, output_dir, timeout=DEFAULT_TIMEOUT):
    """Create and return a unique gzip-compressed custom-format dump."""
    executable = shutil.which("pg_dump")
    if executable is None:
        raise FileNotFoundError("pg_dump was not found on PATH")
    if timeout <= 0:
        raise ValueError("timeout must be greater than zero")
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime(  # noqa: UP017 -- Python 3.10 support
        "%Y%m%dT%H%M%S.%fZ"
    )
    filename = (
        f"{safe_database_name(database)}-{timestamp}-{uuid.uuid4().hex[:8]}.dump.gz"
    )
    destination = output_dir / filename
    command = [
        executable,
        "--format=custom",
        "--no-owner",
        "--no-acl",
        f"--dbname={database}",
    ]

    try:
        with gzip.open(destination, "wb") as compressed:
            result = subprocess.run(
                command,
                stdout=compressed,
                stderr=subprocess.PIPE,
                text=True,
                timeout=timeout,
                check=False,
            )
        if result.returncode:
            raise RuntimeError(
                f"pg_dump failed with status {result.returncode}: "
                f"{result.stderr.strip() or 'no error details'}"
            )
    except subprocess.TimeoutExpired as exc:
        destination.unlink(missing_ok=True)
        raise TimeoutError(f"pg_dump timed out after {timeout:g} seconds") from exc
    except (OSError, RuntimeError):
        destination.unlink(missing_ok=True)
        raise
    return destination


def restore_backup(archive, database, timeout=DEFAULT_TIMEOUT, clean=False):
    """Restore a compressed custom-format dump into an existing database."""
    executable = shutil.which("pg_restore")
    if executable is None:
        raise FileNotFoundError("pg_restore was not found on PATH")
    if not archive.is_file():
        raise FileNotFoundError(f"backup archive not found: {archive}")
    if timeout <= 0:
        raise ValueError("timeout must be greater than zero")

    command = [
        executable,
        "--no-owner",
        "--no-acl",
        f"--dbname={database}",
    ]
    if clean:
        command.extend(("--clean", "--if-exists"))

    try:
        with gzip.open(archive, "rb") as compressed:
            result = subprocess.run(
                command,
                stdin=compressed,
                stderr=subprocess.PIPE,
                text=True,
                timeout=timeout,
                check=False,
            )
    except subprocess.TimeoutExpired as exc:
        raise TimeoutError(f"pg_restore timed out after {timeout:g} seconds") from exc
    except (OSError, gzip.BadGzipFile, EOFError):
        raise
    if result.returncode:
        raise RuntimeError(
            f"pg_restore failed with status {result.returncode}: "
            f"{result.stderr.strip() or 'no error details'}"
        )


def validate_archive(archive, timeout=DEFAULT_TIMEOUT):
    executable = shutil.which("pg_restore")
    if executable is None:
        raise FileNotFoundError("pg_restore was not found on PATH")
    if not archive.is_file():
        raise FileNotFoundError(f"backup archive not found: {archive}")
    try:
        with gzip.open(archive, "rb") as compressed:
            result = subprocess.run(
                [executable, "--list"],
                stdin=compressed,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
    except subprocess.TimeoutExpired as exc:
        raise TimeoutError(f"pg_restore timed out after {timeout:g} seconds") from exc
    if result.returncode:
        raise RuntimeError(
            f"pg_restore could not read the archive: "
            f"{result.stderr.strip() or 'no error details'}"
        )


def positive_timeout(value):
    try:
        timeout = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("timeout must be a positive number") from exc
    if timeout <= 0:
        raise argparse.ArgumentTypeError("timeout must be a positive number")
    return timeout


def build_parser():
    parser = argparse.ArgumentParser(
        description="Create compressed PostgreSQL dumps and restore them on demand.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""examples:
  python3 python/backup/pg_backup_restore.py backup --dbname appdb --output-dir /backups
  python3 python/backup/pg_backup_restore.py restore /backups/appdb.dump.gz --dbname testdb
  python3 python/backup/pg_backup_restore.py restore appdb.dump.gz --dbname testdb --clean --yes
  python3 python/backup/pg_backup_restore.py --dry-run restore appdb.dump.gz --dbname testdb

Connection settings are read from standard libpq variables such as PGHOST, PGPORT,
PGUSER, and PGPASSWORD. A restore target database must already exist.
""",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="validate and show the operation without changing data",
    )
    subparsers = parser.add_subparsers(dest="action", required=True)

    backup_parser = subparsers.add_parser("backup", help="create a compressed dump")
    backup_parser.add_argument("--dbname", required=True, help="database name")
    backup_parser.add_argument(
        "--output-dir",
        required=True,
        type=Path,
        help="directory for the compressed dump",
    )
    backup_parser.add_argument(
        "--timeout",
        type=positive_timeout,
        default=DEFAULT_TIMEOUT,
        help="subprocess timeout in seconds",
    )

    restore_parser = subparsers.add_parser("restore", help="restore a compressed dump")
    restore_parser.add_argument(
        "archive", type=Path, help="gzip-compressed pg_dump custom archive"
    )
    restore_parser.add_argument(
        "--dbname", required=True, help="existing target database"
    )
    restore_parser.add_argument(
        "--timeout",
        type=positive_timeout,
        default=DEFAULT_TIMEOUT,
        help="subprocess timeout in seconds",
    )
    restore_parser.add_argument(
        "--clean",
        action="store_true",
        help="drop matching objects before recreating them",
    )
    restore_parser.add_argument(
        "--yes", action="store_true", help="confirm the destructive --clean restore"
    )
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.ERROR, format="%(levelname)s: %(message)s")

    if args.action == "restore" and args.clean and not args.yes:
        parser.error("--clean removes existing objects; pass --yes to confirm")
    if args.action == "restore" and args.yes and not args.clean:
        parser.error("--yes is only valid with --clean")

    try:
        if args.action == "backup":
            if args.dry_run:
                if shutil.which("pg_dump") is None:
                    raise FileNotFoundError("pg_dump was not found on PATH")
                print(
                    f"Dry run: would create a compressed dump of {args.dbname} "
                    f"in {args.output_dir}."
                )
                return 0
            destination = create_backup(args.dbname, args.output_dir, args.timeout)
            print(f"Backup created: {destination}")
        else:
            if args.dry_run:
                validate_archive(args.archive, args.timeout)
                action = "cleanly restore" if args.clean else "restore"
                print(
                    f"Dry run: archive is valid; would {action} "
                    f"{args.archive} into {args.dbname}."
                )
                return 0
            restore_backup(args.archive, args.dbname, args.timeout, args.clean)
            print(f"Restore completed: {args.archive} -> {args.dbname}")
    except (FileNotFoundError, OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        LOGGER.error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
