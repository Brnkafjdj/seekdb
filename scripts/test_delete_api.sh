#!/usr/bin/env bash
cd ~/seekdb-labs/course-kb || exit 1
PY=~/seekdb-labs/lab1/.venv/bin/python
B=http://127.0.0.1:8600

# 等服务器就绪
for i in $(seq 1 10); do
  if curl -s --max-time 2 $B/api/health >/dev/null 2>&1; then break; fi
  sleep 1
done

echo "=== 删除测试：alice 删除自己上传的 mid=7 ==="
curl -s -X POST "$B/api/delete-material" -H 'Content-Type: application/json' \
  -d '{"actor":"alice","material_id":7}'
echo

echo "=== 越权测试：alice 删除教师的课程资料 mid=1（应 PermissionError）==="
curl -s -X POST "$B/api/delete-material" -H 'Content-Type: application/json' \
  -d '{"actor":"alice","material_id":1}'
echo

echo "=== 越权测试：bob 删除 alice 的笔记 mid=6（应 PermissionError）==="
curl -s -X POST "$B/api/delete-material" -H 'Content-Type: application/json' \
  -d '{"actor":"bob","material_id":6}'
echo

echo "=== 最终视角确认 ==="
for u in alice bob carol; do
  curl -s "$B/api/perspective?actor=$u" > /tmp/pf_$u.json
  echo -n "  $u: "; $PY -c "import json;d=json.load(open('/tmp/pf_$u.json'));print('courses',d['kpis']['courseCount'],'materials',d['kpis']['materialCount'],'chunks',d['kpis']['chunkCount'])"
done