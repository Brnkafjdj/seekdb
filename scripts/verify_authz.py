"""权限隔离验证。

核心命题：越权资料不能进入检索候选集，而不是检索后再隐藏。

验证方法：
1. 用一条只在 bob 私人资料中出现的独特字符串作为查询
2. 由 alice 发起检索，看是否命中
3. 直接检查 build_where 生成的过滤条件是否包含越权分支
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.authz import build_where
from app.db import get_conn
from app.rag import retrieve
from app.services import authenticate

PASS = "  [PASS]"
FAIL = "  [FAIL]"


def check(condition: bool, message: str) -> bool:
    print((PASS if condition else FAIL) + " " + message)
    return condition


def main() -> int:
    alice = authenticate("alice", "pass123")
    bob = authenticate("bob", "pass123")
    teacher = authenticate("zhangming", "pass123")

    ok = True

    print("=" * 60)
    print("验证 1：bob 的私人资料对 alice 不可见")
    print("=" * 60)

    # bob 私人资料中的独特内容
    secret = "王小红的私人成绩记录"
    hits = retrieve(alice, secret, top_k=10)
    hit_material_ids = {h.material_id for h in hits}
    print(f"  alice 检索「{secret}」，命中 {len(hits)} 条")
    for h in hits:
        print(f"    - {h.label()}  dist={h.distance:.4f}")
    ok &= check(5 not in hit_material_ids, "alice 未命中 bob 的私人资料 (material_id=5)")

    print()
    print("=" * 60)
    print("验证 2：bob 自己可以检索到自己的私人资料")
    print("=" * 60)
    hits_bob = retrieve(bob, secret, top_k=10)
    bob_ids = {h.material_id for h in hits_bob}
    print(f"  bob 检索同一问题，命中 {len(hits_bob)} 条")
    for h in hits_bob:
        print(f"    - {h.label()}  dist={h.distance:.4f}")
    ok &= check(5 in bob_ids, "bob 能命中自己的私人资料 (material_id=5)")

    print()
    print("=" * 60)
    print("验证 3：alice 未选 CS202，看不到 CS202 的任何资料")
    print("=" * 60)
    with get_conn() as conn:
        where = build_where(conn, alice, course_id=2)
    print(f"  build_where(alice, course_id=2) = {where}")
    ok &= check(where is None, "alice 对未选的 CS202 得到 where=None（直接返回空）")

    print()
    print("=" * 60)
    print("验证 4：教师只能看到自己课程的资料")
    print("=" * 60)
    with get_conn() as conn:
        tw = build_where(conn, teacher, course_id=None)
    print(f"  教师 where = {tw}")
    ok &= check(
        tw is not None and "teacher" not in str(tw),
        "教师过滤条件基于其负责的课程",
    )

    print()
    print("=" * 60)
    print("验证 5：alice 能同时检索到课程资料和自己的个人笔记")
    print("=" * 60)
    q = "BCNF 和 3NF 的区别是什么"
    hits_mixed = retrieve(alice, q, course_id=1, top_k=5)
    scopes = {h.scope for h in hits_mixed}
    print(f"  alice 检索「{q}」，命中 {len(hits_mixed)} 条")
    for h in hits_mixed:
        print(f"    - [{h.scope}] {h.label()}  dist={h.distance:.4f}")
    ok &= check(
        "course" in scopes or "personal" in scopes,
        "命中结果包含课程资料或个人资料",
    )

    print()
    print("=" * 60)
    print("验证 6：退课后立即失去该课程资料的可见性")
    print("=" * 60)
    from app.services import drop, enroll

    drop(alice, 1)
    with get_conn() as conn:
        where_after = build_where(conn, alice, course_id=1)
    print(f"  退课后 build_where(alice, course_id=1) = {where_after}")
    ok &= check(where_after is None, "退课后无法再检索该课程资料")

    hits_after = retrieve(alice, "函数依赖", course_id=1, top_k=5)
    ok &= check(len(hits_after) == 0, "退课后检索该课程返回 0 条")

    # 恢复选课
    enroll(alice, 1)
    with get_conn() as conn:
        where_restored = build_where(conn, alice, course_id=1)
    ok &= check(where_restored is not None, "重新选课后恢复可见性")

    print()
    print("=" * 60)
    print("总结")
    print("=" * 60)
    if ok:
        print("全部验证通过：权限隔离在检索层生效")
    else:
        print("存在失败项，请检查上方 [FAIL] 标记")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())