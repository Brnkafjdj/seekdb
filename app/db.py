"""业务元数据存储（SQLite）。

分工说明：
- SQLite 负责业务关系：用户、课程、选课、资料元信息、问答记录。
- SeekDB 负责向量的存储与相似度检索。
两者通过 material_id / chunk_id 关联。
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.config import METADATA_DB, ensure_dirs

SCHEMA = """
PRAGMA foreign_keys = ON;

-- 用户：教师与学生共表，用 role 区分
CREATE TABLE IF NOT EXISTS users (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    username    TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    role        TEXT NOT NULL CHECK (role IN ('teacher', 'student')),
    password_hash TEXT NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

-- 课程：teacher_id 指向授课教师
CREATE TABLE IF NOT EXISTS courses (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    code        TEXT NOT NULL UNIQUE,
    title       TEXT NOT NULL,
    teacher_id  INTEGER NOT NULL REFERENCES users(id),
    capacity    INTEGER NOT NULL CHECK (capacity > 0),
    description TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

-- 选课关系：一个学生对一门课最多一条有效记录
CREATE TABLE IF NOT EXISTS enrollments (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id   INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    student_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status      TEXT NOT NULL DEFAULT 'active'
                CHECK (status IN ('active', 'dropped')),
    enrolled_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (course_id, student_id)
);

-- 资料：scope 决定可见范围
--   course   -> 教师上传的课程公共资料，该课程选课学生可见
--   personal -> 学生上传的个人资料，仅本人可见
CREATE TABLE IF NOT EXISTS materials (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id   INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    owner_id    INTEGER NOT NULL REFERENCES users(id),
    scope       TEXT NOT NULL CHECK (scope IN ('course', 'personal')),
    kind        TEXT NOT NULL DEFAULT 'other',
    title       TEXT NOT NULL,
    filename    TEXT NOT NULL,
    stored_path TEXT NOT NULL,
    size_bytes  INTEGER NOT NULL,
    chunk_count INTEGER NOT NULL DEFAULT 0,
    indexed     INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

-- 资料分块：记录切块位置，供引用溯源回原文
CREATE TABLE IF NOT EXISTS material_chunks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    chunk_id    TEXT NOT NULL UNIQUE,
    material_id INTEGER NOT NULL REFERENCES materials(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    start_char  INTEGER NOT NULL,
    end_char    INTEGER NOT NULL,
    text        TEXT NOT NULL
);

-- 问答记录：保存引用来源，便于审计
CREATE TABLE IF NOT EXISTS qa_logs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    asker_id    INTEGER NOT NULL REFERENCES users(id),
    course_id   INTEGER REFERENCES courses(id),
    question    TEXT NOT NULL,
    answer      TEXT NOT NULL,
    citations   TEXT NOT NULL DEFAULT '[]',
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_enroll_course  ON enrollments(course_id, status);
CREATE INDEX IF NOT EXISTS idx_enroll_student ON enrollments(student_id, status);
CREATE INDEX IF NOT EXISTS idx_mat_course     ON materials(course_id, scope);
CREATE INDEX IF NOT EXISTS idx_mat_owner      ON materials(owner_id, scope);
CREATE INDEX IF NOT EXISTS idx_chunk_material ON material_chunks(material_id);
"""


def connect(db_path: Path | None = None) -> sqlite3.Connection:
    """建立数据库连接，启用外键与行工厂。"""
    ensure_dirs()
    path = db_path or METADATA_DB
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def get_conn(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """上下文管理器：正常结束自动提交，异常回滚。"""
    conn = connect(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> None:
    """建表（幂等）。"""
    with get_conn(db_path) as conn:
        conn.executescript(SCHEMA)