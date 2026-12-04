"""决定性验证：区分「检索层过滤」与「事后过滤」。

设计原理
--------
设全库有 N 个分块，其中 1 个属于他人隐私且语义最相关（排名第 1）。
令 top_k = 2。

  若为「事后过滤」：
      先取 top2 = [隐私, 正常1]，再剔除隐私 -> 只剩 1 条

  若为「检索层过滤」（下推）：
      先过滤掉隐私，再在剩余集合里取 top2 -> 拿到 2 条，且是 正常1、正常2

所以 返回条数是 1 还是 2，能唯一区分这两种实现。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.authz import build_where
from app.db import get_conn
from app.services import authenticate
from app.vector_store import VectorStore, get_model
from app.config import QUERY_INSTRUCTION

QUERY = "王小红的私人成绩记录 期中成绩 个人评语 数据库"
PRIVACY_MATERIAL = 5


def main() -> None:
    alice = authenticate("alice", "pass123")
    model = get_model()
    vector = model.encode(
        [QUERY_INSTRUCTION + QUERY],
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
    )[0].tolist()

    with VectorStore() as vs:
        total = vs.count()
        print(f"全库分块总数：{total}")

        print()
        print("=" * 68)
        print("步骤 1：无过滤，取 top_k=2（模拟『先检索』）")
        print("=" * 68)
        raw = vs.collection.query(
            query_embeddings=vector,
            n_results=2,
            include=["documents", "metadatas", "distances"],
        )
        raw_ids = raw["ids"][0]
        raw_metas = raw["metadatas"][0]
        raw_dists = raw["distances"][0]
        for i in range(len(raw_ids)):
            m = raw_metas[i]
            mark = "  <== 他人隐私！" if m["material_id"] == PRIVACY_MATERIAL else ""
            print(
                f"  第{i+1}名 {raw_ids[i]}  material={m['material_id']}  "
                f"dist={raw_dists[i]:.4f}{mark}"
            )
        raw_has_privacy = any(
            m["material_id"] == PRIVACY_MATERIAL for m in raw_metas
        )

        print()
        print("=" * 68)
        print("步骤 2：alice 带权限过滤，同样取 top_k=2")
        print("=" * 68)
        with get_conn() as conn:
            where = build_where(conn, alice, course_id=None)
        res = vs.collection.query(
            query_embeddings=vector,
            n_results=2,
            where=where,
            include=["documents", "metadatas", "distances"],
        )
        f_ids = res["ids"][0]
        f_metas = res["metadatas"][0]
        f_dists = res["distances"][0]
        for i in range(len(f_ids)):
            m = f_metas[i]
            mark = "  <== 他人隐私！" if m["material_id"] == PRIVACY_MATERIAL else ""
            print(
                f"  第{i+1}名 {f_ids[i]}  material={m['material_id']}  "
                f"dist={f_dists[i]:.4f}{mark}"
            )
        filtered_has_privacy = any(
            m["material_id"] == PRIVACY_MATERIAL for m in f_metas
        )

    print()
    print("=" * 68)
    print("判定")
    print("=" * 68)
    print(f"  top_k = 2")
    print(f"  无过滤返回条数        : {len(raw_ids)}")
    print(f"  无过滤含他人隐私      : {raw_has_privacy}")
    print(f"  带过滤返回条数        : {len(f_ids)}")
    print(f"  带过滤含他人隐私      : {filtered_has_privacy}")
    print()

    if filtered_has_privacy:
        print("  判定结果：过滤未生效，隐私泄露")
    elif len(f_ids) == 2:
        print("  判定结果：【检索层过滤 / 条件下推】")
        print("    带过滤仍返回满 2 条，说明是先排除隐私、再从剩余集合取前 2，")
        print("    若为事后过滤则只可能返回 1 条（top2 里有 1 条被剔除）。")
    elif len(f_ids) == 1:
        print("  判定结果：【事后过滤】")
        print("    先取 top2 再剔除隐私，导致结果只剩 1 条。")
    else:
        print(f"  判定结果：异常，返回 {len(f_ids)} 条")

    # 附加：验证 where=None 的安全闸门
    print()
    print("=" * 68)
    print("附加：无可见资料时的安全行为")
    print("=" * 68)
    with VectorStore() as vs:
        none_result = vs.search(QUERY, where=None, top_k=2)
    print(f"  VectorStore.search(where=None) 返回 {len(none_result)} 条")
    print("  含义：没有任何可见资料时直接返回空，绝不退化为全库检索。")


if __name__ == "__main__":
    main()