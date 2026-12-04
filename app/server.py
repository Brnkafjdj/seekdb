"""知课 HTTP 服务（仅用 Python 标准库，无第三方依赖）。

功能：
  GET  /api/health                    -> {"ok": true}
  GET  /api/meta                      -> 用户、课程、示例问题
  GET  /api/perspective?actor=alice   -> 该身份的可见资料 / KPI / 课程
  POST /api/ask                       -> 实时 RAG 问答（真实检索 + LLM）

POST /api/ask 请求体：
  {"actor": "alice", "question": "...", "course_id": null, "top_k": 4}

启动：
  ~/seekdb-labs/lab1/.venv/bin/python app/server.py
默认端口 8600；DEEPSEEK_API_KEY 未设置时只返回检索结果不调 LLM。
"""
from __future__ import annotations

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.db import get_conn                      # noqa: E402
from app.authz import load_actor                 # noqa: E402
from app.errors import AuthError                 # noqa: E402
from app.rag import ask, retrieve                # noqa: E402
from app.services import (                       # noqa: E402
    authenticate,
    course_stats,
    create_course,
    delete_course,
    delete_material,
    drop,
    enroll,
    get_course,
    list_courses,
    list_visible_materials,
    my_courses,
    read_material_content,
    update_course,
    update_material,
    update_profile,
    upload_material,
)

WEB_DIR = ROOT / "web"
PORT = int(os.environ.get("PORT", "8600"))

DEMO_QUESTIONS = [
    ("q1", "结合老师的课件和我上传的笔记，解释 BCNF 与 3NF 的区别。"),
    ("q2", "数据库规范化有哪些范式？"),
    ("q3", "王小红的私人成绩记录"),
]

KIND_LABEL = {"lecture": "讲义", "syllabus": "大纲", "note": "笔记", "other": "资料"}
NAME_MAP = {"zhangming": "张明", "alice": "李小明", "bob": "王小红", "carol": "赵小刚"}


def material_row(m: dict) -> dict:
    return {
        "id": m["id"],
        "title": m["title"],
        "scope": m["scope"],
        "kind": m["kind"],
        "kindLabel": KIND_LABEL.get(m["kind"], "资料"),
        "courseCode": m["course_code"],
        "courseTitle": m["course_title"],
        "ownerName": m["owner_name"],
        "chunkCount": m["chunk_count"],
        "sizeBytes": m["size_bytes"],
        "indexed": m["indexed"],
    }


def citations_of(hits) -> list[dict]:
    out = []
    for h in hits:
        out.append({
            "materialId": h.material_id,
            "title": h.title,
            "scope": h.scope,
            "scopeLabel": "课程资料" if h.scope == "course" else "个人资料",
            "courseId": h.course_id,
            "courseCode": h.course_code,
            "courseTitle": h.course_title,
            "ownerName": h.owner_name,
            "kind": h.kind,
            "kindLabel": KIND_LABEL.get(h.kind, "资料"),
            "createdAt": h.created_at,
            "chunkId": h.chunk_id,
            "chunkIndex": h.chunk_index,
            "distance": round(h.distance, 4),
            "preview": h.text[:90],
        })
    return out


def perspective(username: str) -> dict:
    with get_conn() as conn:
        actor = load_actor(conn, username)
        if actor is None:
            raise AuthError(f"用户不存在：{username}")
        dn = conn.execute(
            "SELECT display_name FROM users WHERE id = ?", (actor.user_id,)
        ).fetchone()
        display_name = (dn["display_name"] if dn
                        else NAME_MAP.get(actor.username, actor.username))
        if actor.is_teacher:
            courses = [dict(c) for c in list_courses()
                       if c["teacher_id"] == actor.user_id]
        else:
            courses = [dict(c) for c in my_courses(actor)]
        materials = [material_row(m) for m in list_visible_materials(actor)]

    scope_course = sum(1 for m in materials if m["scope"] == "course")
    scope_personal = sum(1 for m in materials if m["scope"] == "personal")
    chunk_total = sum(m["chunkCount"] for m in materials)

    return {
        "actor": {
            "user_id": actor.user_id,
            "username": actor.username,
            "name": display_name,
            "role": actor.role,
            "roleLabel": "教师" if actor.is_teacher else "学生",
        },
        "courses": courses,
        "materials": materials,
        "kpis": {
            "courseCount": sum(1 for c in courses if c.get("status", "active") != "dropped"),
            "materialCount": len(materials),
            "chunkCount": chunk_total,
            "personalCount": scope_personal,
        },
        "scopeCourse": scope_course,
        "scopePersonal": scope_personal,
    }


def meta() -> dict:
    with get_conn() as conn:
        users = [dict(r) for r in conn.execute(
            "SELECT id, username, display_name, role FROM users ORDER BY id"
        ).fetchall()]
    return {
        "product": "知课",
        "subtitle": "SeekDB 课程知识库",
        "users": users,
        "courses": list_courses(),
        "demoQuestions": DEMO_QUESTIONS,
        "stats": course_stats(),
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "ZhikeAPI/1.0"

    def _send(self, code: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length == 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_OPTIONS(self):  # CORS 预检
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path == "/api/health":
            self._send(200, {"ok": True})
            return
        if path == "/api/meta":
            self._send(200, meta())
            return
        if path == "/api/perspective":
            username = (qs.get("actor") or ["alice"])[0]
            try:
                self._send(200, perspective(username))
            except Exception as exc:
                self._send(400, {"error": str(exc)})
            return
        if path == "/api/material-content":
            username = (qs.get("actor") or ["alice"])[0]
            material_id = int((qs.get("material_id") or ["0"])[0])
            try:
                actor = self._actor(username)
                text = read_material_content(actor, material_id)
                self._send(200, {"ok": True, "text": text})
            except Exception as exc:
                self._send(400, {"error": f"{type(exc).__name__}: {exc}"})
            return

        # 静态文件
        self._serve_static(path)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        body = self._read_json()

        if path == "/api/login":
            self._handle_login(body)
            return
        if path == "/api/ask":
            self._handle_ask(body)
            return
        if path == "/api/enroll":
            self._handle_enroll(body)
            return
        if path == "/api/drop":
            self._handle_drop(body)
            return
        if path == "/api/upload":
            self._handle_upload(body)
            return
        if path == "/api/delete-material":
            self._handle_delete_material(body)
            return
        if path == "/api/create-course":
            self._handle_create_course(body)
            return
        if path == "/api/update-course":
            self._handle_update_course(body)
            return
        if path == "/api/delete-course":
            self._handle_delete_course(body)
            return
        if path == "/api/update-material":
            self._handle_update_material(body)
            return
        if path == "/api/profile":
            self._handle_profile(body)
            return
        self._send(404, {"error": "not found"})

    def _handle_login(self, body):
        username = (body.get("username") or "").strip()
        password = body.get("password") or ""
        if not username or not password:
            self._send(400, {"error": "username 与 password 不能为空"})
            return
        try:
            with get_conn() as conn:
                actor = authenticate(username, password)
                dn = conn.execute(
                    "SELECT display_name FROM users WHERE id = ?",
                    (actor.user_id,),
                ).fetchone()
            display_name = (dn["display_name"] if dn
                            else NAME_MAP.get(actor.username, actor.username))
            self._send(200, {
                "ok": True,
                "actor": {
                    "user_id": actor.user_id,
                    "username": actor.username,
                    "name": display_name,
                    "role": actor.role,
                    "roleLabel": "教师" if actor.is_teacher else "学生",
                },
            })
        except Exception as exc:
            self._send(401, {"error": f"{type(exc).__name__}: {exc}"})

    def _actor(self, username):
        # 登录端已校验密码；后续请求按用户名装载操作者。
        # 演示态无签名 token（见报告「已知边界」），生产应换签名会话。
        with get_conn() as conn:
            actor = load_actor(conn, username)
        if actor is None:
            raise AuthError(f"用户不存在：{username}")
        return actor

    def _handle_ask(self, body):
        username = body.get("actor", "alice")
        question = (body.get("question") or "").strip()
        course_id = body.get("course_id")
        top_k = int(body.get("top_k", 4))
        if not question:
            self._send(400, {"error": "question 不能为空"})
            return
        try:
            actor = self._actor(username)
            use_llm = bool(os.getenv("DEEPSEEK_API_KEY"))
            result = ask(actor, question, course_id=course_id,
                         top_k=top_k, use_llm=use_llm)
            self._send(200, {
                "question": question,
                "answer": result.answer,
                "llmUsed": result.llm_used,
                "error": result.error,
                "hitCount": len(result.hits),
                "citations": citations_of(result.hits),
            })
        except Exception as exc:
            self._send(500, {"error": f"{type(exc).__name__}: {exc}"})

    def _handle_enroll(self, body):
        username = body.get("actor", "alice")
        course_id = int(body.get("course_id", 0))
        try:
            actor = self._actor(username)
            enroll(actor, course_id)
            self._send(200, {"ok": True, "course_id": course_id})
        except Exception as exc:
            self._send(400, {"error": f"{type(exc).__name__}: {exc}"})

    def _handle_drop(self, body):
        username = body.get("actor", "alice")
        course_id = int(body.get("course_id", 0))
        try:
            actor = self._actor(username)
            drop(actor, course_id)
            self._send(200, {"ok": True, "course_id": course_id})
        except Exception as exc:
            self._send(400, {"error": f"{type(exc).__name__}: {exc}"})

    def _handle_upload(self, body):
        username = body.get("actor", "alice")
        course_id = int(body.get("course_id", 0))
        scope = body.get("scope", "personal")
        kind = body.get("kind", "note")
        title = (body.get("title") or "").strip()
        filename = (body.get("filename") or "note.txt").strip()
        content = (body.get("content") or "").encode("utf-8")
        if not title or not content:
            self._send(400, {"error": "title 与 content 不能为空"})
            return
        try:
            actor = self._actor(username)
            mid = upload_material(actor, course_id, scope, kind, title,
                                  filename, content)
            self._send(200, {"ok": True, "material_id": mid})
        except Exception as exc:
            self._send(400, {"error": f"{type(exc).__name__}: {exc}"})

    def _handle_delete_material(self, body):
        username = body.get("actor", "alice")
        material_id = int(body.get("material_id", 0))
        try:
            actor = self._actor(username)
            delete_material(actor, material_id)
            self._send(200, {"ok": True, "material_id": material_id})
        except Exception as exc:
            self._send(400, {"error": f"{type(exc).__name__}: {exc}"})

    def _handle_create_course(self, body):
        username = body.get("actor", "zhangming")
        code = (body.get("code") or "").strip()
        title = (body.get("title") or "").strip()
        capacity = int(body.get("capacity", 0))
        description = body.get("description", "")
        if not code or not title or capacity <= 0:
            self._send(400, {"error": "code/title/capacity 不能为空"})
            return
        try:
            actor = self._actor(username)
            cid = create_course(actor, code, title, capacity, description)
            self._send(200, {"ok": True, "course_id": cid})
        except Exception as exc:
            self._send(400, {"error": f"{type(exc).__name__}: {exc}"})

    def _handle_update_course(self, body):
        username = body.get("actor", "zhangming")
        course_id = int(body.get("course_id", 0))
        title = body.get("title")
        capacity = body.get("capacity")
        description = body.get("description")
        try:
            actor = self._actor(username)
            course = update_course(
                actor, course_id,
                title=title,
                capacity=(int(capacity) if capacity not in (None, "") else None),
                description=description,
            )
            self._send(200, {"ok": True, "course": course})
        except Exception as exc:
            self._send(400, {"error": f"{type(exc).__name__}: {exc}"})

    def _handle_delete_course(self, body):
        username = body.get("actor", "zhangming")
        course_id = int(body.get("course_id", 0))
        try:
            actor = self._actor(username)
            delete_course(actor, course_id)
            self._send(200, {"ok": True, "course_id": course_id})
        except Exception as exc:
            self._send(400, {"error": f"{type(exc).__name__}: {exc}"})

    def _handle_update_material(self, body):
        username = body.get("actor", "alice")
        material_id = int(body.get("material_id", 0))
        title = body.get("title")
        content = body.get("content")
        try:
            actor = self._actor(username)
            info = update_material(actor, material_id,
                                   title=title, content=content)
            self._send(200, {"ok": True, "material": info})
        except Exception as exc:
            self._send(400, {"error": f"{type(exc).__name__}: {exc}"})

    def _handle_profile(self, body):
        username = body.get("actor")
        if not username:
            self._send(400, {"error": "actor 不能为空"})
            return
        display_name = body.get("display_name")
        current_password = body.get("current_password")
        new_password = body.get("new_password")
        try:
            actor = self._actor(username)
            info = update_profile(
                actor,
                display_name=display_name,
                current_password=current_password,
                new_password=new_password,
            )
            self._send(200, {"ok": True, "profile": {
                "user_id": info["user_id"],
                "username": info["username"],
                "name": info["display_name"],
                "role": info["role"],
                "roleLabel": "教师" if info["role"] == "teacher" else "学生",
            }})
        except Exception as exc:
            self._send(400, {"error": f"{type(exc).__name__}: {exc}"})

    def _serve_static(self, path: str) -> None:
        if path in ("/", "/index.html"):
            path = "/index.html"
        rel = path.lstrip("/")
        target = (WEB_DIR / rel).resolve()
        # 防目录穿越
        if not str(target).startswith(str(WEB_DIR.resolve())):
            self._send(403, {"error": "forbidden"})
            return
        if not target.is_file():
            self._send(404, {"error": "not found"})
            return
        data = target.read_bytes()
        ctype = "text/html; charset=utf-8" if target.suffix == ".html" else (
            "text/css; charset=utf-8" if target.suffix == ".css" else
            "application/javascript; charset=utf-8"
        )
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        sys.stderr.write("[zhike] %s\n" % (fmt % args))


def main() -> None:
    print(f"知课服务启动：http://127.0.0.1:{PORT}")
    print(f"  DEEPSEEK_API_KEY 已设置：{bool(os.getenv('DEEPSEEK_API_KEY'))}")
    print(f"  静态目录：{WEB_DIR}")
    httpd = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
