"""端到端演示：业务流程 + RAG 问答 + 异常处理。

运行前请先执行 scripts/seed.py 初始化数据。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.errors import (
    AuthError,
    CourseFullError,
    DuplicateEnrollError,
    InvalidFileError,
    NotEnrolledError,
)
from app.rag import ask, retrieve
from app.services import (
    authenticate,
    course_stats,
    create_course,
    create_user,
    delete_material,
    drop,
    enroll,
    list_courses,
    list_visible_materials,
    my_courses,
    upload_material,
)


def hr(title: str) -> None:
    print()
    print("=" * 70)
    print(title)
    print("=" * 70)


def expect_error(fn, exc_type, desc: str) -> None:
    """断言某操作会抛出指定异常。"""
    try:
        fn()
    except exc_type as exc:
        print(f"  [OK] {desc} -> {type(exc).__name__}: {exc}")
    except Exception as exc:
        print(f"  [!!] {desc} -> 意外异常 {type(exc).__name__}: {exc}")
    else:
        print(f"  [!!] {desc} -> 竟然成功了，预期应失败")


def main() -> None:
    use_llm = bool(os.getenv("DEEPSEEK_API_KEY"))

    hr("步骤 1：身份认证")
    teacher = authenticate("zhangming", "pass123")
    alice = authenticate("alice", "pass123")
    bob = authenticate("bob", "pass123")
    carol = authenticate("carol", "pass123")
    print(f"  教师：{teacher.username}（{teacher.role}）")
    print(f"  学生：{alice.username}、{bob.username}")
    expect_error(
        lambda: authenticate("alice", "wrongpass"),
        AuthError, "错误密码登录",
    )

    hr("步骤 2：课程列表与选课情况")
    for c in list_courses():
        print(
            f"  {c['code']} {c['title']}  "
            f"教师={c['teacher_name']}  "
            f"选课={c['enrolled']}/{c['capacity']}  "
            f"课程资料={c['material_count']}"
        )

    hr("步骤 3：学生的课程与可见资料")
    print("  alice 已选课程：")
    for c in my_courses(alice):
        print(f"    {c['code']} {c['title']}  状态={c['status']}")
    print("  alice 可见资料：")
    for m in list_visible_materials(alice):
        print(
            f"    [{m['scope']:8s}] 《{m['title']}》 "
            f"课程={m['course_code']} 上传者={m['owner_name']} "
            f"分块={m['chunk_count']}"
        )

    print("  bob 可见资料：")
    for m in list_visible_materials(bob):
        print(
            f"    [{m['scope']:8s}] 《{m['title']}》 "
            f"课程={m['course_code']} 上传者={m['owner_name']} "
            f"分块={m['chunk_count']}"
        )

    hr("步骤 4：RAG 问答 —— 课程资料 + 个人资料双源")
    question = "结合老师的课件和我上传的笔记，解释 BCNF 与 3NF 的区别。"
    print(f"  提问者：{alice.username}")
    print(f"  问题：{question}")
    result = ask(alice, question, course_id=1, top_k=3, use_llm=use_llm)
    print("\n  检索到的资料：")
    for i, c in enumerate(result.hits, 1):
        print(f"    [资料 {i}] {c.label()}  dist={c.distance:.4f}")
    print(f"\n  回答：\n    {result.answer}")
    if result.error:
        print(f"  （LLM 状态：{result.error}）")
    print("\n  引用来源：")
    for i, c in enumerate(result.hits, 1):
        print(f"    [资料 {i}] {c.title} / {c.chunk_id} / {c.scope}")

    hr("步骤 5：权限隔离 —— bob 的隐私对 alice 不可见")
    secret_q = "王小红的私人成绩记录 期中成绩"
    a_hits = retrieve(alice, secret_q, top_k=10)
    b_hits = retrieve(bob, secret_q, top_k=10)
    print(f"  alice 检索，命中 {len(a_hits)} 条：")
    for h in a_hits:
        print(f"    {h.label()} (material={h.material_id})")
    print(f"  bob 检索，命中 {len(b_hits)} 条：")
    for h in b_hits:
        print(f"    {h.label()} (material={b_hits[0].material_id})")
    a_ids = {h.material_id for h in a_hits}
    print(f"\n  alice 是否看到 bob 的隐私(material_id=5)：{5 in a_ids}")

    hr("步骤 6：异常场景")
    expect_error(lambda: enroll(alice, 1), DuplicateEnrollError, "重复选课")
    # 容量测试：CS201 容量 2，alice 已占 1 位
    print("  CS201 当前容量情况见步骤 2，容量上限为 2")
    enroll(bob, 1)
    print("  bob 选课成功，CS201 达到 2/2 满员")
    expect_error(lambda: enroll(carol, 1), CourseFullError, "carol 选课触发容量已满")
    drop(bob, 1)
    print("  bob 退课，释放名额")
    expect_error(
        lambda: upload_material(
            alice, 2, "personal", "note", "跨课程上传",
            "x.txt", b"test",
        ),
        NotEnrolledError, "未选课上传该课程资料",
    )
    expect_error(
        lambda: upload_material(
            teacher, 1, "course", "lecture", "非法类型",
            "bad.exe", b"MZ",
        ),
        InvalidFileError, "上传非法文件类型",
    )
    expect_error(
        lambda: upload_material(
            teacher, 1, "course", "lecture", "超大文件",
            "big.txt", b"a" * (3 * 1024 * 1024),
        ),
        InvalidFileError, "上传超过 2MB 的文件",
    )
    expect_error(
        lambda: delete_material(alice, 1),
        PermissionError, "学生删除教师课程资料",
    )
    expect_error(
        lambda: create_course(alice, "CS999", "非法课程", 10),
        AuthError, "学生创建课程",
    )

    hr("步骤 7：退课与恢复")
    print("  alice 退选 CS201")
    drop(alice, 1)
    after = retrieve(alice, "函数依赖", course_id=1, top_k=3)
    print(f"  退课后检索 CS201 资料，命中 {len(after)} 条")
    enroll(alice, 1)
    print("  alice 重新选课")
    restored = retrieve(alice, "函数依赖", course_id=1, top_k=3)
    print(f"  恢复后检索 CS201 资料，命中 {len(restored)} 条")

    hr("步骤 8：统计")
    stats = course_stats()
    print(f"  课程数：{stats['course_count']}")
    print(f"  学生数：{stats['student_count']}")
    print(f"  教师数：{stats['teacher_count']}")
    print(f"  有效选课：{stats['active_enrollments']}")
    print(f"  资料数：{stats['material_count']}")
    print(f"  分块数：{stats['chunk_count']}")
    print("\n  按课程统计：")
    for row in stats["per_course"]:
        print(
            f"    {row['code']} {row['title']}: "
            f"选课 {row['enrolled']}/{row['capacity']}  "
            f"课程资料 {row['course_materials']}  "
            f"个人资料 {row['personal_materials']}"
        )

    hr("演示结束")
    if not use_llm:
        print("  提示：未设置 DEEPSEEK_API_KEY，问答仅返回检索结果。")
        print("  设置方式：export DEEPSEEK_API_KEY=sk-xxx")


if __name__ == "__main__":
    main()