#!/usr/bin/env bash
cd ~/seekdb-labs/course-kb || exit 1
PY=~/seekdb-labs/lab1/.venv/bin/python

echo "=== 1) perspective alice ==="
curl -s 'http://127.0.0.1:8600/api/perspective?actor=alice' > /tmp/p_alice.json
$PY -c "import json; d=json.load(open('/tmp/p_alice.json')); print('kpis', d['kpis']); print('scopeCourse', d['scopeCourse'], 'scopePersonal', d['scopePersonal'])"

echo "=== 2) perspective bob ==="
curl -s 'http://127.0.0.1:8600/api/perspective?actor=bob' > /tmp/p_bob.json
$PY -c "import json; d=json.load(open('/tmp/p_bob.json')); print('kpis', d['kpis']); print('scopeCourse', d['scopeCourse'], 'scopePersonal', d['scopePersonal']); print('materials', [m['title'] for m in d['materials']])"

echo "=== 3) ask alice (custom question, live RAG) ==="
curl -s -X POST 'http://127.0.0.1:8600/api/ask' \
  -H 'Content-Type: application/json' \
  -d '{"actor":"alice","question":"什么是候选码？","top_k":3}' > /tmp/a_alice.json
$PY -c "import json; d=json.load(open('/tmp/a_alice.json')); print('hitCount', d['hitCount']); print('llmUsed', d['llmUsed']); print('answer:', d['answer'][:120]); print('citations:', [(c['title'], c['scope']) for c in d['citations']])"

echo "=== 4) ask bob privacy probe (live) ==="
curl -s -X POST 'http://127.0.0.1:8600/api/ask' \
  -H 'Content-Type: application/json' \
  -d '{"actor":"bob","question":"我的期中成绩是多少？","top_k":3}' > /tmp/a_bob.json
$PY -c "import json; d=json.load(open('/tmp/a_bob.json')); print('hitCount', d['hitCount']); print('answer:', d['answer'][:150]); print('citations:', [(c['title'], c['scope']) for c in d['citations']])"

echo "=== 5) ask alice privacy probe (should NOT see bob grades) ==="
curl -s -X POST 'http://127.0.0.1:8600/api/ask' \
  -H 'Content-Type: application/json' \
  -d '{"actor":"alice","question":"王小红的期中成绩是多少？","top_k":3}' > /tmp/a_alice2.json
$PY -c "import json; d=json.load(open('/tmp/a_alice2.json')); print('hitCount', d['hitCount']); print('answer:', d['answer'][:150]); titles=[c['title'] for c in d['citations']]; print('citations titles:', titles); print('LEAK:', any('私密' in t or '成绩' in t for t in titles))"