"""权限判定与 SeekDB where 条件构造。

核心设计：权限必须下推到向量检索层，不能"先检索再过滤"。
本模块把用户身份 + 选课关系翻译成 SeekDB 的 metadata 过滤条件，
使越权资料根本不会进入候选集。
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Actor:
    """当前操作者。"""
    user_id: int
    username: str
    role: str  # 'teacher' | 'student'

    @property
    def is_teacher(self) -> bool:
        return self.role == "teacher"

    @property
    def is_student(self) -> bool:
        return self.role == "student"


def load_actor(conn: sqlite3.Connection, username: str) -> Actor | None:
    row = conn.execute(
        "SELECT id, username, role FROM users WHERE username = ?", (username,)
    ).fetchone()
    if row is None:
        return None
    return Actor(user_id=row["id"], username=row["username"], role=row["role"])


def active_course_ids(conn: sqlite3.Connection, student_id: int) -> list[int]:
    """学生当前有效的选课课程 ID 列表。"""
    rows = conn.execute(
        "SELECT course_id FROM enrollments WHERE student_id = ? AND status = 'active'",
        (student_id,),
    ).fetchall()
    return [r["course_id"] for r in rows]


def owned_course_ids(conn: sqlite3.Connection, teacher_id: int) -> list[int]:
    """教师负责的课程 ID 列表。"""
    rows = conn.execute(
        "SELECT id FROM courses WHERE teacher_id = ?", (teacher_id,)
    ).fetchall()
    return [r["id"] for r in rows]


def can_access_material(
    conn: sqlite3.Connection, actor: Actor, material_id: int
) -> bool:
    """判断能否访问某一份资料（不含内容，仅判定）。

    规则：
      - 教师：只能访问自己课程下的资料
      - 学生：课程公共资料需已选课；个人资料需为本人上传
    """
    row = conn.execute(
        "SELECT m.id, m.course_id, m.owner_id, m.scope, c.teacher_id "
        "FROM materials m JOIN courses c ON c.id = m.course_id "
        "WHERE m.id = ?",
        (material_id,),
    ).fetchone()
    if row is None:
        return False

    if actor.is_teacher:
        return row["teacher_id"] == actor.user_id

    # 学生
    if row["scope"] == "personal":
        return row["owner_id"] == actor.user_id
    # 课程公共资料：必须在有效选课列表中
    return row["course_id"] in active_course_ids(conn, actor.user_id)


def build_where(
    conn: sqlite3.Connection, actor: Actor, course_id: int | None = None
) -> dict[str, Any] | None:
    """构造 SeekDB 的 metadata 过滤条件。

    Args:
        course_id: 限定在某一门课内提问；None 表示跨全部可访问资料。

    Returns:
        SeekDB where 字典；返回 None 表示该用户没有任何可见资料。

    学生可见集合 = (已选课程的公共资料) ∪ (本人上传的个人资料)
    教师可见集合 = (本人课程下的全部资料)
    """
    if actor.is_teacher:
        owned = owned_course_ids(conn, actor.user_id)
        if course_id is not None:
            if course_id not in owned:
                return None
            return {"course_id": {"$eq": course_id}}
        if not owned:
            return None
        return {"course_id": {"$in": owned}}

    # 学生
    enrolled = active_course_ids(conn, actor.user_id)
    if course_id is not None:
        if course_id not in enrolled:
            return None
        # 本课程的公共资料 + 本人在该课程下的个人资料
        return {
            "$or": [
                {"$and": [
                    {"course_id": {"$eq": course_id}},
                    {"scope": {"$eq": "course"}},
                ]},
                {"$and": [
                    {"course_id": {"$eq": course_id}},
                    {"scope": {"$eq": "personal"}},
                    {"owner_id": {"$eq": actor.user_id}},
                ]},
            ]
        }

    branches: list[dict[str, Any]] = []
    if enrolled:
        branches.append({
            "$and": [
                {"course_id": {"$in": enrolled}},
                {"scope": {"$eq": "course"}},
            ]
        })
    branches.append({
        "$and": [
            {"scope": {"$eq": "personal"}},
            {"owner_id": {"$eq": actor.user_id}},
        ]
    })

    if len(branches) == 1:
        return branches[0]
    return {"$or": branches}


def assert_can_manage_material(
    conn: sqlite3.Connection, actor: Actor, material_id: int
) -> None:
    """修改/删除资料前的权限断言。无权限抛 PermissionError。"""
    row = conn.execute(
        "SELECT m.owner_id, m.course_id, m.scope, c.teacher_id "
        "FROM materials m JOIN courses c ON c.id = m.course_id "
        "WHERE m.id = ?",
        (material_id,),
    ).fetchone()
    if row is None:
        raise LookupError(f"资料不存在：{material_id}")

    if actor.is_teacher:
        if row["teacher_id"] != actor.user_id:
            raise PermissionError("只能管理自己负责课程的资料")
        return

    # 学生只能管理自己上传的个人资料
    if row["owner_id"] != actor.user_id or row["scope"] != "personal":
        raise PermissionError("只能管理自己上传的个人资料")