仅静态读取指定三个文件；未运行 Shell、编译或检查资源文件是否存在。

1. **纹理路径与四态 FSM**
   - 路径统一为 `res://assets/sprites/`。玩家四态及战斗触发已接通：待机、御剑移动、攻击、诛仙施法；施法优先于攻击，锁定结束回到移动/待机。
   - **风险**：[StageDirector.gd:53](<D:/workbuddy work/像素修仙游戏/src/combat/StageDirector.gd:53>) 仅检查 `.tres` 存在，未验证类型、动画名及帧数；运行时向 `res://` 保存资源且忽略返回值，导出环境下不可靠。
   - 怪物/VFX 的 `SpriteFrames` 已构建，但战斗仍直接裁切总图集，尚未使用这些动画资源。

2. **八种仙侠障碍与三阶段地图**
   - 八种障碍均有绘制和圆形推离；玩家、普通怪物接入，Boss 与弹幕绕过障碍。
   - **明确缺陷**：[StageDirector.gd:144](<D:/workbuddy work/像素修仙游戏/src/combat/StageDirector.gd:144>) 排除了中心重合情况，实体落在障碍中心时不会被推出；单次位置修正也可能高速穿透。
   - 阶段按 **1–4 / 5–9 / 10波**切换名称、底色、地砖和冲击波；障碍布局保持一致，属于同场景视觉换阶段。

3. **HUD 图标与行数**
   - `AtlasTexture` 按 **32×32、每行8格**绑定，覆盖23张符诏和6项淬炼；槽位、三选一及功能按钮均有图标。
   - **明确缺陷**：Tab 换法器未刷新切换按钮图标，更新只在按钮点击回调内发生（[HudController.gd:62](<D:/workbuddy work/像素修仙游戏/src/ui/HudController.gd:62>)、第96行）。
   - 物理行数（含注释、空行）：**StageDirector 183、BattleSandbox 198、HudController 200**，全部符合 ≤200 行，后两者余量很小。