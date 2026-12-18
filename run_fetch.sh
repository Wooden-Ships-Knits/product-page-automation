#!/bin/bash
# Wrapper so cron runs the fetch jobs from the correct directory with the venv.
# All output (and errors) are appended to cron_fetch.log in the project folder.

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"

cd "$PROJECT_DIR" || exit 1
"$PROJECT_DIR/venv/bin/python" cron_fetch.py >> "$PROJECT_DIR/cron_fetch.log" 2>&1
