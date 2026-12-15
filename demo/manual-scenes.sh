#!/usr/bin/env bash
# Scenes 1-2 of the demo, run manually with styled output for recording.
#
# Each command is printed in blue before it runs, so the video shows a clean,
# readable command line. Run this FIRST, record, then run:
#   bash demo/recording-script.sh --from 3
#
# Prerequisite: bash demo/setup_demo.sh (already done if demo-data/ exists).

BLUE='\033[1;34m'
CYAN='\033[1;36m'
DIM='\033[2m'
RESET='\033[0m'

header() {
    printf '\n%s%s%s\n' "$CYAN" "$1" "$RESET"
    sleep 1
}

cmd() {
    printf '%s$ %s%s\n' "$BLUE" "$1" "$RESET"
    sleep 1
    eval "$1"
    sleep 3
}

clear
header "SCENE 1 — Intro"
# Devops Toolkit: 20 small scripts that replace manual,
# error-prone ops tasks (backups, monitoring, log analysis, file cleanup).
cmd "ls"
cmd "head -40 README.md"

header "SCENE 2 — Terminal UI"
# Every script is also reachable from a terminal UI.
# Dry run first, real run behind a confirmation.
cmd "python3 python/launcher/toolkit_tui.py --list"

printf '%s$ python3 python/launcher/toolkit_tui.py%s\n' "$BLUE" "$RESET"
printf '%s(In the UI: select log_analyzer.py, type demo-data/logs/app.log, press r, then q)%s\n' "$DIM" "$RESET"
sleep 1
python3 python/launcher/toolkit_tui.py
sleep 2

printf '\n%sDone — now run: bash demo/recording-script.sh --from 3%s\n' "$CYAN" "$RESET"
