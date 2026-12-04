import json
import urllib.request
import urllib.parse

BASE = "http://127.0.0.1:8600"


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=30) as r:
        return json.loads(r.read().decode())


def post(path, body):
    data = json.dumps(body).encode()
    req = urllib.request.Request(BASE + path, data=data,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())


results = []

def check(name, cond, extra=""):
    results.append((name, cond, extra))
    print(("PASS " if cond else "FAIL ") + name + ("  " + str(extra) if extra else ""))


# 0. health
h = get("/api/health")
check("health", h.get("ok") is True)

# 1. create temp course
st, res = post("/api/create-course", {
    "actor": "zhangming", "code": "CS999", "title": "临时测试课",
    "capacity": 30, "description": "temp"})
check("create course", st == 200 and res.get("ok"), res)
cid = res.get("course_id")

# 2. update course
st, res = post("/api/update-course", {
    "actor": "zhangming", "course_id": cid,
    "title": "临时测试课-改", "capacity": 40, "description": "desc2"})
check("update course", st == 200 and res.get("ok"), res)
c = res.get("course") or {}
check("update course title", c.get("title") == "临时测试课-改", c.get("title"))
check("update course capacity", c.get("capacity") == 40, c.get("capacity"))

# 3. verify in meta
meta = get("/api/meta")
found = [x for x in meta["courses"] if x["id"] == cid]
check("course in meta after edit", found and found[0]["title"] == "临时测试课-改")

# 4. permission: student cannot update course
st, res = post("/api/update-course", {
    "actor": "alice", "course_id": cid, "title": "hack"})
check("student cannot update course (400)", st == 400, res)

# 5. delete temp course
st, res = post("/api/delete-course", {"actor": "zhangming", "course_id": cid})
check("delete course", st == 200 and res.get("ok"), res)
meta = get("/api/meta")
check("course gone after delete", all(x["id"] != cid for x in meta["courses"]))

# 6. material content read
orig = get("/api/material-content?actor=alice&material_id=4")
check("material content readable", orig.get("ok") and orig.get("text"), orig.get("error"))
orig_text = orig.get("text", "")

# 7. material title edit (title only)
st, res = post("/api/update-material", {
    "actor": "alice", "material_id": 4, "title": "我的学习笔记（已编辑）"})
check("update material title", st == 200 and res.get("ok"), res)
p = get("/api/perspective?actor=alice")
mat = [m for m in p["materials"] if m["id"] == 4]
check("material title changed", mat and mat[0]["title"] == "我的学习笔记（已编辑）",
      mat[0]["title"] if mat else None)

# 8. material content edit (reindex)
st, res = post("/api/update-material", {
    "actor": "alice", "material_id": 4,
    "title": "我的学习笔记（已编辑）",
    "content": "这是新的笔记内容，讨论函数依赖与 BCNF。数据库规范化很重要。"})
check("update material content", st == 200 and res.get("ok"), res)

# 9. restore original
st, res = post("/api/update-material", {
    "actor": "alice", "material_id": 4,
    "title": "我的学习笔记", "content": orig_text})
check("restore material", st == 200 and res.get("ok"), res)

# 10. profile display name
st, res = post("/api/profile", {
    "actor": "alice", "display_name": "李小明测试",
    "current_password": "pass123", "new_password": ""})
check("profile update name", st == 200 and res.get("ok"), res)
p = get("/api/perspective?actor=alice")
check("perspective shows new name", p["actor"]["name"] == "李小明测试", p["actor"]["name"])

# 11. profile wrong password
st, res = post("/api/profile", {
    "actor": "alice", "display_name": "x", "current_password": "wrongpw"})
check("profile wrong password rejected", st == 400, res)

# 12. restore name
st, res = post("/api/profile", {
    "actor": "alice", "display_name": "李小明",
    "current_password": "pass123"})
check("restore name", st == 200 and res.get("ok"), res)
p = get("/api/perspective?actor=alice")
check("name restored", p["actor"]["name"] == "李小明", p["actor"]["name"])

# 13. delete material permission: alice cannot delete teacher material 1
st, res = post("/api/delete-material", {"actor": "alice", "material_id": 1})
check("student cannot delete teacher material (400)", st == 400, res)

# 14. password change round-trip
st, res = post("/api/profile", {
    "actor": "bob", "display_name": None,
    "current_password": "pass123", "new_password": "newpass123"})
check("password change", st == 200 and res.get("ok"), res)
st, res = post("/api/login", {"username": "bob", "password": "newpass123"})
check("login with new password", st == 200 and res.get("ok"), res)
st, res = post("/api/login", {"username": "bob", "password": "pass123"})
check("old password rejected", st == 401, res)
# restore bob password
st, res = post("/api/profile", {
    "actor": "bob", "current_password": "newpass123", "new_password": "pass123"})
check("restore bob password", st == 200 and res.get("ok"), res)

print("\nSUMMARY: %d/%d passed" % (sum(1 for _, c, _ in results if c), len(results)))
fails = [n for n, c, _ in results if not c]
if fails:
    print("FAILED:", fails)
