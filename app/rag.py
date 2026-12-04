"""RAG 问答：权限内检索 + 引用溯源 + 可选 LLM 生成。"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any

from app.authz import Actor, build_where
from app.config import (
    DEEPSEEK_BASE_URL,
    DEEPSEEK_MODEL,
    DEFAULT_TOP_K,
)
from app.db import get_conn
from app.vector_store import VectorStore


@dataclass
class Citation:
    """一条引用来源，携带结构化业务信息（课程 / 上传者 / 类型 / 权限范围）。"""
    chunk_id: str
    material_id: int
    title: str
    course_id: int
    scope: str
    chunk_index: int
    distance: float
    text: str
    # ---- 结构化业务信息（作业要求：检索结果须显示类别、所属课程、权限等）----
    course_code: str = ""
    course_title: str = ""
    owner_name: str = ""
    kind: str = "other"
    created_at: str = ""

    def label(self) -> str:
        kind = "课程资料" if self.scope == "course" else "个人资料"
        course = f"{self.course_code} {self.course_title}".strip()
        head = f"《{self.title}》第 {self.chunk_index + 1} 段（{kind}）"
        return f"{head} · {course}" if course else head

    def to_dict(self) -> dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "material_id": self.material_id,
            "title": self.title,
            "course_id": self.course_id,
            "courseCode": self.course_code,
            "courseTitle": self.course_title,
            "ownerName": self.owner_name,
            "kind": self.kind,
            "scope": self.scope,
            "chunk_index": self.chunk_index,
            "createdAt": self.created_at,
            "distance": round(self.distance, 6),
            "preview": self.text[:120],
        }


@dataclass
class Answer:
    question: str
    hits: list[Citation]
    context: str
    prompt: str
    answer: str = ""
    llm_used: bool = False
    error: str | None = None


def retrieve(
    actor: Actor,
    question: str,
    course_id: int | None = None,
    top_k: int = DEFAULT_TOP_K,
    include_personal: bool = True,
) -> list[Citation]:
    """按权限检索。

    关键：where 由 build_where 依据实时选课关系生成，
    越权资料不会进入候选集。
    """
    with get_conn() as conn:
        where = build_where(conn, actor, course_id)
        if where is None:
            return []

        if not include_personal and actor.is_student:
            # 只检索课程公共资料时不改变权限，只是收窄结果范围
            where = {"$and": [where, {"scope": {"$eq": "course"}}]}

        # 联表取回资料的业务信息，供引用展示（课程编号/名称、上传者、类型、时间）
        rows = conn.execute(
            "SELECT m.id, m.title, m.kind, m.created_at, "
            "       c.code AS course_code, c.title AS course_title, "
            "       u.display_name AS owner_name "
            "  FROM materials m "
            "  JOIN courses c ON c.id = m.course_id "
            "  JOIN users   u ON u.id = m.owner_id"
        ).fetchall()
        info = {r["id"]: dict(r) for r in rows}

    with VectorStore() as vs:
        raw = vs.search(question, where=where, top_k=top_k)

    citations = []
    for hit in raw:
        meta = hit["metadata"] or {}
        mid = int(meta.get("material_id", 0))
        row = info.get(mid, {})
        citations.append(
            Citation(
                chunk_id=hit["chunk_id"],
                material_id=mid,
                title=row.get("title") or meta.get("title", "未知资料"),
                course_id=int(meta.get("course_id", 0)),
                scope=meta.get("scope", "course"),
                chunk_index=int(meta.get("chunk_index", 0)),
                distance=float(hit["distance"]),
                text=hit["text"],
                course_code=row.get("course_code", ""),
                course_title=row.get("course_title", ""),
                owner_name=row.get("owner_name", ""),
                kind=row.get("kind", "other"),
                created_at=row.get("created_at", ""),
            )
        )
    return citations


def build_context(citations: list[Citation]) -> str:
    parts = []
    for i, c in enumerate(citations, start=1):
        parts.append(
            f"[资料 {i}] {c.label()}\n"
            f"所属课程：{c.course_code} {c.course_title}\n"
            f"上传者：{c.owner_name}｜类型：{c.kind}｜权限范围：{c.scope}\n"
            f"chunk_id: {c.chunk_id}\n"
            f"内容：{c.text}"
        )
    return "\n\n".join(parts)


def build_prompt(question: str, context: str) -> str:
    return f"""你是一个课程学习助手。请严格根据下面提供的资料回答问题。

要求：
1. 只能使用资料中的信息，不要编造。
2. 回答时用 [资料 N] 标注依据来源。
3. 如果资料不足以回答，请明确说明"根据提供的资料无法回答"。
4. 回答简洁准确。

====================
参考资料
====================

{context}

====================
问题
====================

{question}
"""


def ask(
    actor: Actor,
    question: str,
    course_id: int | None = None,
    top_k: int = DEFAULT_TOP_K,
    use_llm: bool = True,
    include_personal: bool = True,
) -> Answer:
    """完整问答流程：检索 -> 组 Context -> 生成 -> 记录。"""
    citations = retrieve(
        actor, question, course_id=course_id, top_k=top_k,
        include_personal=include_personal,
    )
    context = build_context(citations)
    prompt = build_prompt(question, context)

    result = Answer(
        question=question, hits=citations, context=context, prompt=prompt
    )

    if not citations:
        result.answer = "没有检索到你有权限访问的相关资料，无法回答该问题。"
        return result

    if use_llm:
        api_key = os.getenv("DEEPSEEK_API_KEY")
        if not api_key:
            result.answer = "（未设置 DEEPSEEK_API_KEY，仅返回检索结果）"
            result.error = "missing_api_key"
        else:
            try:
                from openai import OpenAI

                client = OpenAI(api_key=api_key, base_url=DEEPSEEK_BASE_URL)
                # 注意：deepseek-flash 默认开启思考模式，reasoning 会消耗
                # completion token 预算。max_tokens 过小会导致正文被截断
                # （实测 512 时 reasoning 占 410，正文只剩 102）。
                # 因此给足 2048，并显式关闭 thinking 以稳定输出。
                resp = client.chat.completions.create(
                    model=DEEPSEEK_MODEL,
                    messages=[
                        {"role": "system",
                         "content": "你是严格基于给定资料回答问题的中文课程助手。"},
                        {"role": "user", "content": prompt},
                    ],
                    max_tokens=2048,
                    stream=False,
                    extra_body={"thinking": {"type": "disabled"}},
                )
                result.answer = (resp.choices[0].message.content or "").strip()
                result.llm_used = True
            except Exception as exc:
                result.error = f"{type(exc).__name__}: {exc}"
                result.answer = "（调用大模型失败，仅返回检索结果）"
    else:
        result.answer = "（未调用大模型，以下为检索到的原始资料）"

    # 记录问答（便于审计与回溯）
    try:
        with get_conn() as conn:
            conn.execute(
                "INSERT INTO qa_logs (asker_id, course_id, question, answer, citations) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    actor.user_id,
                    course_id,
                    question,
                    result.answer,
                    json.dumps([c.to_dict() for c in citations], ensure_ascii=False),
                ),
            )
    except Exception:
        pass

    return result


def recent_qa(actor: Actor, limit: int = 10) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, question, answer, citations, created_at FROM qa_logs "
            "WHERE asker_id = ? ORDER BY id DESC LIMIT ?",
            (actor.user_id, limit),
        ).fetchall()
    return [dict(r) for r in rows]