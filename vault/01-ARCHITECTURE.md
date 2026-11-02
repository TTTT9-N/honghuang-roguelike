---
title: 系统架构与微信小游戏原生规范
status: frozen
updated: 2026-11-03
---

# 🏗️ 01-ARCHITECTURE：Godot 4.7 四层解耦与微信小游戏架构

> 关联导航：[[00-DASHBOARD]] | [[00-KANBAN]] | [[02-CONTRACTS]]

## 一、 跨平台与微信小游戏原生硬性约束 (Day-1 Constraints)
1. **渲染管线锁死**：`gl_compatibility` (OpenGL ES 3.0 / WebGL 2.0)，严禁使用 `Forward+` 专属体积雾或 Vulkan 计算着色器。
2. **移动端竖屏视口**：基准分辨率 `720 × 1280` (`9:16`)，拉伸模式 `canvas_items` + `expand`，顶部预留 `88px` 微信胶囊按钮安全区，底部设计为单手拇指操控区。
3. **像素渲染保真**：全局纹理过滤设为 `Nearest (0)`，角色规格统一 `32×32` 或 `64×64`，图标 `32×32`。
4. **包体与运行时禁令**：
   - 首包严格控制在 **4MB 以内**，核心逻辑与 JSON 表随主包加载，秘境贴图与音频按分包异步加载。
   - **100% 纯 GDScript 4.7 强类型实现**，严禁引入 C# 或任何 C++ GDExtension 插件（微信小游戏不支持 Wasm 多线程动态链接）。

---

## 二、 专为“AI主程序”设计的四层物理隔离架构

```mermaid
flowchart TD
    subgraph L1_Core ["1. 核心冻结层 (res://src/core/ - 验收后 @FROZEN)"]
        EB["EventBus.gd (全局信号总线)"]
        DM["DataManager.gd (JSON配置只读加载)"]
        SM["SaveManager.gd (兼容微信WXMEMFS存档层)"]
    end

    subgraph L2_Data ["2. 纯数据配置层 (res://data/ - 成员B主控)"]
        SK["skills.json (先天功法与Tag表)"]
        MS["monsters.json (洪荒异兽波次表)"]
        EV["events.json (300+预生成奇遇缓存池)"]
    end

    subgraph L3_Systems ["3. 玩法业务层 (res://src/combat/ & synth/ & world/)"]
        CB["肉鸽战斗引擎 (Player / WaveSpawner / ObjectPool)"]
        SY["乾坤八卦合成炉 (Tag匹配 + AI赋名 + 原子组件挂载)"]
        WD["山海舆图AI奇遇 (DeepSeek 4.1f 异步流 + 本地降级)"]
    end

    subgraph L4_Atomic ["4. 原子词条组件槽 (res://src/components/skills/)"]
        C1["Comp_MultiShot.gd (多重弹道)"]
        C2["Comp_ChainLightning.gd (紫霄雷链)"]
        C3["Comp_BurnDOT.gd (九昧真火)"]
        C4["Comp_OrbitSword.gd (诛仙剑阵环绕)"]
    end

    L2_Data --> DM
    DM --> L3_Systems
    L3_Systems <-->|仅通过信号通信，零硬编码路径| EB
    SY -->|读取JSON动态拼装| L4_Atomic
```

---

## 三、 目录所有权与两人分工边界
- **`res://src/core/` & `res://src/combat/` & `res://src/synth/`**：由 **成员 A** 驱动 **Codex / Workbuddy** 编写维护，单文件严格 `< 200 行`。
- **`res://data/*.json` & `res://assets/` & `res://src/ui/`**：由 **成员 B** 驱动 **Gemini / PixelLab** 扩充维护。修改 JSON 数值或替换贴图无需改动任何 `.gd` 源码即可在游戏内直接生效。
