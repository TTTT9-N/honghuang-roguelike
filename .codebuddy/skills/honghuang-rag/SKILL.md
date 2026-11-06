---
name: honghuang-rag
description: 【洪荒修仙RAG知识库】当用户提问、游戏配表、奇遇文案或任务中命中关键词“洪荒、修仙、RAG、佛本是道、法宝、先天灵宝、先天至宝、三清、十二祖巫、巫妖、杀劫、境界、斩三尸、诛仙阵、都天神煞、周天星斗、周青”等时自动触发（BLOCKING REQUIREMENT）。第一时间调用 mcp__honghuang-rag__honghuang_rag_search 工具或执行 python tools/honghuang_rag/fobenshidao_rag_system.py 检索213万字《佛本是道》原著RAG向量库，确保所有设定与回答具备明确的[第X章《章节名》]原著溯源，杜绝模型幻觉。
---

# ☯️ 《佛本是道》中国洪荒流修仙 RAG 知识库技能插件 (honghuang-rag)

## 1. 强制自动触发条件 (Auto-Trigger Rules)
当用户的输入、当前执行的任务卡（Story）或 Agent 间的协作涉及以下任意关键词或意图时，**必须第一时间自动触发本 RAG 检索**：
- **核心触发词**：`洪荒`、`修仙`、`RAG`、`佛本是道`、`梦入神机`、`周青`
- **设定触发词**：`先天至宝`、`先天灵宝`、`法宝`、`三清`（老子/元始/通天）、`女娲`、`接引`、`准提`、`十二祖巫`、`妖族`（帝俊/太一/鲲鹏）、`阐教`、`截教`、`西方教`、`天道宗`、`杀劫`、`封神`、`因果业力`、`境界`、`大罗金仙`、`斩三尸`、`盘古真身`、`诛仙剑阵`、`十二都天神煞大阵`、`周天星斗大阵`

## 2. 执行检索的两种标准通道 (Dual Execution Channels)

### 通道 A：優先调用已挂载的 `honghuang-rag` MCP 工具
使用 `ToolSearch` 加载并调用以下 MCP 工具：
1. `mcp__honghuang-rag__honghuang_rag_search({ "query": "<检索问题或关键词>", "top_k": 4 })`
   - 执行 256 维稠密语义向量 + L2 归一化精确倒排余弦 + 洪荒专名实体加权混合检索。
2. `mcp__honghuang-rag__honghuang_lore_lookup({ "keyword": "<维度名或实体名>" })`
   - 可选维度：`worldview_and_laws`、`characters_and_factions`、`cultivation_realms`、`treasures_and_artifacts`、`spells_and_arrays`、`relations`。
3. `mcp__honghuang-rag__honghuang_chapter_reader({ "chapter_seq": 1, "max_chars": 2000 })`
   - 读取《佛本是道》第 `1~471` 章中任意一章的清洗后原文。

### 通道 B：命令行直连检索（当 MCP 尚未点击 Trust 启用时的零延迟兜底）
直接通过 Bash 工具运行：
```bash
python tools/honghuang_rag/fobenshidao_rag_system.py --query "<检索问题或洪荒修仙关键词>" --top-k 4
```

## 3. 输出与防幻觉溯源规范 (Zero-Hallucination Citation Rule)
- 凡引用本 RAG 库產出的洪荒修仙设定、法宝威能、境界划分或剧情事件，必须在回答或配表注释中保留明确的章节溯源标签，格式为：**`[出处：第X章《章节标题》| chXXX_ckYY]`**。
- 严禁脱离原著检索证据凭空捏造章节号或引文。
