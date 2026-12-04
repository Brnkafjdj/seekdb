#!/usr/bin/env bash
cd ~/seekdb-labs/course-kb || exit 1
PY=~/seekdb-labs/lab1/.venv/bin/python
B=http://127.0.0.1:8600

for i in $(seq 1 12); do
  if curl -s --max-time 2 $B/api/health >/dev/null 2>&1; then break; fi
  sleep 1
done

echo "=== 回归：全部接口冒烟 ==="
bash scripts/test_api.sh 2>&1 | grep -E 'kpis|scopeCourse|hitCount|answer:|LEAK|==='
echo
echo "=== 写接口回归（干净数据上重跑一轮）==="
bash scripts/test_write_api.sh 2>&1 | grep -E '===|ok|error|kpis|scopeCourse'