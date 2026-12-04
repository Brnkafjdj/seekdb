"""初始化演示数据。

设计了一套能同时演示：
  - 正常问答（课程资料 + 个人资料双源）
  - 权限隔离（学生 B 的资料对 A 完全不可见）
  - 容量与重复选课
的数据。
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import DATA_DIR, VECTOR_DB_PATH
from app.db import get_conn, init_db
from app.services import (
    authenticate,
    create_course,
    create_user,
    enroll,
    upload_material,
)


# ---------------- 教学资料内容 ----------------

DB_NOTES = """数据库设计基础讲义

第一节 函数依赖
在关系模式中，如果属性集 X 的每个取值都唯一确定属性集 Y 的取值，
则称 Y 函数依赖于 X，记作 X → Y。
例如在选课关系中，学号 → 学生姓名，因为一个学号只对应一个学生姓名。

第二节 完全函数依赖与部分函数依赖
如果 X → Y，且对于 X 的任何一个真子集 X' 都有 X' 不能确定 Y，
则称 Y 对 X 完全函数依赖，记作 X →f Y。
否则称 Y 对 X 部分函数依赖。
例如 (学号, 课程号) → 成绩 是完全函数依赖，因为单独学号或单独课程号
都不能确定成绩。

第三节 传递函数依赖
如果 X → Y，Y → Z，且 Y 不能确定 X，Y 不是 X 的子集，
则称 Z 对 X 传递函数依赖。
例如 学号 → 系名，系名 → 系主任，因此 学号 → 系主任 是传递函数依赖。

第四节 码的概念
候选码是能唯一确定元组的最小属性集。
主码是从候选码中选定的一个。
包含在任何一个候选码中的属性称为主属性，其余为非主属性。
"""

NORMAL_FORM = """关系数据库规范化理论

第一范式 1NF
要求关系的每一个分量都必须是不可再分的原子值。
也就是说，每个属性只能是标量，不能是集合、数组或嵌套结构。
1NF 是所有关系数据库的基本要求。

第二范式 2NF
在满足 1NF 的基础上，要求所有非主属性都完全函数依赖于候选码。
换句话说，2NF 消除了非主属性对候选码的部分函数依赖。
如果关系的主码是单属性，那么它自动满足 2NF。

第三范式 3NF
在满足 2NF 的基础上，要求所有非主属性都不传递函数依赖于候选码。
换句话说，3NF 消除了非主属性对候选码的传递函数依赖。
例如 学号 → 系名 → 系主任，把系名和系主任拆到独立的系关系表，
就消除了传递依赖，达到 3NF。

BCNF
在满足 3NF 的基础上，要求所有函数依赖的左部都包含候选码。
BCNF 比 3NF 更严格，它消除了主属性对候选码的部分和传递依赖。
如果一个关系有多个候选码并且它们有重叠，那么满足 3NF 未必满足 BCNF。

范式之间的关系
1NF ⊃ 2NF ⊃ 3NF ⊃ BCNF，越往后规范化程度越高，
但表拆分也越多，查询时可能需要更多连接操作。
实际工程中常采用反规范化来换取查询性能。
"""

COURSE_SYLLABUS = """数据库系统课程教学大纲

课程编号：CS201
学分：3
授课教师：张明

课程目标
本课程讲授关系数据库的基本原理与实现技术，
要求学生掌握数据模型、关系代数、SQL 语言、规范化理论、
事务管理与并发控制等核心内容，并具备数据库设计能力。

考核方式
平时作业 20%，实验 30%，期末考试 50%。
期末考试为闭卷笔试，重点考察范式判定与 SQL 编写。

参考教材
王珊等《数据库系统概论》第五版，高等教育出版社。
"""


def main() -> None:
    if DATA_DIR.exists():
        print(f"清理旧数据目录：{DATA_DIR}")
        shutil.rmtree(DATA_DIR, ignore_errors=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    init_db()
    print("数据库表结构创建完成")

    # ---- 用户 ----
    t_id = create_user("zhangming", "张明", "teacher", "pass123")
    s1_id = create_user("alice", "李小明", "student", "pass123")
    s2_id = create_user("bob", "王小红", "student", "pass123")
    s3_id = create_user("carol", "赵小刚", "student", "pass123")
    print(f"用户创建完成：教师 1 名，学生 3 名")

    teacher = authenticate("zhangming", "pass123")
    alice = authenticate("alice", "pass123")
    bob = authenticate("bob", "pass123")
    carol = authenticate("carol", "pass123")

    # ---- 课程：容量设为 2 用于演示容量约束 ----
    cs201 = create_course(
        teacher, "CS201", "数据库系统原理", capacity=2,
        description="关系模型、SQL、范式、事务",
    )
    cs202 = create_course(
        teacher, "CS202", "数据结构与算法", capacity=50,
        description="线性表、树、图、排序与查找",
    )
    print(f"课程创建完成：CS201(id={cs201}) CS202(id={cs202})")

    # ---- 教师上传课程公共资料 ----
    for title, filename, content, kind in [
        ("函数依赖与码", "ch1_fd.txt", DB_NOTES, "lecture"),
        ("规范化理论", "ch2_nf.txt", NORMAL_FORM, "lecture"),
        ("课程教学大纲", "syllabus.txt", COURSE_SYLLABUS, "syllabus"),
    ]:
        mid = upload_material(
            teacher, cs201, "course", kind, title, filename,
            content.encode("utf-8"),
        )
        print(f"  教师上传课程资料：《{title}》id={mid}")

    # ---- 学生选课 ----
    enroll(alice, cs201)
    print("  李小明(alice) 选修 CS201")
    enroll(bob, cs202)
    print("  王小红(bob) 选修 CS202（未选 CS201）")

    # ---- 学生个人资料：仅本人可见，用于演示权限隔离 ----
    alice_notes = """我的数据库学习笔记

今天复习了函数依赖部分。老师讲的重点：
1. 判断函数依赖要看属性间的确定关系。
2. 完全函数依赖要求去掉任何一个属性都不能确定目标。

对比 3NF 和 BCNF，我一开始总是搞混。
我的理解是：3NF 只约束非主属性，不约束主属性；
BCNF 要求所有函数依赖的左边都是候选码，所以主属性也受约束。

例子：关系 R(学生, 课程, 教师)，假定每位教师只教一门课。
这里有两个候选码：(学生,课程) 和 (学生,教师)。
教师 → 课程 成立，但教师不是候选码，所以不满足 BCNF，
但满足 3NF，因为课程是主属性。
"""
    mid = upload_material(
        alice, cs201, "personal", "note", "我的学习笔记",
        "alice_notes.txt", alice_notes.encode("utf-8"),
    )
    print(f"  李小明上传个人笔记 id={mid}（仅本人可见）")

    bob_private = """王小红的私人成绩记录

王小红 数据结构与算法 CS202 期中成绩 95
王小红 数据库系统原理 CS201 期中成绩 62
王小红 个人评语：需要加强范式部分的练习。

这是王小红的私人资料，其他学生绝对不应该看到这些内容。
"""
    mid = upload_material(
        bob, cs202, "personal", "note", "王小红私密成绩",
        "bob_private.txt", bob_private.encode("utf-8"),
    )
    print(f"  王小红上传个人隐私资料 id={mid}（用于权限隔离测试）")

    # ---- 汇总 ----
    from app.services import course_stats

    stats = course_stats()
    print("\n" + "=" * 50)
    print("初始化完成")
    print("=" * 50)
    print(f"课程数：{stats['course_count']}")
    print(f"学生数：{stats['student_count']}")
    print(f"有效选课：{stats['active_enrollments']}")
    print(f"资料数：{stats['material_count']}")
    print(f"分块数：{stats['chunk_count']}")
    print("\n账号：")
    print("  zhangming / pass123  （教师 张明）")
    print("  alice     / pass123  （学生 李小明）")
    print("  bob       / pass123  （学生 王小红）")
    print("  carol     / pass123  （学生 赵小刚，用于容量测试）")


if __name__ == "__main__":
    main()