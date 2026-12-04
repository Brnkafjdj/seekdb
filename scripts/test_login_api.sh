#!/usr/bin/env bash
cd ~/seekdb-labs/course-kb || exit 1
PY=~/seekdb-labs/lab1/.venv/bin/python
B=http://127.0.0.1:8600

for i in $(seq 1 12); do
  if curl -s --max-time 2 $B/api/health >/dev/null 2>&1; then break; fi
  sleep 1
done

echo "=== 登录成功（alice / pass123）==="
curl -s -X POST "$B/api/login" -H 'Content-Type: application/json' \
  -d '{"username":"alice","password":"pass123"}' > /tmp/login_ok.json
$PY -c "import json;d=json.load(open('/tmp/login_ok.json'));print('ok=',d.get('ok'),'actor=',d.get('actor'))"

echo "=== 登录失败（错误密码）==="
curl -s -X POST "$B/api/login" -H 'Content-Type: application/json' \
  -d '{"username":"alice","password":"wrong"}' > /tmp/login_bad.json
$PY -c "import json;d=json.load(open('/tmp/login_bad.json'));print('error=',d.get('error'))"

echo "=== 登录失败（不存在用户）==="
curl -s -X POST "$B/api/login" -H 'Content-Type: application/json' \
  -d '{"username":"nobody","password":"x"}' > /tmp/login_nb.json
$PY -c "import json;d=json.load(open('/tmp/login_nb.json'));print('error=',d.get('error'))"

echo "=== 教师登录（zhangming）==="
curl -s -X POST "$B/api/login" -H 'Content-Type: application/json' \
  -d '{"username":"zhangming","password":"pass123"}' > /tmp/login_t.json
$PY -c "import json;d=json.load(open('/tmp/login_t.json'));print('ok=',d.get('ok'),'role=',d['actor']['role'],'name=',d['actor']['name'])"