# 🧭 《像素修仙：洪荒肉鸽》双屏作战指挥中心 (Dashboard)

> **欢迎来到左屏 Obsidian 指挥中心！**
> 在右屏 VS Code 中与 **Workbuddy (Gemini / Codex / DeepSeek 4.1f)** 对话时，AI 会自动读取并实时拨动本知识库中的看板与任务卡。

---

## 📌 核心导航索引 (Core Index)
- 📊 **全局任务看板**：[[00-KANBAN]] *(打开此文件或切换为 Kanban 视图实时监控卡片流转)*
- 🏗️ **系统架构蓝图**：[[01-ARCHITECTURE]] *(Godot 4.7 四层解耦架构与微信小游戏适配规范)*
- 🔒 **接口与信号契约锁**：[[02-CONTRACTS]] *(EventBus 全局信号签名、JSON 数据 Schema 与原子组件注册表)*
- 📝 **每日交接与踩坑日志**：[[DAILY-LOG]] *(跨成员、跨 AI 会话的持久记忆账本)*

---

## 🗂️ 第一阶段核心任务卡 (Week 1–2 MVP Stories)
1. [[S1.1-全局信号总线与数据加载器]] — `status: in-progress` | 负责人：成员A (系统) +成员B (配表)
2. [[S1.2-竖屏肉鸽移动与自动索敌战斗]] — `status: backlog` | 负责人：成员A (战斗手感与刷怪器)
3. [[S1.3-八卦乾坤炉功法合成系统]] — `status: backlog` | 负责人：成员A (合成器) + 成员B (配方与Prompt)
4. [[S1.4-洪荒山海舆图AI动态奇遇]] — `status: backlog` | 负责人：成员B (奇遇库与UI) + 成员A (异步接口)

---

## 📈 Dataview 实时状态自动汇总 *(安装 Dataview 插件后自动生效)*
```dataview
TABLE status AS "当前状态", owner AS "负责角色", phase AS "所属阶段", files_touched AS "关联代码文件"
FROM "stories"
SORT file.name ASC
```

---

## 💬 右屏 VS Code 常用唤醒暗号 (Quick Prompts)
- **早间开工**：`早！扫一眼左屏 00-KANBAN.md 里进行中的卡片，同步上下文并告诉我实现方案。`
- **需求变更**：`我在左屏改了 [[S1.3-八卦乾坤炉功法合成系统]] 的规则，请重新读取并评估对 [[02-CONTRACTS]] 的影响。`
- **报错排查**：`按 F6 实机测试报错如下，先别改代码！结合 [[01-ARCHITECTURE]] 分析根因并给 2 个修复选项。`
- **收工归档**：`当前卡片验收通过！请把它挪到 00-KANBAN.md 的已完成列，更新 [[DAILY-LOG]] 并生成 git commit。`
