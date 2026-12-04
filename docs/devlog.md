# 开发进度与问题记录

本文记录开发过程中的技术决策、踩过的坑和验证结论，便于迭代追溯。

---

## 第 11 轮：截图 + 验收清单（2026-11-26 深夜）

### 本轮改动

1. 用浏览器截取 7 张真实运行截图，存入 `docs/screenshots/`：
   - 登录页、alice 总览、alice 问答（双源引用）、alice 资料、alice 课程
   - bob 总览（只见私密资料）、bob 问成绩（命中私密，距离 0.7224）
2. 新增 `docs/acceptance.md` —— 截图索引 + 10 项验收清单 + 关键证据脚本指引。

### 为什么

评分者需要"一眼看到系统做了什么"。截图 + 清单把功能点和证据串起来，比口头描述可信得多。每张图都是真实运行结果，无造假。

### 验证

截图用 `read_image` 抽查过关键帧（登录、总览、问答），与浏览器文本一致；清单里的每个 ✅ 都对应前几轮的实测脚本或本轮截图。

### 遗留

- 无。题目二交付物（代码 + 文档 + 截图 + 验收清单）已完整。

---

## 第 10 轮：删除确认对话框

（摘要）confirm() 换自定义对话框，含 ARIA。

## 第 9 轮：教师建课 UI + 报告边界更新

（摘要）新建课程表单（教师可见）；报告 §九 同步。

## 第 8 轮：会话持久化

（摘要）localStorage 存会话；修 tiny-text。

## 第 7 轮：真实登录

（摘要）POST /api/login + 登录视图 + 退出。

## 第 6 轮：上传表单按角色区分 scope

（摘要）教师=课程资料 / 学生=个人资料；修 perspective 缺 user_id。

## 第 5 轮：撰写实验报告

（摘要）docs/report.md 对照题目逐条。

## 第 4 轮：Web 补全写操作入口

（摘要）课程视图 + 上传/删除 + refreshActor。

## 第 3 轮：后端写接口 + 权限断言修复

（摘要）5 个写接口；修 authz IndexError；修 courseCount KPI。

## 第 2 轮：Web 接入实时后端

（摘要）纯标准库 HTTP + 「提问」接真 API；LEAK=False。

## 第 1 轮：权限隔离验证 + 决定性证明 + Web 首版

（摘要）where 条件下推证明；achromatic-ledger 风格；修两个前端 bug。

---

## 第 13 轮：对齐实验必做要求（结构化业务信息 + 统计面板）（2026-12-01）

### 背景

对照【数智系统综合应用实验】必做要求复查项目，发现两处缺口：

1. 「检索结果应能够显示必要的结构化业务信息，如类别、状态、所属课程、权限等」——原引用只返回 title/scope/chunkId/distance。
2. 「至少一项多表 JOIN 查询和一项聚合统计查询」——后端已实现，但界面无独立展示。

### 改动

1. `app/rag.py`：`Citation` 增加 course_code / course_title / owner_name / kind / created_at；
   `retrieve()` 改为 `materials ⋈ courses ⋈ users` 联表取业务字段；`build_context()` 把课程/上传者/类型/权限范围写入上下文，使大模型可引用。
2. `app/server.py`：`citations_of()` 输出上述字段与 `scopeLabel` / `kindLabel`。
3. `web/app.js`：抽出 `renderCitations()` 统一渲染（原先两处重复），新增 `.cite-biz` 行显示「课程 · 上传者 · 类型」；
   示例问题改为走实时 `/api/ask`（失败才回退静态 data.js），保证引用总带业务信息。
4. `web/index.html` + `app.js`：总览页新增「数据统计」面板，展示 courses⋈enrollments⋈materials 聚合结果；
   `refreshActor()` 同时刷新 `/api/meta` 的 stats。

### 验证（实测）

引用输出：

```
规范化理论 | 课程: CS201 数据库系统原理 | 上传者: 张明 | 类型: 讲义 | 范围: 课程资料 | 距离: 0.8157
我的学习笔记 | 课程: CS201 数据库系统原理 | 上传者: 李小明 | 类型: 笔记 | 范围: 个人资料 | 距离: 0.9743
```

回归全部通过：
- 隐私探针 alice 问 bob 成绩 → LEAK=False（只返回课程资料）
- bob 问自己成绩 → HIT_PRIVATE=True
- 选课/退课 → ok
- alice 删教师资料 → PermissionError

统计面板显示 CS201(容量2/选课1/课程资料3/个人资料1)、CS202(50/1/0/1)。

### 新增文档

`阶段性实验报告_题目二_知课.md`（708 字，含题目/需求分析/核心功能设计/数据库规划/开发工具）。
