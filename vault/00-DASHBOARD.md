# 🧭 《像素修仙：洪荒肉鸽》双屏作战指挥中心 (Dashboard)

> **欢迎来到左屏 Obsidian 指挥中心！**
> 在右屏 VS Code 中与 **Workbuddy (Gemini / Codex / DeepSeek 4.1f)** 对话时，AI 会自动读取并实时拨动本知识库中的看板与任务卡。

---

## 📌 核心导航索引 (Core Index)
- 📊 **全局任务看板**：[[00-KANBAN]] *(打开此文件或切换为 Kanban 视图实时监控卡片流转)*
- 🎮 **游戏整体游玩方式与核心逻辑总纲**：[[07-GAMEPLAY-DESIGN]] *(PM × Analyst 联合梳理：幸存者操作/挂机/三选一 × Noita法器槽位编程与八卦炉联动规则)*
- 🎯 **竞品深度拆解与突围报告**：[[06-COMPETITOR-ANALYSIS]] *(魔法工艺/通神榜/向僵尸开炮/我要当老祖 拆解与反推设计)*
- 📚 **开发教程、免商素材与开源参考库**：[[05-DEV-RESOURCES]] *(幸存者×Noita 教程、CC0免商美术音效与GitHub开源仓)*
- 👥 **团队岗位定位与分工扩展规范**：[[04-TEAM-ROLES]] *(总制作人与联合制作人权责、Agent统帅矩阵与新人扩展机制)*
- 🧠 **项目全局决策与防失忆快照**：[[03-PROJECT-CONTEXT]] *(团队背景、专升本合规策略、技术定型与云资源配置)*
- 🏗️ **系统架构蓝图**：[[01-ARCHITECTURE]] *(Godot 4.7 横屏1280×720四层解耦架构与微信小游戏规范)*
- 🔒 **接口与信号契约锁**：[[02-CONTRACTS]] *(EventBus 全局信号签名、Noita四类法术原语 JSON Schema)*
- 🖥️ **终端 Agent (Gemini / Codex CLI) 调用审计账本**：[[TERMINAL-AGENT-USAGE]] *(实时追踪 8 大角色对本机 Codex 与 Gemini 的真实调用记录)*
- 📝 **每日交接与踩坑日志**：[[DAILY-LOG]] *(跨成员、跨 AI 会话的持久记忆账本)*

---

## 🤖 Agent 角色容器矩阵 (8大角色人格已由 BMB 全面激活 · 待命出击)
1. [[Agent-01-Analyst]] — `@analyst` | **📊 01-调研与分析 (Analyst)** | 人格：`已激活 (洪荒考据×数值拆解)` | 状态：`待命`
2. [[Agent-02-PM]] — `@pm` | **📋 02-产品与策划 (PM)** | 人格：`已激活 (看板统管×心流控盘)` | 状态：`待命`
3. [[Agent-03-Architect]] — `@architect` | **🏗️ 03-系统架构 (Architect)** | 人格：`已激活 (四层解耦×信号契约锁)` | 状态：`待命`
4. [[Agent-04-UX]] — `@ux` | **🎨 04-交互与UI设计 (UX/UI)** | 人格：`已激活 (横屏操控×槽位交互)` | 状态：`待命`
5. [[Agent-05-Dev]] — `@dev` | **💻 05-主程开发 (Dev)** | 人格：`已激活 (强类型GDScript×60帧性能)` | 状态：`待命`
6. [[Agent-06-QA]] — `@qa` | **🛡️ 06-质量测试保证 (QA)** | 人格：`已激活 (四道门禁×极限边界测试)` | 状态：`待命`
7. [[Agent-07-Art]] — `@art` | **🖌️ 07-视觉美术 (Art)** | 人格：`已激活 (像素美学×Shader特效与素材库)` | 状态：`待命`
8. [[Agent-08-Audio]] — `@audio` | **🎵 08-音乐音效 (Audio)** | 人格：`已激活 (国风BGM×战斗SFX防爆音与素材库)` | 状态：`待命`

```dataview
TABLE role_slot AS "角色槽位", persona_status AS "人格状态", task_status AS "任务状态", invoke_cmd AS "唤醒指令"
FROM "agents"
SORT file.name ASC
```

---

## 🗂️ 第一阶段核心任务卡与 A/B 双轨分流 (Week 1–2 MVP Stories)
- **A 轨（`#需QA` / `qa_required: true`）**：代码开发与数值配置任务，`🔥 进行中` 完成后必须先进入 **`🛡️ QA测试`** 过自动化门禁，通过后再转入 **`🧪 待验收`** 交由总制作人终审。
- **B 轨（`#免QA` / `qa_required: false`）**：UX 视觉设定、讨论与调研任务，`🔥 进行中` 完成后**直接跳过 QA 进入 `🧪 待验收`**。

0. [[S1.0-洪荒视觉风格与大创申报准备]] — `B轨 (#免QA)` | 负责人：队友 (`01-Analyst` + `04-UX`)
1. [[S1.1-全局信号总线与数据加载器]] — `A轨 (#需QA)` | 负责人：总制作人 (`05-Dev`) + 队友 (`01-Analyst`)
2. [[S1.2-横屏幸存者清屏与自动索敌战斗]] — `A轨 (#需QA)` | 负责人：总制作人 (`05-Dev`)
3. [[S1.3-八卦乾坤炉功法合成系统]] — `A轨 (#需QA)` | 负责人：总制作人 (`05-Dev`) + 队友 (`01-Analyst`)
4. [[S1.4-洪荒山海舆图AI动态奇遇]] — `A轨 (#需QA)` | 负责人：总制作人 (`05-Dev`) + 队友 (`01-Analyst`)

---

## 📈 Task-Master × Dataview 实时状态与模型分流总表 *(安装 Dataview 插件后自动生效)*
```dataview
TABLE tm_id AS "TM#", status AS "当前状态", complexity_score AS "复杂度(1-10)", recommended_model AS "AI模型分流建议", depends_on AS "前置依赖", route_track AS "QA轨道", owner AS "负责角色"
FROM "stories"
SORT tm_id ASC
```

---

## 💬 右屏 VS Code 常用唤醒暗号 (Quick Prompts)
- **早间开工**：`早！扫一眼左屏 00-KANBAN.md 里进行中的卡片，同步上下文并告诉我实现方案。`
- **需求变更**：`我在左屏改了 [[S1.3-八卦乾坤炉功法合成系统]] 的规则，请重新读取并评估对 [[02-CONTRACTS]] 的影响。`
- **报错排查**：`按 F6 实机测试报错如下，先别改代码！结合 [[01-ARCHITECTURE]] 分析根因并给 2 个修复选项。`
- **收工归档**：`当前卡片验收通过！请把它挪到 00-KANBAN.md 的已完成列，更新 [[DAILY-LOG]] 并生成 git commit。`
