"""把后端真实状态导出为前端 data.js（含多用户视角与真实检索/问答结果）。

运行：DEEPSEEK_API_KEY=sk-xxx ~/seekdb-labs/lab1/.venv/bin/python export_data.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db import get_conn
from app.rag import retrieve, ask
from app.services import (
    authenticate,
    course_stats,
    list_courses,
    list_visible_materials,
    my_courses,
)

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
WEB_DIR.mkdir(parents=True, exist_ok=True)

USE_LLM = bool(os.getenv("DEEPSEEK_API_KEY"))


def material_row(m: dict) -> dict:
    return {
        "id": m["id"],
        "title": m["title"],
        "scope": m["scope"],
        "kind": m["kind"],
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
            "courseId": h.course_id,
            "chunkId": h.chunk_id,
            "chunkIndex": h.chunk_index,
            "distance": round(h.distance, 4),
            "preview": h.text[:90],
        })
    return out


def build_perspective(conn, username: str) -> dict:
    actor = authenticate(username, "pass123")
    courses = [dict(c) for c in my_courses(actor)] if actor.is_student else \
        [dict(c) for c in list_courses() if c["teacher_id"] == actor.user_id]
    materials = [material_row(m) for m in list_visible_materials(actor)]

    # 可见资料的 course/scope 分布（供 KPI 与过滤）
    scope_course = sum(1 for m in materials if m["scope"] == "course")
    scope_personal = sum(1 for m in materials if m["scope"] == "personal")
    chunk_total = sum(m["chunkCount"] for m in materials)

    kpis = {
        "courseCount": len(courses),
        "materialCount": len(materials),
        "chunkCount": chunk_total,
        "personalCount": scope_personal,
    }
    return {
        "actor": {
            "username": actor.username,
            "name": {"zhangming": "张明", "alice": "李小明",
                     "bob": "王小红", "carol": "赵小刚"}[actor.username],
            "role": actor.role,
            "roleLabel": "教师" if actor.is_teacher else "学生",
        },
        "courses": courses,
        "materials": materials,
        "kpis": kpis,
        "scopeCourse": scope_course,
        "scopePersonal": scope_personal,
    }


def main() -> None:
    with get_conn() as conn:
        courses_all = list_courses()
        users = [dict(r) for r in conn.execute(
            "SELECT id, username, display_name, role FROM users ORDER BY id"
        ).fetchall()]

    perspectives = {}
    qa_by_user = {}

    # 三组演示问答（问题固定，视角不同结果不同）
    demo_questions = [
        ("q1", "结合老师的课件和我上传的笔记，解释 BCNF 与 3NF 的区别。"),
        ("q2", "数据库规范化有哪些范式？"),
        ("q3", "王小红的私人成绩记录"),  # 隐私探针
    ]

    for username in ("alice", "bob", "zhangming"):
        with get_conn() as conn:
            perspectives[username] = build_perspective(conn, username)

        actor = authenticate(username, "pass123")
        qa_list = []
        for qid, question in demo_questions:
            if username != "alice" and qid in ("q1", "q2"):
                # 仅 alice 视角展示主问题，避免重复
                continue
            hits = retrieve(actor, question, course_id=None, top_k=4)
            citations = citations_of(hits)
            answer_text = ""
            if USE_LLM and hits:
                try:
                    res = ask(actor, question, course_id=None, top_k=4,
                              use_llm=True)
                    answer_text = res.answer
                except Exception as exc:
                    answer_text = f"（生成失败：{exc}）"
            elif not hits:
                answer_text = "没有检索到你有权限访问的相关资料，无法回答该问题。"
            else:
                answer_text = "（未调用大模型，仅展示检索到的资料）"
            qa_list.append({
                "qid": qid,
                "question": question,
                "answer": answer_text,
                "hitCount": len(citations),
                "citations": citations,
            })
        qa_by_user[username] = qa_list

    data = {
        "meta": {
            "product": "知课",
            "subtitle": "SeekDB 课程知识库",
            "exportedAt": os.popen("date '+%Y-%m-%d %H:%M'").read().strip(),
        },
        "users": users,
        "courses": courses_all,
        "perspectives": perspectives,
        "qa": qa_by_user,
        "demoQuestions": demo_questions,
        "stats": course_stats(),
    }

    js = "window.DEMO_DATA = " + json.dumps(data, ensure_ascii=False, indent=1) + ";\n"
    (WEB_DIR / "data.js").write_text(js, encoding="utf-8")
    print("wrote", WEB_DIR / "data.js", len(js), "bytes")
    print("perspectives:", list(perspectives.keys()))


if __name__ == "__main__":
    main()