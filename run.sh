#!/usr/bin/env bash
# 在 course-kb 项目下运行脚本的统一入口
# 复用 lab1 的 venv（已装好 pyseekdb / sentence-transformers）
cd ~/seekdb-labs/course-kb || exit 1
exec ~/seekdb-labs/lab1/.venv/bin/python "$@"