# Web 界面 — 设计报告

## 交付物

`course-kb/web/` 目录，纯静态（无构建、无框架），打开 `index.html` 即可演示：

```
web/
├── index.html   结构
├── styles.css   样式（achromatic-ledger 风格）
├── app.js       渲染逻辑
└── data.js      由后端真实导出（scripts/export_data.py 生成）
```

数据不是前端编的：`export_data.py` 复用后端 `app/rag.py` 的 `retrieve` / `ask`，把**三个身份视角**的真实检索结果与 LLM 回答导出为 `data.js`。切换身份、切换问题、切换资料范围全部实时重算。

## 风格（draw 结果）

- **style**: `achromatic-ledger`（light），seed 2046180612，kind `workspace`
- **shell**: 无侧边栏 —— 46-48px 顶栏 + 居中 1120px 列
- **redraws**: 无（style、shell 均按 sheet 原样采用）
- **face**: ledger 蓝灰底 `#f2f4f7` + 唯一数据色 `#1d5fbf`，只落在「个人资料」这个语义上
- **允许项**: Geist Mono 用于 chunk_id 与课程编号（sheet 的 type 系统明确指派 mono 给 IDs/keys，lint 报 mono WARN 属预期）

## 签名元素（产品独有）

**检索可见范围比例条**（`scope-bar`）：黑色段 = 课程资料，蓝色段 = 个人资料，比例实时来自当前身份的可见资料。这是把题目最硬的要求——「权限隔离」——直接画成数据可视化：切换身份，比例条立刻变化（alice 是 75/25，bob 是 0/100）。

配合 **问答页的引用溯源**：每条引用的 scope pill 用同一套语义色（个人资料蓝、课程资料黑），让"越权资料进不了候选集"这件事在界面上可读。

## 每屏的问题（app-screens §2.2）

| 屏 | 问题 | 最大元素 |
|---|---|---|
| 总览 | 这门课里我能看到多少资料？ | 检索可见范围比例条 |
| 资料 | 我能看到哪些资料？ | 资料表（按范围筛选） |
| 问答 | 结合资料，答案是什么、依据是哪几条？ | 回答 + 引用溯源列表 |

没有画图（§6：只有 2/5/7 这几个数，图表反而多余）。

## 验证结果

- `inspect.mjs`：**0 FAIL, 0 WARN**（1440 / 768 / 390 三档）
- 真浏览器冒烟（headless Chrome + dsh-browser）：
  - 总览渲染正确，KPI、比例条、资料列表、课程列表齐全
  - 问答页：alice 的 BCNF 问题 → 回答 + 4 条引用（个人资料蓝、课程资料黑）
  - **身份切换 alice→bob**：总览变为「可见 1 份、个人 1」，问答页显示王小红私密成绩（距离 0.7224）——权限隔离在界面上真实可见

## 修过的问题

1. `renderAsk` 未定义导致 `render()` 抛异常 → 问答页空白。已补上。
2. 切身份后问答页残留上一个身份的答案 → 切身份时重置为当前身份第一个可用问题。

## 运行

```bash
cd ~/seekdb-labs/course-kb
# 1) 重新生成 data.js（可选，需要后端已 seed）
DEEPSEEK_API_KEY=sk-xxx ./run.sh scripts/export_data.py
# 2) 打开 web/index.html（浏览器直接打开即可，或任意静态服务器）
```
