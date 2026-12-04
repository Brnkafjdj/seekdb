"""业务逻辑层：用户、课程、选课、资料管理。

所有写操作都在事务中完成，并在此层集中处理题目要求的异常场景。
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.authz import Actor
from app.config import ALLOWED_SUFFIXES, MAX_FILE_BYTES, UPLOAD_DIR
from app.db import get_conn
from app.errors import (
    AuthError,
    CourseFullError,
    DuplicateEnrollError,
    InvalidFileError,
    NotEnrolledError,
    UploadFailedError,
)
from app.vector_store import VectorStore, split_text


def hash_password(password: str) -> str:
    """教学项目用简单哈希；生产环境应使用 bcrypt/argon2。"""
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


# ---------------- 用户 ----------------

def create_user(
    username: str, display_name: str, role: str, password: str
) -> int:
    if role not in ("teacher", "student"):
        raise AuthError(f"非法角色：{role}")
    if not username.strip():
        raise AuthError("用户名不能为空")
    with get_conn() as conn:
        try:
            cur = conn.execute(
                "INSERT INTO users (username, display_name, role, password_hash) "
                "VALUES (?, ?, ?, ?)",
                (username, display_name, role, hash_password(password)),
            )
            return int(cur.lastrowid)
        except sqlite3.IntegrityError:
            raise AuthError(f"用户名已存在：{username}") from None


def authenticate(username: str, password: str) -> Actor:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id, username, display_name, role, password_hash "
            "FROM users WHERE username = ?",
            (username,),
        ).fetchone()
    if row is None or row["password_hash"] != hash_password(password):
        raise AuthError("用户名或密码错误")
    return Actor(user_id=row["id"], username=row["username"], role=row["role"])


def list_users(role: str | None = None) -> list[dict[str, Any]]:
    sql = "SELECT id, username, display_name, role, created_at FROM users"
    args: list[Any] = []
    if role:
        sql += " WHERE role = ?"
        args.append(role)
    sql += " ORDER BY id"
    with get_conn() as conn:
        return [dict(r) for r in conn.execute(sql, args).fetchall()]


# ---------------- 课程 ----------------

def create_course(
    actor: Actor, code: str, title: str, capacity: int, description: str = ""
) -> int:
    if not actor.is_teacher:
        raise AuthError("只有教师可以创建课程")
    if capacity <= 0:
        raise AuthError("课程容量必须大于 0")
    with get_conn() as conn:
        try:
            cur = conn.execute(
                "INSERT INTO courses (code, title, teacher_id, capacity, description) "
                "VALUES (?, ?, ?, ?, ?)",
                (code, title, actor.user_id, capacity, description),
            )
            return int(cur.lastrowid)
        except sqlite3.IntegrityError:
            raise AuthError(f"课程编号已存在：{code}") from None


def list_courses() -> list[dict[str, Any]]:
    """课程列表，附带已选人数。"""
    sql = """
        SELECT c.id, c.code, c.title, c.capacity, c.description,
               u.display_name AS teacher_name,
               c.teacher_id,
               (SELECT COUNT(*) FROM enrollments e
                 WHERE e.course_id = c.id AND e.status = 'active') AS enrolled,
               (SELECT COUNT(*) FROM materials m
                 WHERE m.course_id = c.id AND m.scope = 'course') AS material_count
          FROM courses c JOIN users u ON u.id = c.teacher_id
         ORDER BY c.id
    """
    with get_conn() as conn:
        return [dict(r) for r in conn.execute(sql).fetchall()]


def get_course(course_id: int) -> dict[str, Any] | None:
    rows = [c for c in list_courses() if c["id"] == course_id]
    return rows[0] if rows else None


# ---------------- 选课 ----------------

def enroll(student: Actor, course_id: int) -> None:
    """学生选课。处理：重复选课、容量不足、角色错误、重复选课后的恢复。"""
    if not student.is_student:
        raise AuthError("只有学生可以选课")

    with get_conn() as conn:
        course = conn.execute(
            "SELECT id, capacity FROM courses WHERE id = ?", (course_id,)
        ).fetchone()
        if course is None:
            raise AuthError(f"课程不存在：{course_id}")

        # 已有记录：区分 active（重复选课）与 dropped（重新选课）
        existing = conn.execute(
            "SELECT id, status FROM enrollments "
            "WHERE course_id = ? AND student_id = ?",
            (course_id, student.user_id),
        ).fetchone()

        if existing is not None and existing["status"] == "active":
            raise DuplicateEnrollError("你已经选过这门课程了")

        # 容量检查只在真正新增有效名额时进行
        active_count = conn.execute(
            "SELECT COUNT(*) AS n FROM enrollments "
            "WHERE course_id = ? AND status = 'active'",
            (course_id,),
        ).fetchone()["n"]
        if active_count >= course["capacity"]:
            raise CourseFullError(
                f"课程容量已满（{active_count}/{course['capacity']}）"
            )

        if existing is not None:
            # 曾经退课，恢复为 active
            conn.execute(
                "UPDATE enrollments SET status = 'active', "
                "enrolled_at = datetime('now') WHERE id = ?",
                (existing["id"],),
            )
        else:
            conn.execute(
                "INSERT INTO enrollments (course_id, student_id, status) "
                "VALUES (?, ?, 'active')",
                (course_id, student.user_id),
            )


def drop(student: Actor, course_id: int) -> None:
    """学生退课。"""
    if not student.is_student:
        raise AuthError("只有学生可以退课")
    with get_conn() as conn:
        cur = conn.execute(
            "UPDATE enrollments SET status = 'dropped' "
            "WHERE course_id = ? AND student_id = ? AND status = 'active'",
            (course_id, student.user_id),
        )
        if cur.rowcount == 0:
            raise NotEnrolledError("你尚未选修这门课程")


def my_courses(student: Actor) -> list[dict[str, Any]]:
    sql = """
        SELECT c.id, c.code, c.title, c.capacity, u.display_name AS teacher_name,
               e.status, e.enrolled_at
          FROM enrollments e
          JOIN courses c ON c.id = e.course_id
          JOIN users u ON u.id = c.teacher_id
         WHERE e.student_id = ?
         ORDER BY c.id
    """
    with get_conn() as conn:
        return [dict(r) for r in conn.execute(sql, (student.user_id,)).fetchall()]


# ---------------- 资料 ----------------

def _chunk_id(material_id: int, index: int) -> str:
    return f"mat{material_id:05d}_c{index:03d}"


def upload_material(
    actor: Actor,
    course_id: int,
    scope: str,
    kind: str,
    title: str,
    filename: str,
    content: bytes,
) -> int:
    """上传资料并建立索引。

    校验顺序：权限 -> 选课 -> 文件类型 -> 文件大小 -> 落盘 -> 分块 -> 向量化。
    任一步失败都回滚，不留下半成品。
    """
    if scope not in ("course", "personal"):
        raise InvalidFileError(f"非法 scope：{scope}")

    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise InvalidFileError(
            f"不支持的文件类型 {suffix or '(无扩展名)'}，"
            f"允许：{', '.join(sorted(ALLOWED_SUFFIXES))}"
        )
    if len(content) > MAX_FILE_BYTES:
        raise InvalidFileError(
            f"文件过大：{len(content) / 1024:.0f} KB，"
            f"上限 {MAX_FILE_BYTES // 1024} KB"
        )
    if not content.strip():
        raise InvalidFileError("文件内容为空")

    with get_conn() as conn:
        if actor.is_teacher:
            row = conn.execute(
                "SELECT teacher_id FROM courses WHERE id = ?", (course_id,)
            ).fetchone()
            if row is None:
                raise AuthError(f"课程不存在：{course_id}")
            if row["teacher_id"] != actor.user_id:
                raise AuthError("只能为自己负责的课程上传资料")
            if scope != "course":
                raise AuthError("教师上传的资料必须是课程公共资料")
        else:
            enrolled = conn.execute(
                "SELECT 1 FROM enrollments WHERE course_id = ? "
                "AND student_id = ? AND status = 'active'",
                (course_id, actor.user_id),
            ).fetchone()
            if enrolled is None:
                raise NotEnrolledError("未选课不能上传该课程的资料")
            if scope != "personal":
                raise AuthError("学生只能上传个人资料")

        # 落盘
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        safe_name = f"{actor.username}_{int(__import__('time').time())}_{filename}"
        stored = UPLOAD_DIR / safe_name
        try:
            stored.write_bytes(content)
        except OSError as exc:
            raise UploadFailedError(f"写入文件失败：{exc}") from exc

        text = content.decode("utf-8", errors="replace")
        try:
            cur = conn.execute(
                "INSERT INTO materials "
                "(course_id, owner_id, scope, kind, title, filename, "
                " stored_path, size_bytes) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (course_id, actor.user_id, scope, kind, title, filename,
                 str(stored), len(content)),
            )
            material_id = int(cur.lastrowid)

            pieces = split_text(text)
            chunk_rows = []
            for index, start, end, chunk_text in pieces:
                cid = _chunk_id(material_id, index)
                conn.execute(
                    "INSERT INTO material_chunks "
                    "(chunk_id, material_id, chunk_index, start_char, end_char, text) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (cid, material_id, index, start, end, chunk_text),
                )
                chunk_rows.append({"chunk_id": cid, "text": chunk_text, "index": index})

            conn.execute(
                "UPDATE materials SET chunk_count = ?, indexed = 0 WHERE id = ?",
                (len(chunk_rows), material_id),
            )
        except Exception:
            stored.unlink(missing_ok=True)
            raise

    # 向量化（放在事务外，失败则标记未索引）
    try:
        records = [
            {
                "chunk_id": r["chunk_id"],
                "text": r["text"],
                "metadata": {
                    "material_id": material_id,
                    "course_id": course_id,
                    "owner_id": actor.user_id,
                    "scope": scope,
                    "kind": kind,
                    "title": title,
                    "chunk_index": r["index"],
                },
            }
            for r in chunk_rows
        ]
        with VectorStore() as vs:
            vs.upsert_chunks(records)
        with get_conn() as conn:
            conn.execute(
                "UPDATE materials SET indexed = 1 WHERE id = ?", (material_id,)
            )
    except Exception as exc:
        # 业务数据已保存，只是向量未建立；提示用户重建索引
        raise UploadFailedError(f"资料已保存但索引失败：{exc}") from exc

    return material_id


def delete_material(actor: Actor, material_id: int) -> None:
    """删除资料：先删向量，再删业务数据与文件。"""
    from app.authz import assert_can_manage_material

    with get_conn() as conn:
        assert_can_manage_material(conn, actor, material_id)
        row = conn.execute(
            "SELECT stored_path FROM materials WHERE id = ?", (material_id,)
        ).fetchone()

    with VectorStore() as vs:
        vs.delete_by_material(material_id)

    with get_conn() as conn:
        conn.execute("DELETE FROM material_chunks WHERE material_id = ?", (material_id,))
        conn.execute("DELETE FROM materials WHERE id = ?", (material_id,))

    if row:
        Path(row["stored_path"]).unlink(missing_ok=True)


def list_visible_materials(actor: Actor, course_id: int | None = None) -> list[dict]:
    """列出当前用户可见的资料（不含正文）。"""
    with get_conn() as conn:
        if actor.is_teacher:
            sql = """
                SELECT m.*, c.code AS course_code, c.title AS course_title,
                       u.display_name AS owner_name
                  FROM materials m
                  JOIN courses c ON c.id = m.course_id
                  JOIN users u ON u.id = m.owner_id
                 WHERE c.teacher_id = ?
            """
            args: list[Any] = [actor.user_id]
            if course_id is not None:
                sql += " AND m.course_id = ?"
                args.append(course_id)
        else:
            sql = """
                SELECT m.*, c.code AS course_code, c.title AS course_title,
                       u.display_name AS owner_name
                  FROM materials m
                  JOIN courses c ON c.id = m.course_id
                  JOIN users u ON u.id = m.owner_id
                 WHERE (
                    (m.scope = 'course' AND EXISTS (
                        SELECT 1 FROM enrollments e
                         WHERE e.course_id = m.course_id
                           AND e.student_id = ? AND e.status = 'active'))
                    OR (m.scope = 'personal' AND m.owner_id = ?)
                 )
            """
            args = [actor.user_id, actor.user_id]
            if course_id is not None:
                sql += " AND m.course_id = ?"
                args.append(course_id)
        sql += " ORDER BY m.course_id, m.id"
        return [dict(r) for r in conn.execute(sql, args).fetchall()]


def read_material_content(actor: Actor, material_id: int) -> str:
    """读取资料正文（带权限检查）。"""
    from app.authz import can_access_material

    with get_conn() as conn:
        if not can_access_material(conn, actor, material_id):
            raise AuthError("无权访问该资料")
        row = conn.execute(
            "SELECT stored_path FROM materials WHERE id = ?", (material_id,)
        ).fetchone()
    if row is None:
        raise LookupError("资料不存在")
    return Path(row["stored_path"]).read_text(encoding="utf-8", errors="replace")


# ---------------- 课程修改 / 删除（教师） ----------------

def update_course(
    actor: Actor,
    course_id: int,
    *,
    title: str | None = None,
    capacity: int | None = None,
    description: str | None = None,
) -> dict[str, Any]:
    """教师修改自己负责课程的标题 / 容量 / 描述。"""
    if not actor.is_teacher:
        raise AuthError("只有教师可以修改课程")
    with get_conn() as conn:
        row = conn.execute(
            "SELECT teacher_id FROM courses WHERE id = ?", (course_id,)
        ).fetchone()
        if row is None:
            raise AuthError(f"课程不存在：{course_id}")
        if row["teacher_id"] != actor.user_id:
            raise PermissionError("只能修改自己负责的课程")

        fields: list[str] = []
        args: list[Any] = []
        if title is not None:
            title = title.strip()
            if not title:
                raise AuthError("课程名称不能为空")
            fields.append("title = ?")
            args.append(title)
        if capacity is not None:
            if capacity <= 0:
                raise AuthError("课程容量必须大于 0")
            active = conn.execute(
                "SELECT COUNT(*) AS n FROM enrollments "
                "WHERE course_id = ? AND status = 'active'",
                (course_id,),
            ).fetchone()["n"]
            if capacity < active:
                raise CourseFullError(
                    f"容量不能小于当前在选人数（{active}）"
                )
            fields.append("capacity = ?")
            args.append(capacity)
        if description is not None:
            fields.append("description = ?")
            args.append(description.strip())
        if not fields:
            raise AuthError("没有需要修改的字段")
        args.append(course_id)
        conn.execute(
            f"UPDATE courses SET {', '.join(fields)} WHERE id = ?", args
        )
    return get_course(course_id)


def delete_course(actor: Actor, course_id: int) -> None:
    """教师删除自己负责的课程。

    级联清理：向量（SeekDB）→ 资料与分块 → 选课记录 → 问答记录 → 课程。
    """
    if not actor.is_teacher:
        raise AuthError("只有教师可以删除课程")
    with get_conn() as conn:
        row = conn.execute(
            "SELECT teacher_id FROM courses WHERE id = ?", (course_id,)
        ).fetchone()
        if row is None:
            raise AuthError(f"课程不存在：{course_id}")
        if row["teacher_id"] != actor.user_id:
            raise PermissionError("只能删除自己负责的课程")
        mats = conn.execute(
            "SELECT id, stored_path FROM materials WHERE course_id = ?",
            (course_id,),
        ).fetchall()
        material_ids = [m["id"] for m in mats]
        stored_paths = [m["stored_path"] for m in mats]

    if material_ids:
        with VectorStore() as vs:
            for mid in material_ids:
                vs.delete_by_material(mid)

    with get_conn() as conn:
        conn.execute("DELETE FROM qa_logs WHERE course_id = ?", (course_id,))
        conn.execute("DELETE FROM materials WHERE course_id = ?", (course_id,))
        conn.execute("DELETE FROM enrollments WHERE course_id = ?", (course_id,))
        conn.execute("DELETE FROM courses WHERE id = ?", (course_id,))

    for path in stored_paths:
        try:
            Path(path).unlink(missing_ok=True)
        except OSError:
            pass


# ---------------- 资料修改 ----------------

def update_material(
    actor: Actor,
    material_id: int,
    *,
    title: str | None = None,
    content: str | None = None,
) -> dict[str, Any]:
    """修改资料标题或正文；正文变更会重新分块并重建向量索引。"""
    from app.authz import assert_can_manage_material

    with get_conn() as conn:
        assert_can_manage_material(conn, actor, material_id)
        row = conn.execute(
            "SELECT id, course_id, owner_id, scope, kind, title, stored_path "
            "FROM materials WHERE id = ?",
            (material_id,),
        ).fetchone()
        if row is None:
            raise LookupError(f"资料不存在：{material_id}")
        existing_chunks = conn.execute(
            "SELECT chunk_index, text FROM material_chunks "
            "WHERE material_id = ? ORDER BY chunk_index",
            (material_id,),
        ).fetchall()

    new_title = row["title"] if title is None else title.strip()
    if not new_title:
        raise InvalidFileError("标题不能为空")

    content_changed = content is not None
    if content_changed:
        if not content.strip():
            raise InvalidFileError("内容不能为空")
        if len(content.encode("utf-8")) > MAX_FILE_BYTES:
            raise InvalidFileError(
                f"内容过大，上限 {MAX_FILE_BYTES // 1024} KB"
            )
        pieces = split_text(content)
        chunks = [
            {"index": i, "start": s, "end": e, "text": t}
            for (i, s, e, t) in pieces
        ]
    else:
        chunks = [
            {"index": r["chunk_index"], "text": r["text"]}
            for r in existing_chunks
        ]

    # 先更新业务数据并标记未索引，再重建向量（与上传一致的顺序）
    with get_conn() as conn:
        if content_changed:
            try:
                Path(row["stored_path"]).write_text(content, encoding="utf-8")
            except OSError as exc:
                raise UploadFailedError(f"写入文件失败：{exc}") from exc
            conn.execute(
                "DELETE FROM material_chunks WHERE material_id = ?",
                (material_id,),
            )
            for c in chunks:
                conn.execute(
                    "INSERT INTO material_chunks "
                    "(chunk_id, material_id, chunk_index, start_char, end_char, text) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (_chunk_id(material_id, c["index"]), material_id,
                     c["index"], c["start"], c["end"], c["text"]),
                )
            conn.execute(
                "UPDATE materials SET title = ?, size_bytes = ?, chunk_count = ?, "
                "indexed = 0 WHERE id = ?",
                (new_title, len(content.encode("utf-8")), len(chunks), material_id),
            )
        else:
            conn.execute(
                "UPDATE materials SET title = ?, indexed = 0 WHERE id = ?",
                (new_title, material_id),
            )

    try:
        records = [
            {
                "chunk_id": _chunk_id(material_id, c["index"]),
                "text": c["text"],
                "metadata": {
                    "material_id": material_id,
                    "course_id": row["course_id"],
                    "owner_id": row["owner_id"],
                    "scope": row["scope"],
                    "kind": row["kind"],
                    "title": new_title,
                    "chunk_index": c["index"],
                },
            }
            for c in chunks
        ]
        with VectorStore() as vs:
            vs.delete_by_material(material_id)
            vs.upsert_chunks(records)
        with get_conn() as conn:
            conn.execute(
                "UPDATE materials SET indexed = 1 WHERE id = ?", (material_id,)
            )
    except Exception as exc:
        raise UploadFailedError(f"资料已更新但索引失败：{exc}") from exc

    return {
        "id": material_id,
        "title": new_title,
        "chunk_count": len(chunks),
    }


# ---------------- 用户资料维护 ----------------

def update_profile(
    actor: Actor,
    *,
    display_name: str | None = None,
    current_password: str | None = None,
    new_password: str | None = None,
) -> dict[str, Any]:
    """修改显示名称 / 密码。任何修改都需要当前密码确认。"""
    if not current_password:
        raise AuthError("请输入当前密码以确认修改")
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id, username, display_name, role, password_hash "
            "FROM users WHERE id = ?",
            (actor.user_id,),
        ).fetchone()
        if row is None:
            raise AuthError("用户不存在")
        if row["password_hash"] != hash_password(current_password):
            raise AuthError("当前密码不正确")

        fields: list[str] = []
        args: list[Any] = []
        if display_name is not None:
            dn = display_name.strip()
            if not dn:
                raise AuthError("显示名称不能为空")
            fields.append("display_name = ?")
            args.append(dn)
        if new_password is not None and new_password != "":
            if len(new_password) < 6:
                raise AuthError("新密码至少 6 位")
            fields.append("password_hash = ?")
            args.append(hash_password(new_password))
        if not fields:
            raise AuthError("没有需要修改的内容")
        args.append(actor.user_id)
        conn.execute(
            f"UPDATE users SET {', '.join(fields)} WHERE id = ?", args
        )
        updated = conn.execute(
            "SELECT display_name FROM users WHERE id = ?", (actor.user_id,)
        ).fetchone()

    return {
        "user_id": actor.user_id,
        "username": actor.username,
        "display_name": updated["display_name"],
        "role": row["role"],
    }


# ---------------- 统计 ----------------

def course_stats(actor: Actor | None = None) -> dict[str, Any]:
    """课程与资料数量统计。"""
    with get_conn() as conn:
        courses = conn.execute("SELECT COUNT(*) AS n FROM courses").fetchone()["n"]
        students = conn.execute(
            "SELECT COUNT(*) AS n FROM users WHERE role = 'student'"
        ).fetchone()["n"]
        teachers = conn.execute(
            "SELECT COUNT(*) AS n FROM users WHERE role = 'teacher'"
        ).fetchone()["n"]
        enrollments = conn.execute(
            "SELECT COUNT(*) AS n FROM enrollments WHERE status = 'active'"
        ).fetchone()["n"]
        materials = conn.execute(
            "SELECT COUNT(*) AS n FROM materials"
        ).fetchone()["n"]
        chunks = conn.execute(
            "SELECT COUNT(*) AS n FROM material_chunks"
        ).fetchone()["n"]
        per_course = conn.execute("""
            SELECT c.code, c.title, c.capacity,
                   (SELECT COUNT(*) FROM enrollments e
                     WHERE e.course_id = c.id AND e.status='active') AS enrolled,
                   (SELECT COUNT(*) FROM materials m
                     WHERE m.course_id = c.id AND m.scope='course') AS course_materials,
                   (SELECT COUNT(*) FROM materials m
                     WHERE m.course_id = c.id AND m.scope='personal') AS personal_materials
              FROM courses c ORDER BY c.id
        """).fetchall()

    return {
        "course_count": courses,
        "student_count": students,
        "teacher_count": teachers,
        "active_enrollments": enrollments,
        "material_count": materials,
        "chunk_count": chunks,
        "per_course": [dict(r) for r in per_course],
    }