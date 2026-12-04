# 基于 SeekDB 的智能课程管理与学习知识库系统

> 题目二 · 面向师生的课程管理 + 学习资料知识库 + RAG 问答

---

## 项目进度

| 阶段 | 内容 | 状态 |
|---|---|---|
| P0 | 项目骨架、技术验证 | 完成 |
| P1 | 数据模型与数据库设计 | 完成 |
| P2 | 用户/课程/选课业务 | 完成 |
| P3 | 资料管理与权限 | 完成 |
| P4 | 分块与向量化 | 完成 |
| P5 | 权限内 RAG 问答 | 完成 |
| P6 | 异常处理与统计 | 进行中 |
| P7 | 验证与演示 | 进行中 |

**最近更新**：权限隔离已实机验证通过，并取得「检索层过滤 vs 事后过滤」的决定性证据。

---

## 一、核心成果：权限隔离在检索层生效（已实测）

题目最硬的要求是：**必须对检索候选资料进行权限限制，不能先检索其他学生的私人资料、再依靠大模型提示词隐藏。**

### 决定性实验

场景：bob 上传了一份私密成绩，alice 用该内容相关的措辞提问。

设 `top_k = 2`，全库共 7 个分块。这个设计能唯一区分两种实现方式：

| 实现方式 | 预期行为 |
|---|---|
| 先检索后过滤 | 取 top2 = [隐私, 正常A] 再剔除隐私，**只剩 1 条** |
| 检索层过滤（下推） | 先排除隐私，在剩余集合取 top2，**返回 2 条** |

无过滤检索（模拟"先检索"）：

```
第1名 mat00005_c000  material=5  dist=0.6725  <== 他人隐私！
第2名 mat00003_c000  material=3  dist=1.0886
```

alice 带权限过滤：

```
第1名 mat00003_c000  material=3  dist=1.0886
第2名 mat00001_c000  material=1  dist=1.0952
```

**带过滤后仍返回满 2 条，且隐私分块完全消失。**

结论：SeekDB 的 `where` 条件被下推到执行引擎，隐私资料根本没有进入候选集，而非进入后被剔除。这是本质区别，也是本方案成立的关键。

### 权限规则实现

`app/authz.py` 把身份 + 选课关系翻译成 SeekDB 的 metadata 过滤条件。

学生可见集合 = 已选课程的公共资料 + 本人上传的个人资料

```python
{"$or": [
    {"$and": [{"course_id": {"$in": [1]}}, {"scope": {"$eq": "course"}}]},
    {"$and": [{"scope": {"$eq": "personal"}}, {"owner_id": {"$eq": 2}}]},
]}
```

教师可见集合 = 本人负责课程下的全部资料

```python
{"course_id": {"$in": [1, 2]}}
```

**无可见资料时返回 `None`**，`VectorStore.search` 遇到 `None` 直接返回空列表，**绝不退化为全库检索**，这是防止权限失效的第一道闸门。

### 实时性

权限条件在每次检索时实时计算，因此：

- 学生退课：立即失去该课程资料可见性（已验证）
- 重新选课：立即恢复（已验证）
- 资料删除：立即不可检索（先删向量再删业务数据）

不需要清理任何缓存或历史索引。

---

## 二、环境

| 组件 | 版本 |
|---|---|
| 平台 | WSL2 + Ubuntu 24.04.2 LTS |
| Python | 3.12.3 |
| pyseekdb | 1.4.0.post1 |
| pylibseekdb | 1.4.1.post2 |
| Embedding | BAAI/bge-small-zh-v1.5（512 维，CPU） |
| 业务元数据 | SQLite |
| LLM | DeepSeek deepseek-flash（可选） |

复用实验1已配好的 `~/seekdb-labs/lab1/.venv` 与本地 BGE 模型。

---

## 三、架构

### 存储分工

| 存储 | 职责 | 关键表/集合 |
|---|---|---|
| SQLite | 业务关系与元信息 | users, courses, enrollments, materials, material_chunks, qa_logs |
| SeekDB | 向量与相似度检索 | material_chunks 集合（512 维 HNSW） |

两者通过 `material_id` / `chunk_id` 关联。SQLite 管"谁有什么"，SeekDB 管"什么最相似"。

业务关系（选课、容量、唯一约束）用关系库表达更自然，且能在事务里保证一致性，这是刻意分工。

### 权限字段必须在 metadata 里

写入 SeekDB 的每个分块都带：

```
course_id, owner_id, scope, material_id, kind, title, chunk_index
```

其中 `course_id` / `owner_id` / `scope` 三个字段是权限过滤的依据，缺一不可，否则无法构造 where 条件。

### 模块结构

```
app/
  config.py         配置与路径
  db.py             SQLite 建表与连接
  authz.py          权限判定 + where 构造（核心）
  errors.py         业务异常
  vector_store.py   向量库封装（写入 / 带过滤检索）
  services.py       用户/课程/选课/资料/统计
  rag.py            检索 + 引用 + 生成
scripts/
  seed.py               初始化演示数据
  verify_authz.py       权限隔离验证
  verify_proof_exact.py 检索层过滤决定性证明
  demo.py               端到端演示
```

---

## 四、演示数据

| 账号 | 角色 | 说明 |
|---|---|---|
| zhangming / pass123 | 教师 张明 | 负责 CS201、CS202 |
| alice / pass123 | 学生 李小明 | 选了 CS201，有个人笔记 |
| bob / pass123 | 学生 王小红 | 只选 CS202，有私密成绩 |

内置资料：

- 教师上传 CS201 三份课程资料（函数依赖、规范化理论、教学大纲）
- alice 的个人学习笔记（自己可见）
- bob 的私密成绩（仅 bob 可见，用于权限隔离测试）

内容围绕 BCNF 与 3NF 的区别组织，正好对应题目里的示例问题。

---

## 五、异常处理

| 场景 | 处理方式 | 异常类 |
|---|---|---|
| 重复选课 | 检测 active 状态 | DuplicateEnrollError |
| 容量不足 | 统计 active 人数后拒绝 | CourseFullError |
| 退课后重选 | 复用记录改回 active | 无 |
| 未选课访问资料 | 检索层 where=None + 业务层校验 | NotEnrolledError |
| 越权修改/删除 | 断言 owner 与课程归属 | PermissionError / AuthError |
| 文件类型不合规 | 扩展名白名单 | InvalidFileError |
| 文件过大 | 2 MB 上限 | InvalidFileError |
| 上传失败 | 落盘/向量化失败回滚并清理 | UploadFailedError |

---

## 六、运行方式

```bash
cd ~/seekdb-labs/course-kb
./run.sh scripts/seed.py               # 初始化演示数据
./run.sh scripts/verify_authz.py       # 权限隔离验证
./run.sh scripts/verify_proof_exact.py # 检索层过滤证明
./run.sh scripts/demo.py               # 端到端演示
```

带 LLM 需先设置：

```bash
export DEEPSEEK_API_KEY=sk-xxx
```
---

## 七、开发记录

技术决策与踩坑详情见 [docs/devlog.md](docs/devlog.md)，要点：

| 问题 | 根因 | 解决 |
|---|---|---|
| RAG 回答被截断 | deepseek-flash 默认开思考，reasoning 占用 completion 预算（512 中占 410） | max_tokens 提到 2048 + 显式关闭 thinking |
| seed.py 无法重复运行 | 清理逻辑只打印未删除 data 目录 | 真正 rmtree 整个 data 目录 |
| 容量测试误报 | 测试设计错误，2/2 未超限 | 增加第三名学生 carol 专测容量 |

## 八、验证结果汇总

| 验证项 | 结果 |
|---|---|
| 权限隔离（他人隐私不可见） | 通过 |
| bob 可检索自己的隐私 | 通过 |
| 未选课课程无任何资料可见 | 通过 |
| 教师仅见自己课程资料 | 通过 |
| 双源检索（课程+个人） | 通过 |
| 退课立即失去可见性 | 通过 |
| 重新选课恢复可见性 | 通过 |
| 检索层过滤（非事后过滤） | 通过，决定性实验 |
| 重复选课 / 容量满 / 未选课上传 | 通过 |
| 非法类型 / 超大文件 / 越权删除 | 通过 |
| LLM 完整回答 + 引用溯源 | 通过 |


## 八、Web 后端（第 2 轮新增）

Web 不再是纯静态演示，`app/server.py`（纯标准库）提供实时 API 并托管 `web/`：

```bash
cd ~/seekdb-labs/course-kb
export DEEPSEEK_API_KEY=sk-xxx
./serve.sh                       # 启动 http://127.0.0.1:8600
```

接口：

| 接口 | 说明 |
|---|---|
| GET /api/health | 健康检查 |
| GET /api/meta | 用户/课程/示例问题 |
| GET /api/perspective?actor=alice | 某身份的可见资料与 KPI |
| POST /api/ask | 实时 RAG 问答（真实检索 + LLM） |

冒烟测试：`bash scripts/test_api.sh`（需先 `./serve.sh` 启动）。

前端「提问」按钮现在真正 `POST /api/ask`；后端未启动时自动回退到预生成数据。详情见 `docs/devlog.md` 第 2 轮。

## 九、写接口（第 3 轮新增）

后端现已支持选课、退课、上传、删除、建课（均带权限校验）：

| 接口 | 说明 |
|---|---|
| POST /api/enroll | 学生选课（容量检查 / 重复选课 / 退课重选） |
| POST /api/drop | 学生退课 |
| POST /api/upload | 上传资料（选课 + 类型/大小校验 + 分块向量化） |
| POST /api/delete-material | 删除资料（先删向量再删业务数据） |
| POST /api/create-course | 教师建课 |

回归：`bash scripts/regression.sh`（读接口 + 写接口全量）。详情见 `docs/devlog.md` 第 3 轮。

## 十、Web 写操作入口（第 4 轮新增）

Web 界面现在能演示完整业务闭环，不再只读：

| 功能 | 入口 |
|---|---|
| 选课 / 退课 | 顶部导航「课程」视图，按钮实时调用后端 |
| 上传资料 | 「资料」视图底部表单（上传为个人资料） |
| 删除资料 | 资料表「删除」列（仅个人资料） |

写操作成功后前端自动 `GET /api/perspective` 刷新当前身份的 KPI、可见范围比例条与资料列表，权限变化立即反映在界面上。详情见 `docs/devlog.md` 第 4 轮。

## 十一、实验报告（第 5 轮）

完整实验报告见 `docs/report.md`，对照题目要求逐条梳理：7 项基本业务功能 + 智能功能（双源 RAG + 检索层权限过滤）+ 数据库设计 + 评分自评。所有结论来自实测证据。

## 十二、上传表单按角色区分（第 6 轮新增）

上传资料的 scope 随身份自动切换：

- 教师 → 「上传为课程资料」（scope=course），课程下拉为本人负责的课程
- 学生 → 「上传为个人资料」（scope=personal），课程下拉为本人已选课程

修复了 `perspective()` 缺 `user_id` 字段的连带 bug，前端初次加载与身份切换都改为先拉实时视角。详情见 `docs/devlog.md` 第 6 轮。

## 十三、真实登录（第 7 轮新增）

Web 现在是**真实登录**（不再是身份下拉）：

- 未登录 → 登录页（用户名 + 密码）
- 登录成功后进入四视图，顶栏显示当前用户 + 退出按钮
- 密码错误 / 用户不存在 → 401 提示

演示账号：`zhangming / pass123`（教师）、`alice / pass123`（学生）、`bob / pass123`（学生）。详情见 `docs/devlog.md` 第 7 轮。

## 十四、会话持久化（第 8 轮新增）

登录态存入浏览器 localStorage：**刷新页面不再回到登录页**，退出后清除。身份校验仍在服务端 `POST /api/login`，localStorage 只做"记住当前是谁"，检索权限仍由后端实时计算，无越权风险。详情见 `docs/devlog.md` 第 8 轮。

## 十五、教师建课（第 9 轮新增）

「课程」视图新增「新建课程」表单（编号 / 名称 / 容量 / 描述），仅教师可见，建课成功后课程列表实时刷新。至此题目 7 项业务功能 + 智能功能 + 登录 + 会话 + 建课全部闭环。详情见 `docs/devlog.md` 第 9 轮。

## 十六、删除确认对话框（第 10 轮新增）

删除个人资料由原生 `confirm()` 换为项目内自定义确认对话框（遮罩 + 卡片 + 取消/删除），删除按钮用 `--negative` 红色，含 ARIA 可访问属性。至此文档列出的所有边界已闭环。详情见 `docs/devlog.md` 第 10 轮。

## 十七、截图与验收清单（第 11 轮新增）

`docs/screenshots/` 有 7 张真实运行截图，`docs/acceptance.md` 是截图索引 + 10 项验收清单 + 关键证据脚本指引。评分者可按清单逐项核对。详情见 `docs/devlog.md` 第 11 轮。
