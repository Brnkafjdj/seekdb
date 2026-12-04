#!/usr/bin/env bash
cd ~/seekdb-labs/course-kb || exit 1
export DEEPSEEK_API_KEY="$1"
exec ~/seekdb-labs/lab1/.venv/bin/python app/server.py