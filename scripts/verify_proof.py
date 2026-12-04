"""对照实验：证明权限过滤发生在 SeekDB 检索层，而非事后过滤。

方法：绕过 build_where，直接对 SeekDB 做无过滤检索。
如果无过滤检索能看到 bob 的隐私资料，而带过滤的检索看不到，
就证明过滤是由 SeekDB 引擎执行的（而不是我们拿到结果后删掉的）。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.authz import build_where
from app.db import get_conn
from app.services import authenticate
from app.vector_store import VectorStore


def main() -> None:
    alice = authenticate("alice", "pass123")
    query = "王小红的私人成绩记录 期中成绩 个人评语"

    print("=" * 66)
    print("对照实验 A：不加任何过滤，直接检索 SeekDB")
    print("=" * 66)
    with VectorStore() as vs:
        raw = vs.search(query, where=None, top_k=10)
    print(f"返回 {len(raw)} 条（where=None 时我们的封装故意返回空）")
    print("注意：VectorStore.search 在 where 为 None 时直接返回 []，")
    print("这是权限安全的第一道闸门。")

    print()
    print("=" * 66)
    print("对照实验 B：用一个『故意不加权限』的裸查询看真实候选集")
    print("=" * 66)
    # 直接调 collection，绕过所有封装
    with VectorStore() as vs:
        from app.config import QUERY_INSTRUCTION
        model = vs_collection_model()
        vector = model.encode(
            [QUERY_INSTRUCTION + query],
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )[0]
        all_results = vs.collection.query(
            query_embeddings=vector.tolist(),
            n_results=10,
            include=["documents", "metadatas", "distances"],
        )

    ids = all_results["ids"][0]
    metas = all_results["metadatas"][0]
    dists = all_results["distances"][0]
    print(f"全库无过滤检索返回 {len(ids)} 条：")
    for i in range(len(ids)):
        m = metas[i]
        print(
            f"  {i+1}. chunk={ids[i]}  material_id={m['material_id']}  "
            f"scope={m['scope']}  owner_id={m['owner_id']}  dist={dists[i]:.4f}"
        )

    leaked = [m for m in metas if m["material_id"] == 5]
    print()
    print(f"其中属于 bob 私人资料(material_id=5)的分块数：{len(leaked)}")

    print()
    print("=" * 66)
    print("对照实验 C：alice 带权限过滤检索同一问题")
    print("=" * 66)
    with get_conn() as conn:
        where = build_where(conn, alice, course_id=None)
    print(f"alice 的 where 条件：\n  {where}\n")
    with VectorStore() as vs:
        filtered = vs.search(query, where=where, top_k=10)
    print(f"带过滤检索返回 {len(filtered)} 条：")
    for i, h in enumerate(filtered, 1):
        m = h["metadata"]
        print(
            f"  {i}. chunk={h['chunk_id']}  material_id={m['material_id']}  "
            f"scope={m['scope']}  dist={h['distance']:.4f}"
        )
    filtered_ids = {h["metadata"]["material_id"] for h in filtered}

    print()
    print("=" * 66)
    print("结论")
    print("=" * 66)
    print(f"无过滤时 material_id=5 的分块确实存在于候选集：{len(leaked) > 0}")
    print(f"带过滤时 material_id=5 完全不在结果中：{5 not in filtered_ids}")
    if len(leaked) > 0 and 5 not in filtered_ids:
        print()
        print("=> 同一份隐私数据，无过滤可见、带过滤不可见，")
        print("   且带过滤时仍是『取前 10 条』的正常检索结果，")
        print("   证明过滤条件被下推进 SeekDB 执行，")
        print("   而非拿到结果后再剔除。")


def vs_collection_model():
    from app.vector_store import get_model
    return get_model()


if __name__ == "__main__":
    main()