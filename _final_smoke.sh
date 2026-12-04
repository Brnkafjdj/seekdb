#!/usr/bin/env bash
cd ~/seekdb-labs/course-kb || exit 1
PY=~/seekdb-labs/lab1/.venv/bin/python
B=http://127.0.0.1:8600

echo "=== 1. 服务健康 ==="
curl -s $B/api/health; echo

echo "=== 2. 登录接口 ==="
curl -s -X POST $B/api/login -H 'Content-Type: application/json' \
  -d '{"username":"alice","password":"pass123"}' > /tmp/final_login.json
$PY -c "import json;d=json.load(open('/tmp/final_login.json'));print('ok',d.get('ok'),'actor',d.get('actor',{}).get('name'))"

echo "=== 3. 隐私探针（alice 问 bob 成绩，应 LEAK=False）==="
curl -s -X POST $B/api/ask -H 'Content-Type: application/json' \
  -d '{"actor":"alice","question":"王小红的期中成绩是多少？","top_k":3}' > /tmp/final_ask.json
$PY -c "
import json
d=json.load(open('/tmp/final_ask.json'))
titles=[c['title'] for c in d['citations']]
leak=any('私密' in t or '成绩' in t for t in titles)
print('LEAK:', leak, '| citations:', titles)
"