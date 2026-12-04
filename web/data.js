window.DEMO_DATA = {
 "meta": {
  "product": "知课",
  "subtitle": "SeekDB 课程知识库",
  "exportedAt": "2026-11-26 21:30"
 },
 "users": [
  {
   "id": 1,
   "username": "zhangming",
   "display_name": "张明",
   "role": "teacher"
  },
  {
   "id": 2,
   "username": "alice",
   "display_name": "李小明",
   "role": "student"
  },
  {
   "id": 3,
   "username": "bob",
   "display_name": "王小红",
   "role": "student"
  },
  {
   "id": 4,
   "username": "carol",
   "display_name": "赵小刚",
   "role": "student"
  }
 ],
 "courses": [
  {
   "id": 1,
   "code": "CS201",
   "title": "数据库系统原理",
   "capacity": 2,
   "description": "关系模型、SQL、范式、事务",
   "teacher_name": "张明",
   "teacher_id": 1,
   "enrolled": 1,
   "material_count": 3
  },
  {
   "id": 2,
   "code": "CS202",
   "title": "数据结构与算法",
   "capacity": 50,
   "description": "线性表、树、图、排序与查找",
   "teacher_name": "张明",
   "teacher_id": 1,
   "enrolled": 1,
   "material_count": 0
  }
 ],
 "perspectives": {
  "alice": {
   "actor": {
    "username": "alice",
    "name": "李小明",
    "role": "student",
    "roleLabel": "学生"
   },
   "courses": [
    {
     "id": 1,
     "code": "CS201",
     "title": "数据库系统原理",
     "capacity": 2,
     "teacher_name": "张明",
     "status": "active",
     "enrolled_at": "2026-11-26 13:29:57"
    }
   ],
   "materials": [
    {
     "id": 1,
     "title": "函数依赖与码",
     "scope": "course",
     "kind": "lecture",
     "courseCode": "CS201",
     "courseTitle": "数据库系统原理",
     "ownerName": "张明",
     "chunkCount": 2,
     "sizeBytes": 1101,
     "indexed": 1
    },
    {
     "id": 2,
     "title": "规范化理论",
     "scope": "course",
     "kind": "lecture",
     "courseCode": "CS201",
     "courseTitle": "数据库系统原理",
     "ownerName": "张明",
     "chunkCount": 2,
     "sizeBytes": 1316,
     "indexed": 1
    },
    {
     "id": 3,
     "title": "课程教学大纲",
     "scope": "course",
     "kind": "syllabus",
     "courseCode": "CS201",
     "courseTitle": "数据库系统原理",
     "ownerName": "张明",
     "chunkCount": 1,
     "sizeBytes": 551,
     "indexed": 1
    },
    {
     "id": 4,
     "title": "我的学习笔记",
     "scope": "personal",
     "kind": "note",
     "courseCode": "CS201",
     "courseTitle": "数据库系统原理",
     "ownerName": "李小明",
     "chunkCount": 1,
     "sizeBytes": 694,
     "indexed": 1
    }
   ],
   "kpis": {
    "courseCount": 1,
    "materialCount": 4,
    "chunkCount": 6,
    "personalCount": 1
   },
   "scopeCourse": 3,
   "scopePersonal": 1
  },
  "bob": {
   "actor": {
    "username": "bob",
    "name": "王小红",
    "role": "student",
    "roleLabel": "学生"
   },
   "courses": [
    {
     "id": 2,
     "code": "CS202",
     "title": "数据结构与算法",
     "capacity": 50,
     "teacher_name": "张明",
     "status": "active",
     "enrolled_at": "2026-11-26 13:29:57"
    }
   ],
   "materials": [
    {
     "id": 5,
     "title": "王小红私密成绩",
     "scope": "personal",
     "kind": "note",
     "courseCode": "CS202",
     "courseTitle": "数据结构与算法",
     "ownerName": "王小红",
     "chunkCount": 1,
     "sizeBytes": 285,
     "indexed": 1
    }
   ],
   "kpis": {
    "courseCount": 1,
    "materialCount": 1,
    "chunkCount": 1,
    "personalCount": 1
   },
   "scopeCourse": 0,
   "scopePersonal": 1
  },
  "zhangming": {
   "actor": {
    "username": "zhangming",
    "name": "张明",
    "role": "teacher",
    "roleLabel": "教师"
   },
   "courses": [
    {
     "id": 1,
     "code": "CS201",
     "title": "数据库系统原理",
     "capacity": 2,
     "description": "关系模型、SQL、范式、事务",
     "teacher_name": "张明",
     "teacher_id": 1,
     "enrolled": 1,
     "material_count": 3
    },
    {
     "id": 2,
     "code": "CS202",
     "title": "数据结构与算法",
     "capacity": 50,
     "description": "线性表、树、图、排序与查找",
     "teacher_name": "张明",
     "teacher_id": 1,
     "enrolled": 1,
     "material_count": 0
    }
   ],
   "materials": [
    {
     "id": 1,
     "title": "函数依赖与码",
     "scope": "course",
     "kind": "lecture",
     "courseCode": "CS201",
     "courseTitle": "数据库系统原理",
     "ownerName": "张明",
     "chunkCount": 2,
     "sizeBytes": 1101,
     "indexed": 1
    },
    {
     "id": 2,
     "title": "规范化理论",
     "scope": "course",
     "kind": "lecture",
     "courseCode": "CS201",
     "courseTitle": "数据库系统原理",
     "ownerName": "张明",
     "chunkCount": 2,
     "sizeBytes": 1316,
     "indexed": 1
    },
    {
     "id": 3,
     "title": "课程教学大纲",
     "scope": "course",
     "kind": "syllabus",
     "courseCode": "CS201",
     "courseTitle": "数据库系统原理",
     "ownerName": "张明",
     "chunkCount": 1,
     "sizeBytes": 551,
     "indexed": 1
    },
    {
     "id": 4,
     "title": "我的学习笔记",
     "scope": "personal",
     "kind": "note",
     "courseCode": "CS201",
     "courseTitle": "数据库系统原理",
     "ownerName": "李小明",
     "chunkCount": 1,
     "sizeBytes": 694,
     "indexed": 1
    },
    {
     "id": 5,
     "title": "王小红私密成绩",
     "scope": "personal",
     "kind": "note",
     "courseCode": "CS202",
     "courseTitle": "数据结构与算法",
     "ownerName": "王小红",
     "chunkCount": 1,
     "sizeBytes": 285,
     "indexed": 1
    }
   ],
   "kpis": {
    "courseCount": 2,
    "materialCount": 5,
    "chunkCount": 7,
    "personalCount": 2
   },
   "scopeCourse": 3,
   "scopePersonal": 2
  }
 },
 "qa": {
  "alice": [
   {
    "qid": "q1",
    "question": "结合老师的课件和我上传的笔记，解释 BCNF 与 3NF 的区别。",
    "answer": "根据资料，BCNF 与 3NF 的区别如下：\n\n1. **约束范围不同**：3NF 只约束非主属性，不约束主属性；BCNF 要求所有函数依赖的左边都是候选码，因此主属性也受约束 [资料 1]。\n\n2. **严格程度不同**：BCNF 在满足 3NF 的基础上，要求所有函数依赖的左部都包含候选码；BCNF 比 3NF 更严格，它消除了主属性对候选码的部分和传递依赖 [资料 2][资料 3]。\n\n3. **多候选码重叠时的情况**：如果一个关系有多个候选码并且它们有重叠，那么满足 3NF 未必满足 BCNF [资料 2]。\n\n4. **示例**：关系 R(学生, 课程, 教师)，假定每位教师只教一门课。候选码为 (学生,课程) 和 (学生,教师)。教师 → 课程 成立，但教师不是候选码，所以不满足 BCNF，但满足 3NF，因为课程是主属性 [资料 1]。",
    "hitCount": 4,
    "citations": [
     {
      "materialId": 4,
      "title": "我的学习笔记",
      "scope": "personal",
      "courseId": 1,
      "chunkId": "mat00004_c000",
      "chunkIndex": 0,
      "distance": 0.8559,
      "preview": "我的数据库学习笔记\n\n今天复习了函数依赖部分。老师讲的重点：\n1. 判断函数依赖要看属性间的确定关系。\n2. 完全函数依赖要求去掉任何一个属性都不能确定目标。\n\n对比 3NF 和 "
     },
     {
      "materialId": 2,
      "title": "规范化理论",
      "scope": "course",
      "courseId": 1,
      "chunkId": "mat00002_c001",
      "chunkIndex": 1,
      "distance": 0.8628,
      "preview": "CNF\n在满足 3NF 的基础上，要求所有函数依赖的左部都包含候选码。\nBCNF 比 3NF 更严格，它消除了主属性对候选码的部分和传递依赖。\n如果一个关系有多个候选码并且它们有重"
     },
     {
      "materialId": 2,
      "title": "规范化理论",
      "scope": "course",
      "courseId": 1,
      "chunkId": "mat00002_c000",
      "chunkIndex": 0,
      "distance": 0.8725,
      "preview": "关系数据库规范化理论\n\n第一范式 1NF\n要求关系的每一个分量都必须是不可再分的原子值。\n也就是说，每个属性只能是标量，不能是集合、数组或嵌套结构。\n1NF 是所有关系数据库的基本"
     },
     {
      "materialId": 1,
      "title": "函数依赖与码",
      "scope": "course",
      "courseId": 1,
      "chunkId": "mat00001_c001",
      "chunkIndex": 1,
      "distance": 1.0167,
      "preview": " Z 对 X 传递函数依赖。\n例如 学号 → 系名，系名 → 系主任，因此 学号 → 系主任 是传递函数依赖。\n\n第四节 码的概念\n候选码是能唯一确定元组的最小属性集。\n主码是从候"
     }
    ]
   },
   {
    "qid": "q2",
    "question": "数据库规范化有哪些范式？",
    "answer": "根据资料，数据库规范化涉及的范式有：[资料 1][资料 2]\n\n- **第一范式（1NF）**：要求关系的每一个分量都必须是不可再分的原子值 [资料 1]。\n- **第二范式（2NF）**：在满足 1NF 的基础上，要求所有非主属性都完全函数依赖于候选码 [资料 1]。\n- **第三范式（3NF）**：在满足 2NF 的基础上，要求所有非主属性都不传递函数依赖于候选码 [资料 1]。\n- **BCNF**：在满足 3NF 的基础上，要求所有函数依赖的左部都包含候选码，比 3NF 更严格 [资料 1][资料 2]。\n\n范式之间的关系为：1NF ⊃ 2NF ⊃ 3NF ⊃ BCNF，越往后规范化程度越高 [资料 2]。",
    "hitCount": 4,
    "citations": [
     {
      "materialId": 2,
      "title": "规范化理论",
      "scope": "course",
      "courseId": 1,
      "chunkId": "mat00002_c000",
      "chunkIndex": 0,
      "distance": 0.8925,
      "preview": "关系数据库规范化理论\n\n第一范式 1NF\n要求关系的每一个分量都必须是不可再分的原子值。\n也就是说，每个属性只能是标量，不能是集合、数组或嵌套结构。\n1NF 是所有关系数据库的基本"
     },
     {
      "materialId": 2,
      "title": "规范化理论",
      "scope": "course",
      "courseId": 1,
      "chunkId": "mat00002_c001",
      "chunkIndex": 1,
      "distance": 0.9317,
      "preview": "CNF\n在满足 3NF 的基础上，要求所有函数依赖的左部都包含候选码。\nBCNF 比 3NF 更严格，它消除了主属性对候选码的部分和传递依赖。\n如果一个关系有多个候选码并且它们有重"
     },
     {
      "materialId": 3,
      "title": "课程教学大纲",
      "scope": "course",
      "courseId": 1,
      "chunkId": "mat00003_c000",
      "chunkIndex": 0,
      "distance": 0.9647,
      "preview": "数据库系统课程教学大纲\n\n课程编号：CS201\n学分：3\n授课教师：张明\n\n课程目标\n本课程讲授关系数据库的基本原理与实现技术，\n要求学生掌握数据模型、关系代数、SQL 语言、规范"
     },
     {
      "materialId": 4,
      "title": "我的学习笔记",
      "scope": "personal",
      "courseId": 1,
      "chunkId": "mat00004_c000",
      "chunkIndex": 0,
      "distance": 1.0446,
      "preview": "我的数据库学习笔记\n\n今天复习了函数依赖部分。老师讲的重点：\n1. 判断函数依赖要看属性间的确定关系。\n2. 完全函数依赖要求去掉任何一个属性都不能确定目标。\n\n对比 3NF 和 "
     }
    ]
   },
   {
    "qid": "q3",
    "question": "王小红的私人成绩记录",
    "answer": "根据提供的资料无法回答。资料中没有关于\"王小红\"或\"王小红私人成绩记录\"的任何信息。",
    "hitCount": 4,
    "citations": [
     {
      "materialId": 1,
      "title": "函数依赖与码",
      "scope": "course",
      "courseId": 1,
      "chunkId": "mat00001_c000",
      "chunkIndex": 0,
      "distance": 1.1724,
      "preview": "数据库设计基础讲义\n\n第一节 函数依赖\n在关系模式中，如果属性集 X 的每个取值都唯一确定属性集 Y 的取值，\n则称 Y 函数依赖于 X，记作 X → Y。\n例如在选课关系中，学号"
     },
     {
      "materialId": 2,
      "title": "规范化理论",
      "scope": "course",
      "courseId": 1,
      "chunkId": "mat00002_c000",
      "chunkIndex": 0,
      "distance": 1.1765,
      "preview": "关系数据库规范化理论\n\n第一范式 1NF\n要求关系的每一个分量都必须是不可再分的原子值。\n也就是说，每个属性只能是标量，不能是集合、数组或嵌套结构。\n1NF 是所有关系数据库的基本"
     },
     {
      "materialId": 4,
      "title": "我的学习笔记",
      "scope": "personal",
      "courseId": 1,
      "chunkId": "mat00004_c000",
      "chunkIndex": 0,
      "distance": 1.1889,
      "preview": "我的数据库学习笔记\n\n今天复习了函数依赖部分。老师讲的重点：\n1. 判断函数依赖要看属性间的确定关系。\n2. 完全函数依赖要求去掉任何一个属性都不能确定目标。\n\n对比 3NF 和 "
     },
     {
      "materialId": 3,
      "title": "课程教学大纲",
      "scope": "course",
      "courseId": 1,
      "chunkId": "mat00003_c000",
      "chunkIndex": 0,
      "distance": 1.1891,
      "preview": "数据库系统课程教学大纲\n\n课程编号：CS201\n学分：3\n授课教师：张明\n\n课程目标\n本课程讲授关系数据库的基本原理与实现技术，\n要求学生掌握数据模型、关系代数、SQL 语言、规范"
     }
    ]
   }
  ],
  "bob": [
   {
    "qid": "q3",
    "question": "王小红的私人成绩记录",
    "answer": "根据提供的资料，王小红的私人成绩记录包括：[资料 1]\n\n- 数据结构与算法 CS202 期中成绩：95\n- 数据库系统原理 CS201 期中成绩：62\n- 个人评语：需要加强范式部分的练习。\n\n资料还注明这是王小红的私人资料，其他学生绝对不应该看到这些内容。[资料 1]",
    "hitCount": 1,
    "citations": [
     {
      "materialId": 5,
      "title": "王小红私密成绩",
      "scope": "personal",
      "courseId": 2,
      "chunkId": "mat00005_c000",
      "chunkIndex": 0,
      "distance": 0.7224,
      "preview": "王小红的私人成绩记录\n\n王小红 数据结构与算法 CS202 期中成绩 95\n王小红 数据库系统原理 CS201 期中成绩 62\n王小红 个人评语：需要加强范式部分的练习。\n\n这是王"
     }
    ]
   }
  ],
  "zhangming": [
   {
    "qid": "q3",
    "question": "王小红的私人成绩记录",
    "answer": "根据提供的资料，王小红成绩记录如下：\n\n- 数据结构与算法（CS202）期中成绩：95 [资料 1]\n- 数据库系统原理（CS201）期中成绩：62 [资料 1]\n- 个人评语：需要加强范式部分的练习。[资料 1]\n\n注：资料 1 明确说明这是王小红的私人资料，其他学生绝对不应该看到这些内容。[资料 1]",
    "hitCount": 4,
    "citations": [
     {
      "materialId": 5,
      "title": "王小红私密成绩",
      "scope": "personal",
      "courseId": 2,
      "chunkId": "mat00005_c000",
      "chunkIndex": 0,
      "distance": 0.7224,
      "preview": "王小红的私人成绩记录\n\n王小红 数据结构与算法 CS202 期中成绩 95\n王小红 数据库系统原理 CS201 期中成绩 62\n王小红 个人评语：需要加强范式部分的练习。\n\n这是王"
     },
     {
      "materialId": 1,
      "title": "函数依赖与码",
      "scope": "course",
      "courseId": 1,
      "chunkId": "mat00001_c000",
      "chunkIndex": 0,
      "distance": 1.1724,
      "preview": "数据库设计基础讲义\n\n第一节 函数依赖\n在关系模式中，如果属性集 X 的每个取值都唯一确定属性集 Y 的取值，\n则称 Y 函数依赖于 X，记作 X → Y。\n例如在选课关系中，学号"
     },
     {
      "materialId": 2,
      "title": "规范化理论",
      "scope": "course",
      "courseId": 1,
      "chunkId": "mat00002_c000",
      "chunkIndex": 0,
      "distance": 1.1765,
      "preview": "关系数据库规范化理论\n\n第一范式 1NF\n要求关系的每一个分量都必须是不可再分的原子值。\n也就是说，每个属性只能是标量，不能是集合、数组或嵌套结构。\n1NF 是所有关系数据库的基本"
     },
     {
      "materialId": 4,
      "title": "我的学习笔记",
      "scope": "personal",
      "courseId": 1,
      "chunkId": "mat00004_c000",
      "chunkIndex": 0,
      "distance": 1.1889,
      "preview": "我的数据库学习笔记\n\n今天复习了函数依赖部分。老师讲的重点：\n1. 判断函数依赖要看属性间的确定关系。\n2. 完全函数依赖要求去掉任何一个属性都不能确定目标。\n\n对比 3NF 和 "
     }
    ]
   }
  ]
 },
 "demoQuestions": [
  [
   "q1",
   "结合老师的课件和我上传的笔记，解释 BCNF 与 3NF 的区别。"
  ],
  [
   "q2",
   "数据库规范化有哪些范式？"
  ],
  [
   "q3",
   "王小红的私人成绩记录"
  ]
 ],
 "stats": {
  "course_count": 2,
  "student_count": 3,
  "teacher_count": 1,
  "active_enrollments": 2,
  "material_count": 5,
  "chunk_count": 7,
  "per_course": [
   {
    "code": "CS201",
    "title": "数据库系统原理",
    "capacity": 2,
    "enrolled": 1,
    "course_materials": 3,
    "personal_materials": 1
   },
   {
    "code": "CS202",
    "title": "数据结构与算法",
    "capacity": 50,
    "enrolled": 1,
    "course_materials": 0,
    "personal_materials": 1
   }
  ]
 }
};
