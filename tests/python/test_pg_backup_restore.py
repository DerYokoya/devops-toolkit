import gzip
import subprocess

import pytest

from python.backup.pg_backup_restore import (
    create_backup,
    main,
    restore_backup,
    validate_archive,
)


def test_create_backup_streams_a_unique_custom_dump_into_gzip(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "python.backup.pg_backup_restore.shutil.which", lambda _: "pg_dump"
    )

    def run(_command, stdout, **_kwargs):
        stdout.write(b"custom dump bytes")
        return subprocess.CompletedProcess([], 0, stderr="")

    monkeypatch.setattr("python.backup.pg_backup_restore.subprocess.run", run)

    first = create_backup("app/db", tmp_path)
    second = create_backup("app/db", tmp_path)

    assert first != second
    assert first.name.startswith("app_db-")
    with gzip.open(first, "rb") as stream:
        assert stream.read() == b"custom dump bytes"


def test_create_backup_removes_partial_output_on_failure(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "python.backup.pg_backup_restore.shutil.which", lambda _: "pg_dump"
    )

    def run(_command, stdout, **_kwargs):
        stdout.write(b"partial")
        return subprocess.CompletedProcess([], 1, stderr="connection failed")

    monkeypatch.setattr("python.backup.pg_backup_restore.subprocess.run", run)

    with pytest.raises(RuntimeError, match="connection failed"):
        create_backup("appdb", tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_restore_streams_archive_and_enables_clean_only_when_requested(
    monkeypatch, tmp_path
):
    archive = tmp_path / "backup.dump.gz"
    with gzip.open(archive, "wb") as stream:
        stream.write(b"custom dump bytes")
    monkeypatch.setattr(
        "python.backup.pg_backup_restore.shutil.which", lambda _: "pg_restore"
    )
    captured = {}

    def run(command, stdin, **_kwargs):
        captured["command"] = command
        captured["payload"] = stdin.read()
        return subprocess.CompletedProcess([], 0, stderr="")

    monkeypatch.setattr("python.backup.pg_backup_restore.subprocess.run", run)

    restore_backup(archive, "testdb", clean=True)

    assert captured["payload"] == b"custom dump bytes"
    assert "--clean" in captured["command"] and "--if-exists" in captured["command"]
    assert "--dbname=testdb" in captured["command"]


def test_restore_reports_a_missing_archive(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "python.backup.pg_backup_restore.shutil.which", lambda _: "pg_restore"
    )

    with pytest.raises(FileNotFoundError, match="archive not found"):
        restore_backup(tmp_path / "missing.gz", "testdb")


def test_validate_archive_decompresses_before_listing(monkeypatch, tmp_path):
    archive = tmp_path / "backup.dump.gz"
    with gzip.open(archive, "wb") as stream:
        stream.write(b"custom dump bytes")
    monkeypatch.setattr(
        "python.backup.pg_backup_restore.shutil.which", lambda _: "pg_restore"
    )
    captured = {}

    def run(command, stdin, **_kwargs):
        captured["command"] = command
        captured["payload"] = stdin.read()
        return subprocess.CompletedProcess([], 0, stdout="", stderr="")

    monkeypatch.setattr("python.backup.pg_backup_restore.subprocess.run", run)

    validate_archive(archive)

    assert captured["command"] == ["pg_restore", "--list"]
    assert captured["payload"] == b"custom dump bytes"


def test_clean_restore_requires_explicit_confirmation(tmp_path):
    with pytest.raises(SystemExit) as exc:
        main(
            [
                "restore",
                str(tmp_path / "backup.dump.gz"),
                "--dbname",
                "testdb",
                "--clean",
            ]
        )
    assert exc.value.code == 2


def test_dry_run_is_supported_before_the_subcommand(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(
        "python.backup.pg_backup_restore.shutil.which", lambda _: "pg_dump"
    )

    result = main(
        [
            "--dry-run",
            "backup",
            "--dbname",
            "testdb",
            "--output-dir",
            str(tmp_path / "backups"),
        ]
    )

    assert result == 0
    assert "Dry run" in capsys.readouterr().out
    assert not (tmp_path / "backups").exists()
