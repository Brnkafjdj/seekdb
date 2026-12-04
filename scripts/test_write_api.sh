#!/usr/bin/env bash
cd ~/seekdb-labs/course-kb || exit 1
PY=~/seekdb-labs/lab1/.venv/bin/python
B=http://127.0.0.1:8600

echo "=== 0) 初始：alice / bob / carol 视角 ==="
for u in alice bob carol; do
  curl -s "$B/api/perspective?actor=$u" > /tmp/p_$u.json
  echo -n "  $u: "; $PY -c "import json;d=json.load(open('/tmp/p_$u.json'));print('courses', d['kpis']['courseCount'], 'materials', d['kpis']['materialCount'])"
done

echo "=== 1) carol 选 CS201（容量 2，当前 1/2，应成功）==="
curl -s -X POST "$B/api/enroll" -H 'Content-Type: application/json' \
  -d '{"actor":"carol","course_id":1}'
echo

echo "=== 2) bob 也选 CS201（此时 2/2 已满，应失败 CourseFullError）==="
curl -s -X POST "$B/api/enroll" -H 'Content-Type: application/json' \
  -d '{"actor":"bob","course_id":1}'
echo

echo "=== 3) alice 未选 CS202，强行上传 CS202 资料（应 NotEnrolledError）==="
curl -s -X POST "$B/api/upload" -H 'Content-Type: application/json' \
  -d '{"actor":"alice","course_id":2,"scope":"personal","kind":"note","title":"非法笔记","filename":"x.txt","content":"test"}'
echo

echo "=== 4) alice 在 CS201 上传个人笔记（应成功）==="
curl -s -X POST "$B/api/upload" -H 'Content-Type: application/json' \
  -d '{"actor":"alice","course_id":1,"scope":"personal","kind":"note","title":"考前冲刺笔记","filename":"cram.txt","content":"冲刺要点：BCNF 要求所有函数依赖左部都是候选码；3NF 只约束非主属性。"}'
echo

echo "=== 5) carol 选课后视角（应多出 CS201 及其课程资料可见）==="
curl -s "$B/api/perspective?actor=carol" > /tmp/p_carol2.json
$PY -c "import json;d=json.load(open('/tmp/p_carol2.json'));print('kpis', d['kpis']);print('scopeCourse', d['scopeCourse'], 'scopePersonal', d['scopePersonal'])"

echo "=== 6) carol 退课 CS201（释放名额）==="
curl -s -X POST "$B/api/drop" -H 'Content-Type: application/json' \
  -d '{"actor":"carol","course_id":1}'
echo

echo "=== 7) 清理：删除 alice 刚上传的笔记 ==="
MID=$(curl -s -X POST "$B/api/upload" -H 'Content-Type: application/json' \
  -d '{"actor":"alice","course_id":1,"scope":"personal","kind":"note","title":"待删笔记","filename":"del.txt","content":"删除我"}' | $PY -c 'import sys,json;print(json.load(sys.stdin)["material_id"])')
echo "  uploaded mid=$MID"
curl -s -X POST "$B/api/delete-material" -H 'Content-Type: application/json' \
  -d "{\"actor\":\"alice\",\"material_id\":$MID}"
echo