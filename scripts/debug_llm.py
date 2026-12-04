"""诊断 LLM 回答截断原因。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.rag import build_prompt, retrieve
from app.services import authenticate
from app.config import DEEPSEEK_BASE_URL, DEEPSEEK_MODEL


def main() -> None:
    alice = authenticate("alice", "pass123")
    q = "结合老师的课件和我上传的笔记，解释 BCNF 与 3NF 的区别。"
    hits = retrieve(alice, q, course_id=1, top_k=3)

    parts = []
    for i, c in enumerate(hits, 1):
        parts.append(f"[资料 {i}] {c.label()}\n内容：{c.text}")
    context = "\n\n".join(parts)
    prompt = build_prompt(q, context)

    print(f"Prompt 字符数：{len(prompt)}")

    from openai import OpenAI
    client = OpenAI(
        api_key=os.getenv("DEEPSEEK_API_KEY"), base_url=DEEPSEEK_BASE_URL
    )

    for mt in (512, 1024):
        print()
        print("=" * 60)
        print(f"max_tokens = {mt}")
        print("=" * 60)
        resp = client.chat.completions.create(
            model=DEEPSEEK_MODEL,
            messages=[
                {"role": "system", "content": "你是严格基于给定资料回答问题的中文课程助手。"},
                {"role": "user", "content": prompt},
            ],
            max_tokens=mt,
            stream=False,
        )
        choice = resp.choices[0]
        content = choice.message.content or ""
        print(f"finish_reason = {choice.finish_reason}")
        print(f"usage = {resp.usage}")
        print(f"内容长度 = {len(content)}")
        print("--- 内容开始 ---")
        print(content)
        print("--- 内容结束 ---")


if __name__ == "__main__":
    main()