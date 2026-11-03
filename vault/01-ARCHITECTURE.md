---
title: 系统架构与微信小游戏原生规范 (横屏 1280x720 · 幸存者外壳 × Noita内核)
status: frozen
updated: 2026-11-03
---

# 🏗️ 01-ARCHITECTURE：Godot 4.7 四层解耦架构（横屏幸存者 × Noita法术编程）

> 关联导航：[[00-DASHBOARD]] | [[00-KANBAN]] | [[02-CONTRACTS]] | [[05-DEV-RESOURCES]]

## 一、 跨平台与微信小游戏原生硬性约束 (Day-1 Constraints)
1. **渲染管线锁死**：`gl_compatibility` (OpenGL ES 3.0 / WebGL 2.0)，严禁使用 `Forward+` 专属体积雾或 Vulkan 计算着色器。
2. **移动端横屏视口与操控布局**：
   - 基准分辨率 **`1280 × 720` (`16:9` 横屏，`orientation=0`)**，拉伸模式 `canvas_items` + `expand`；
   - **左半屏**：左手拇指动态虚拟摇杆（兼顾 PC 端 WASD 移动）；
   - **右半屏**：默认自动索敌释放本命法器法术链，同时支持右手点击切换本命法器/释放元神大招（避开右上角微信胶囊按钮安全区 `120×48px`）；
   - **顶部/升级面板**：利用 `1280px` 充裕横向宽度，直观展示 **《Noita》式从左至右的法器槽位序列（`[触发符] → [多重符] → [修正符] → [投射物]`）**。
3. **像素渲染保真**：全局纹理过滤设为 `Nearest (0)`，角色规格统一 `32×32` 或 `64×64`，法术符诏图标 `32×32`。
4. **包体与运行时禁令**：
   - 首包严格控制在 **4MB 以内**，核心逻辑与 JSON 表随主包加载，秘境贴图与音频按分包异步加载。
   - **100% 纯 GDScript 4.7 强类型实现**，严禁引入 C# 或任何 C++ GDExtension 插件（微信小游戏不支持 Wasm 多线程动态链接）。

---

## 二、 专为“幸存者外壳 + Noita 法术合成内核”设计的四层架构

```mermaid
flowchart TD
    subgraph L1_Core ["1. 核心冻结层 (res://src/core/ - 验收后 @FROZEN)"]
        EB["EventBus.gd (全局信号总线)"]
        DM["DataManager.gd (法器/法术原语/奇遇JSON加载)"]
        SM["SaveManager.gd (兼容微信WXMEMFS存档层)"]
    end

    subgraph L2_Data ["2. 纯数据配置层 (res://data/ - 队友 01-Analyst 主控)"]
        WD_JSON["wands.json (本命法器槽位数/充能/灵力表)"]
        SK_JSON["skills.json (Noita四类法术原语：投射/修正/多重/触发)"]
        MS_JSON["monsters.json (洪荒异兽环形波次表)"]
        EV_JSON["events.json (300+预生成山海奇遇缓存池)"]
    end

    subgraph L3_Systems ["3. 玩法业务层 (res://src/combat/ & synth/ & world/)"]
        CB["幸存者清屏引擎 (横屏走位 / 环形刷怪 / 对象池 / 磁吸拾取)"]
        WC["Noita式法器编译器 WandCompiler.gd (左至右抽取/回绕/触发嵌套)"]
        BF["乾坤八卦合成炉 BaguaFurnace.gd (二合一槽位压缩 + AI赋名)"]
        WE["山海舆图AI奇遇 WorldEventService.gd (改造法器槽位与乱序属性)"]
    end

    subgraph L4_Primitives ["4. 法术原语与修正组件槽 (res://src/components/skills/)"]
        P1["Trigger_OnHit (命中落点引爆子法术块)"]
        P2["Multicast_Burst (一气化三清多重散射)"]
        P3["Mod_ChainLightning (紫霄雷链弹射)"]
        P4["Mod_ElementalTrail (真火灼烧/毒瘴轨迹)"]
    end

    L2_Data --> DM
    DM --> L3_Systems
    L3_Systems <-->|仅通过信号通信，零硬编码路径| EB
    WC & BF -->|编译生成 CastBlock 数据包| L4_Primitives
    L4_Primitives -->|注入弹道对象池释放| CB
```

---

## 三、 目录所有权与两人分工边界
- **`res://src/core/` & `res://src/combat/` & `res://src/synth/`**：由 **总制作人（您）** 统帅 `02-PM / 03-Architect / 05-Dev / 06-QA` 编写与验收，单文件严格 `≤ 200 行`。
- **`res://data/*.json` & `res://assets/` & `res://src/ui/`**：由 **联合制作人（队友）** 统帅 `01-Analyst / 04-UX` 扩充维护。
