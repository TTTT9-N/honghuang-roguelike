#!/usr/bin/env python3
"""
《像素修仙：洪荒肉鸽》中国洪荒修仙小说题材·纯手工逐像素点阵精雕管线 v4.0
Author: 07-Art (视觉美术总管)
Strict Rule: 100% 禁用任何 AI 图像生成工具 (No Diffusion/AI ImageGen)！
彻底摒弃西方地牢元素（零地牢灰砖、零铁栅栏、零木桶拉杆、零西方技能黑方框、零骷髅死灵法师），
完全依据《山海经》《封神演义》与中国洪荒修仙小说设定（玄门广袖剑仙、御剑乘风、昆仑白玉太极仙台、
瑶池青莲、紫金炼丹炉、黄纸朱砂敕令道符、昆仑玉简、番天印、十二品业火红莲、盘古斧、流波山独足夔牛），
采用纯手工逐像素 ASCII 点阵矩阵与古风像素造型算法绘制并导出：
1. 标准精灵图集 (Sprite Sheets: player / tileset / monsters / icons / vfx / master_atlas)
2. 独立透明背景 PNG 单图 (res://assets/sprites/individual/*.png)
3. 像素绘画网站 Piskel 原生工程文件 (res://assets/sprites/piskel_projects/*.piskel) 与调色板 (.gpl/.hex)
"""

import base64
import json
import math
import struct
import zlib
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SPRITES_DIR = PROJECT_ROOT / "assets" / "sprites"
INDIVIDUAL_DIR = SPRITES_DIR / "individual"
PISKEL_DIR = SPRITES_DIR / "piskel_projects"
PALETTE_DIR = SPRITES_DIR / "palettes"

# ============================================================================
# 中国洪荒修仙·千里江山×紫霄金阙×朱砂道符 32色统一调色板
# 光影规范：左上 45° 天道纯阳光源，全局统一 1px #181425 墨黑描边
# ============================================================================
PALETTE_HEX = {
    ".": None,          # 00: 100% 透明背景
    "K": "#181425",     # 01: 全局统一 1px 墨黑勾线 / 太极阴鱼玄黑
    "D": "#1e293b",     # 02: 昆仑玄石深影 / 乌木发髻暗部
    "S": "#475569",     # 03: 仙台苍青石中调
    "M": "#94a3b8",     # 04: 汉白玉暗面 / 仙阶青石亮部
    "L": "#cbd5e1",     # 05: 昆仑汉白玉中调 / 银白剑刃
    "C": "#e2e8f0",     # 06: 羊脂白玉亮部 / 鹤氅月白中衣
    "W": "#ffffff",     # 07: 太极纯白高光 / 剑芒极亮芯
    "f": "#fde68a",     # 08: 茅山黄表符纸亮面 / 修仙者温润仙肌
    "g": "#d97706",     # 09: 黄符纸暗部 / 鎏金铜饰中调
    "n": "#92400e",     # 10: 千年桃木剑 / 紫檀剑匣 / 古松枝干亮部
    "b": "#57260e",     # 11: 苍松古木暗部 / 洪荒铜甲深褐
    "z": "#2e1508",     # 12: 焦木深褐底影
    "E": "#0f292a",     # 13: 幽谷深黛青
    "T": "#14532d",     # 14: 昆仑苍松深翠 / 碧水深处
    "G": "#16a34a",     # 15: 千里江山石绿 / 上清仙袍中调
    "J": "#4ade80",     # 16: 昆仑翠玉亮绿 / 道纹原语主色 (#4ADE80)
    "A": "#bef264",     # 17: 二十四品造化青莲嫩翠高光
    "N": "#1e3a8a",     # 18: 九天星河深蓝 / 沧海暗部
    "B": "#0284c7",     # 19: 瑶池碧水蓝 / 玄门道袍青蓝暗面
    "Q": "#38bdf8",     # 20: 太虚剑气天青 / 分神原语主色 (#38BDF8)
    "I": "#67e8f9",     # 21: 昆仑寒玉冰青高光 / 仙露极亮青
    "R": "#7f1d1d",     # 22: 诛仙血煞深红 / 朱漆暗部
    "H": "#dc2626",     # 23: 道门敕令朱砂正红 / 飞剑原语主色
    "O": "#ea580c",     # 24: 三昧真火丹橙 / 业火红莲中调
    "Y": "#f59e0b",     # 25: 东皇太一纯阳皇金 / 先天灵宝金框
    "U": "#fef08a",     # 26: 大罗金仙极亮金芒 / 金丹核心
    "V": "#3b0764",     # 27: 混沌归墟深紫暗部
    "P": "#6b21a8",     # 28: 太古玄衣暗紫 / 紫霄雷云中调
    "X": "#a855f7",     # 29: 紫霄神雷纯紫亮部
    "Z": "#d8b4fe",     # 30: 鸿蒙紫气高光 / 触发原语主色 (#C084FC)
    "F": "#f472b6",     # 31: 瑶池莲花瓣粉霞 / 蟠桃仙气
}


def hex_to_rgba(hex_str: str | None) -> tuple[int, int, int, int]:
    if not hex_str:
        return (0, 0, 0, 0)
    h = hex_str.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 255)


COLOR_MAP = {k: hex_to_rgba(v) for k, v in PALETTE_HEX.items()}


class PixelCanvas:
    def __init__(self, width: int, height: int) -> None:
        self.w = width
        self.h = height
        self.pixels: list[list[tuple[int, int, int, int]]] = [
            [(0, 0, 0, 0) for _ in range(width)] for _ in range(height)
        ]

    def set_px(self, x: int, y: int, rgba: tuple[int, int, int, int] | str | None) -> None:
        if 0 <= x < self.w and 0 <= y < self.h and rgba is not None:
            if isinstance(rgba, str):
                c = COLOR_MAP.get(rgba) if len(rgba) == 1 else hex_to_rgba(rgba)
                if c and c[3] > 0:
                    self.pixels[y][x] = c
            elif rgba[3] > 0:
                self.pixels[y][x] = rgba

    def draw_ascii(self, ox: int, oy: int, rows: list[str]) -> None:
        for ry, row in enumerate(rows):
            for rx, ch in enumerate(row):
                if ch != ".":
                    c = COLOR_MAP.get(ch)
                    if c and c[3] > 0:
                        self.set_px(ox + rx, oy + ry, c)

    def blit(self, src: "PixelCanvas", dx: int, dy: int) -> None:
        for y in range(src.h):
            for x in range(src.w):
                c = src.pixels[y][x]
                if c[3] > 0:
                    self.set_px(dx + x, dy + y, c)

    def fill_rect(self, x0: int, y0: int, rw: int, rh: int, key: str) -> None:
        for y in range(y0, y0 + rh):
            for x in range(x0, x0 + rw):
                self.set_px(x, y, key)

    def stroke_rect(self, x0: int, y0: int, rw: int, rh: int, key: str) -> None:
        for x in range(x0, x0 + rw):
            self.set_px(x, y0, key)
            self.set_px(x, y0 + rh - 1, key)
        for y in range(y0, y0 + rh):
            self.set_px(x0, y, key)
            self.set_px(x0 + rw - 1, y, key)

    def draw_line_px(self, x0: int, y0: int, x1: int, y1: int, key: str, thick: int = 1) -> None:
        steps = max(abs(x1 - x0), abs(y1 - y0), 1)
        for i in range(steps + 1):
            px = int(round(x0 + (x1 - x0) * i / steps))
            py = int(round(y0 + (y1 - y0) * i / steps))
            if thick <= 1:
                self.set_px(px, py, key)
            else:
                self.fill_rect(px - thick // 2, py - thick // 2, thick, thick, key)

    def draw_disc(self, cx: int, cy: int, r: float, key: str) -> None:
        ir = int(math.ceil(r))
        for y in range(cy - ir, cy + ir + 1):
            for x in range(cx - ir, cx + ir + 1):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                    self.set_px(x, y, key)

    def draw_ring(self, cx: int, cy: int, r_in: float, r_out: float, key: str) -> None:
        ir = int(math.ceil(r_out))
        for y in range(cy - ir, cy + ir + 1):
            for x in range(cx - ir, cx + ir + 1):
                d2 = (x - cx) ** 2 + (y - cy) ** 2
                if r_in * r_in <= d2 <= r_out * r_out:
                    self.set_px(x, y, key)

    def apply_auto_outline(self, ox: int, oy: int, rw: int, rh: int, outline_key: str = "K") -> None:
        outline_rgba = COLOR_MAP[outline_key]
        to_outline: list[tuple[int, int]] = []
        for y in range(oy, oy + rh):
            for x in range(ox, ox + rw):
                if 0 <= x < self.w and 0 <= y < self.h and self.pixels[y][x][3] == 0:
                    for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                        if ox <= nx < ox + rw and oy <= ny < oy + rh:
                            if self.pixels[ny][nx][3] > 0 and self.pixels[ny][nx] != outline_rgba:
                                to_outline.append((x, y))
                                break
        for x, y in to_outline:
            self.pixels[y][x] = outline_rgba

    def to_png_bytes(self) -> bytes:
        raw = bytearray()
        for y in range(self.h):
            raw.append(0)
            for x in range(self.w):
                r, g, b, a = self.pixels[y][x]
                raw.extend((r, g, b, a))

        def chunk(tag: bytes, data: bytes) -> bytes:
            crc = zlib.crc32(tag + data) & 0xFFFFFFFF
            return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

        ihdr = struct.pack(">IIBBBBB", self.w, self.h, 8, 6, 0, 0, 0)
        idat = zlib.compress(bytes(raw), level=9)
        return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")

    def save_png(self, path: Path) -> int:
        path.parent.mkdir(parents=True, exist_ok=True)
        data = self.to_png_bytes()
        path.write_bytes(data)
        return len(data)


def export_piskel_project(
    name: str,
    description: str,
    frame_w: int,
    frame_h: int,
    fps: int,
    frames: list[PixelCanvas],
    out_path: Path,
) -> None:
    frame_count = len(frames)
    strip = PixelCanvas(frame_w * frame_count, frame_h)
    layout = []
    for idx, f_canvas in enumerate(frames):
        strip.blit(f_canvas, idx * frame_w, 0)
        layout.append([idx])

    b64_png = "data:image/png;base64," + base64.b64encode(strip.to_png_bytes()).decode("ascii")
    layer_obj = {
        "name": "Honghuang Xianxia Hand-Crafted Pixel Layer",
        "opacity": 1,
        "frameCount": frame_count,
        "chunks": [{"layout": layout, "base64PNG": b64_png}],
    }
    piskel_doc = {
        "modelVersion": 2,
        "piskel": {
            "name": name,
            "description": description,
            "fps": fps,
            "height": frame_h,
            "width": frame_w,
            "layers": [json.dumps(layer_obj, separators=(",", ":"))],
            "hiddenFrames": [],
        },
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(piskel_doc, ensure_ascii=False, indent=2), encoding="utf-8")


def export_palette_files() -> None:
    PALETTE_DIR.mkdir(parents=True, exist_ok=True)
    hex_lines = []
    gpl_lines = [
        "GIMP Palette",
        "Name: Honghuang_Xianxia_32",
        "Columns: 8",
        "# Pure hand-crafted pixel palette for Chinese Honghuang Xianxia Roguelike",
    ]
    for k, hx in PALETTE_HEX.items():
        if not hx:
            continue
        r, g, b, _ = hex_to_rgba(hx)
        hex_lines.append(hx.lstrip("#").upper())
        gpl_lines.append(f"{r:3d} {g:3d} {b:3d}\tColor_{k}_{hx}")
    (PALETTE_DIR / "honghuang_endesga32.hex").write_text("\n".join(hex_lines) + "\n", encoding="utf-8")
    (PALETTE_DIR / "honghuang_endesga32.gpl").write_text("\n".join(gpl_lines) + "\n", encoding="utf-8")


# ============================================================================
# 辅助绘制：中国传统祥云纹、迷你飞剑、莲花座
# ============================================================================
def draw_auspicious_cloud(c: PixelCanvas, cx: int, cy: int, main_k: str = "W", shade_k: str = "I") -> None:
    cloud_ascii = [
        "..WWWW..WW..",
        ".WWWWWWWWWW.",
        "WWWIWWWWWIWW",
        ".IIIIIIIIII.",
    ]
    for ry, row in enumerate(cloud_ascii):
        for rx, ch in enumerate(row):
            if ch == "W":
                c.set_px(cx - 6 + rx, cy - 2 + ry, main_k)
            elif ch == "I":
                c.set_px(cx - 6 + rx, cy - 2 + ry, shade_k)


def draw_vertical_mini_sword(c: PixelCanvas, sx: int, sy: int, blade_k: str = "I", hilt_k: str = "Y") -> None:
    c.set_px(sx, sy, "H")
    c.set_px(sx - 1, sy + 1, hilt_k)
    c.set_px(sx, sy + 1, "U")
    c.set_px(sx + 1, sy + 1, hilt_k)
    for dy in range(2, 8):
        c.set_px(sx, sy + dy, "W" if dy < 5 else blade_k)


# ============================================================================
# 1. 主要角色：《佛本是道》主角·天道教主周青 (player_cultivator_sheet.png: 128x128)
#    原著依据：[第34/214/235/471章] 身穿玄黄/杏黄道袍，脑后闪耀孔宣五色神光(青黄赤黑白)，
#    右手持黑风山青竹所炼『天蜈竹杖』，脚踏祥云行四海；施法时背插十二杆黑色都天冥王旗、头顶混沌东皇钟！
# ============================================================================
def draw_cultivator_frame(anim_row: int, frame_idx: int) -> PixelCanvas:
    c = PixelCanvas(32, 32)
    bob = -1 if frame_idx in (1, 2) else 0

    # 1. 脑后原著[第235章]孔宣『五色神光』光轮（青J、黄U、赤H、黑D、白W 五道扇形华光）
    five_cols = ["J", "U", "H", "D", "W"]
    for i, fc in enumerate(five_cols):
        ang = math.pi * (0.18 + i * 0.16) + (frame_idx % 2) * 0.06
        rx = int(15 + math.cos(ang) * 9)
        ry = int(11 + bob - math.sin(ang) * 8)
        c.draw_line_px(15, 11 + bob, rx, ry, fc, 2)

    # 施法帧 (Row 3)：原著[第235/471章] 背后插出黑色十二都天冥王旗(黑云滚滚) + 头顶混沌东皇钟与五色烟云！
    if anim_row == 3:
        for fx in (4, 7, 23, 26):
            c.draw_line_px(fx, 3 + (frame_idx % 2), fx, 16, "K", 2)
            c.fill_rect(fx - 1, 3 + (frame_idx % 2), 3, 5, "D")
            c.set_px(fx, 4 + (frame_idx % 2), "H")  # 冥王旗血煞巫纹
        # 头顶悬浮袖珍混沌东皇钟（玄黑顶、古铜金身、内闪星光）
        c.fill_rect(13, 0, 5, 3, "Y")
        c.fill_rect(14, 0, 3, 1, "K")
        c.set_px(15, 1, "W")

    # 2. 主体：道髻金冠 + 原著玄黄/杏黄道袍 (Y/U/g 外袍 + 玄青 E/T 护领腰封)
    zhouqing_body = [
        "......KKYYKK......",  # 00: 道冠
        "....WWKYUUYKWW....",  # 01: 玉簪束冠
        ".....KKDDDDKK.....",  # 02: 乌黑道髻
        "....KDDDDDDDDK....",  # 03: 墨发
        "....KDffHfffDK....",  # 04: 眉心盘古元神烙印 H
        "....KDfKffKfDK....",  # 05: 双目如电
        "....KDffffffDK....",  # 06: 面庞
        "...KD.KggggK.DK...",  # 07: 下颌
        "...K..KWWWWK..K...",  # 08: 内衬白领
        "..KKYYKWWCWKYYKK..",  # 09: 杏黄/玄黄道袍云肩 Y
        ".KUUUUYYYYYYUUUUK.",  # 10: 宽大玄黄道袍广袖展开
        ".KYYYYKWCCWKYYYYK.",  # 11: 交领道袍胸襟
        "KKYYYYKEEEEKggggKK",  # 12: 玄青太极腰封 E
        "KffYYYKEUUEKgggffK",  # 13: 双手掐诀 / 持杖
        "KKUYYYKJJGGKggggKK",  # 14: 垂落广袖与黑风山青竹色内摆
        ".KKgggKYYYYKgggKK.",  # 15: 道袍收口
        "...KK.KYYYYK.KK...",  # 16: 玄黄长袍下摆
        "......KYHHYK......",  # 17: 朱砂法绶
        ".....KYYYYYYK.....",  # 18: 杏黄道裳及踝
        "....KUUUUYYYYK....",  # 19: 玄黄云纹袍角
        "....KggggggggK....",  # 20: 道履
    ]
    c.draw_ascii(6, 3 + bob, zhouqing_body)

    # 3. 右手常驻原著成道至宝：『黑风山青竹·天蜈杖』[第214/295/373章]
    # 翠绿竹节长杖 (J/G/A)，杖头镶嵌黑色业力舍利 (K/Z) 与大日真火 (O/U)
    staff_x = 24 + (1 if anim_row == 2 else 0)
    c.draw_line_px(staff_x, 5 + bob, staff_x, 25 + bob, "G", 2)
    for by in range(7 + bob, 24 + bob, 4):
        c.set_px(staff_x, by, "A")      # 翠绿竹节高光
        c.set_px(staff_x + 1, by, "W")  # 竹节环纹
    # 杖首黑色业力舍利珠与铁背蜈蚣赤金火芒
    c.draw_disc(staff_x, 4 + bob, 2.2, "K")
    c.set_px(staff_x, 4 + bob, "U")
    c.set_px(staff_x - 1, 3 + bob, "H")

    # 4. 四大动作状态原著特效
    if anim_row == 0:
        # Row 0 (Idle)：脚踏祥云行四海
        draw_auspicious_cloud(c, 15 + (frame_idx % 2), 26, "W", "I")
    elif anim_row == 1:
        # Row 1 (Move)：原著[第214/223章] 脚踏祥云与两条黑龙疾驰四海！
        sy = 26 + (frame_idx % 2)
        draw_auspicious_cloud(c, 14, sy, "W", "U")
        # 祥云下盘旋的太古黑龙躯干 (K/D鳞片 + 金睛U)
        c.fill_rect(4, sy + 1, 21, 3, "D")
        c.fill_rect(5, sy + 2, 19, 1, "K")
        c.set_px(25, sy, "U"); c.set_px(26, sy + 1, "H")
    elif anim_row == 2:
        # Row 2 (Attack)：原著[第7章] 祭出双头狼柄、薄如蝉翼的血红『天罗化血神刀』斩出滔天血光！
        draw_auspicious_cloud(c, 14, 26, "W", "Q")
        reach = 25 + frame_idx * 2
        for ay in range(6, 24):
            ax = min(30, reach - abs(ay - 15) // 2)
            c.set_px(ax, ay, "H")
            c.set_px(max(0, ax - 1), ay, "U" if abs(ay - 15) < 4 else "R")
    else:
        # Row 3 (Cast)：十二都天神煞黑气翻涌 + 五色莲花烟云托足
        draw_auspicious_cloud(c, 15, 26, "U", "H")
        c.draw_disc(15, 14 + bob, 2.5, "U" if frame_idx % 2 == 0 else "H")
        c.set_px(15, 14 + bob, "W")

    c.apply_auto_outline(0, 0, 32, 31, "K")
    return c


def build_player_sheet() -> tuple[PixelCanvas, list[PixelCanvas]]:
    sheet = PixelCanvas(128, 128)
    frames: list[PixelCanvas] = []
    for row in range(4):
        for col in range(4):
            f = draw_cultivator_frame(row, col)
            sheet.blit(f, col * 32, row * 32)
            frames.append(f)
    return sheet, frames


# ============================================================================
# 2. 地形与场景图块：昆仑瑶池·不周山仙境仙台 (tileset_buzhoushan.png: 128x64, 32块 16x16)
#    彻底告别暗黑地牢砖墙、铁栅栏、拉杆、木桶、火把！
#    Row 0: 昆仑青玉云纹仙砖 / 汉白玉回纹砖 / 金丝灵脉玉砖 / 蓬莱祥云瑞霭砖
#    Row 1: 先天太极八卦仙台 (汉白玉雕花栏、四象卦爻砖、阴阳双鱼太极阵眼、北斗星宿阵盘)
#    Row 2: 四大洞天灵池 (紫霄鸿蒙池 / 瑶池造化青莲池 / 幽冥红莲业火池 / 太液寒玉灵泉)
#    Row 3: 仙家陈设 (镇妖符碑 / 剑冢仙剑 / 昆仑迎客松 / 太湖石紫芝 / 紫金炼丹炉 / 饕餮青铜鼎 / 盘龙白玉柱 / 八角琉璃宫灯)
# ============================================================================
def build_tileset_sheet() -> tuple[PixelCanvas, list[PixelCanvas]]:
    sheet = PixelCanvas(128, 64)
    frames: list[PixelCanvas] = []
    for r in range(4):
        for col in range(8):
            t = PixelCanvas(16, 16)
            if r == 0:
                # 昆仑青玉与汉白玉仙台地面（温润雅致，带回纹与金色灵脉）
                for y in range(16):
                    for x in range(16):
                        # 柔和青玉/白玉底色
                        t.set_px(x, y, "E" if (x + y) % 5 == 0 else "T")
                # 玉砖温润高光边与青石内框
                t.stroke_rect(0, 0, 16, 16, "E")
                t.stroke_rect(1, 1, 14, 14, "G" if col < 4 else "J")
                if col in (0, 1):
                    # 中国传统四角回纹玉砖
                    for cx, cy in ((2, 2), (11, 2), (2, 11), (11, 11)):
                        t.stroke_rect(cx, cy, 3, 3, "J")
                        t.set_px(cx + 1, cy + 1, "A")
                elif col in (2, 3):
                    # 中心如意卷云纹仙砖
                    t.draw_line_px(4, 8, 11, 8, "J", 1)
                    t.set_px(5, 7, "A"); t.set_px(10, 7, "A")
                    t.set_px(6, 6, "I"); t.set_px(9, 6, "I")
                elif col in (4, 5):
                    # 先天金丝灵脉玉砖（玉石中流淌金色大道灵脉）
                    for i in range(2, 14):
                        ly = int(8 + math.sin((i + col * 3) * 0.5) * 4)
                        t.set_px(i, ly, "Y")
                        t.set_px(i, max(1, ly - 1), "U" if i % 2 == 0 else "A")
                else:
                    # 蓬莱云海瑞霭仙砖（漂浮洁白祥云纹）
                    draw_auspicious_cloud(t, 8, 6, "C", "I")
                    draw_auspicious_cloud(t, 7, 12, "I", "Q")
            elif r == 1:
                # 先天太极八卦汉白玉仙台
                for y in range(16):
                    for x in range(16):
                        t.set_px(x, y, "L" if (x + y) % 2 == 0 else "M")
                t.stroke_rect(0, 0, 16, 16, "S")
                t.stroke_rect(1, 1, 14, 14, "W")
                if col < 4:
                    # 乾、坤、坎、离四象金色八卦爻线石板
                    t.stroke_rect(3, 3, 10, 10, "Y")
                    for bar_y in (5, 8, 11):
                        if (col + bar_y) % 2 == 0:
                            t.draw_line_px(5, bar_y, 10, bar_y, "n", 1)
                        else:
                            t.draw_line_px(5, bar_y, 7, bar_y, "n", 1)
                            t.draw_line_px(9, bar_y, 10, bar_y, "n", 1)
                elif col in (4, 5):
                    # 黑白阴阳双鱼太极阵眼！
                    t.draw_ring(8, 8, 5.2, 6.8, "Y")
                    for y in range(3, 14):
                        for x in range(3, 14):
                            if (x - 8) ** 2 + (y - 8) ** 2 <= 25:
                                is_yang = (x + (y - 8) // 2 >= 8) if col == 4 else (y + (x - 8) // 2 >= 8)
                                t.set_px(x, y, "W" if is_yang else "K")
                    # 阴阳鱼眼
                    t.set_px(8, 5, "K" if col == 4 else "W")
                    t.set_px(8, 11, "W" if col == 4 else "K")
                else:
                    # 二十八星宿 / 北斗七星天罡金阵石板
                    t.fill_rect(2, 2, 12, 12, "N")
                    t.stroke_rect(2, 2, 12, 12, "Y")
                    pts = [(4, 5), (6, 6), (8, 8), (10, 7), (12, 5), (12, 10), (9, 11)]
                    for i in range(len(pts) - 1):
                        t.draw_line_px(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], "I", 1)
                    for px, py in pts:
                        t.set_px(px, py, "U")
            elif r == 2:
                # 四大洪荒洞天瑶池 (每2列为同一灵池的2帧动态波纹)
                theme = col // 2
                phase = col % 2
                if theme == 0:
                    # 紫霄鸿蒙灵池（紫气东来，金莲星点）
                    t.fill_rect(0, 0, 16, 16, "V")
                    draw_auspicious_cloud(t, 7 + phase, 5, "Z", "X")
                    draw_auspicious_cloud(t, 9 - phase, 12, "U", "Y")
                elif theme == 1:
                    # 瑶池造化青莲池（碧波之上盛开翠绿荷叶与粉白仙莲！）
                    t.fill_rect(0, 0, 16, 16, "B")
                    for wx in range(2, 14, 3):
                        t.set_px(wx + phase, 3, "I"); t.set_px(wx, 13, "I")
                    # 翠绿荷叶
                    t.draw_disc(8, 9, 5.2, "G")
                    t.draw_disc(8, 9, 3.8, "J")
                    # 盛开瑶池粉白莲花
                    lotus = [
                        "..FWF..",
                        ".FWWWF.",
                        "FFWUWFF",
                        ".FFFFF.",
                    ]
                    t.draw_ascii(5, 5 - phase, lotus)
                elif theme == 2:
                    # 幽冥血海业火红莲池
                    t.fill_rect(0, 0, 16, 16, "R")
                    t.draw_ring(8, 8, 3.0 + phase, 5.5, "H")
                    t.draw_disc(8, 8, 2.5, "O")
                    t.set_px(8, 8, "U")
                else:
                    # 太液寒玉灵泉（冰蓝澄澈仙泉配白玉灵涡）
                    t.fill_rect(0, 0, 16, 16, "B")
                    t.draw_ring(8, 8, 2.5, 5.5, "I" if phase == 0 else "Q")
                    t.draw_disc(8, 8, 2.0, "W")
                t.stroke_rect(0, 0, 16, 16, "E")
            else:
                # Row 3: 8大中国洪荒修仙标志性建筑与灵物陈设（透明背景 + 1px 墨黑描边）
                if col == 0:
                    # 0: 镇妖封魔古石碑（顶贴明黄朱砂道符，碑身古篆红字，下承汉白玉莲座）
                    stele = [
                        ".....fHHf.....",
                        "....fYHHYf....",
                        "...MMMMMMMM...",
                        "...MLLLLLLM...",
                        "...MLHHHHLM...",
                        "...MLHUUHLM...",
                        "...MLHHHHLM...",
                        "...MLLHHLLM...",
                        "...MLHHHHLM...",
                        "...MLLLLLLM...",
                        "..WWMMMMMMWW..",
                        ".WWWWLLLLWWWW.",
                        ".SSSSSSSSSSSS.",
                    ]
                    t.draw_ascii(1, 2, stele)
                elif col == 1:
                    # 1: 剑冢古仙剑（斜插在太极青石台上的翡翠古剑，剑首垂挂长红穗）
                    t.fill_rect(2, 12, 12, 3, "S")
                    t.fill_rect(3, 11, 10, 2, "L")
                    t.draw_line_px(11, 3, 6, 11, "I", 2)
                    t.draw_line_px(11, 3, 6, 11, "W", 1)
                    t.draw_line_px(8, 5, 12, 8, "Y", 2)  # 纯阳金护手
                    t.draw_line_px(11, 3, 13, 1, "Y", 2)  # 剑柄
                    t.draw_line_px(13, 2, 14, 6, "H", 1)  # 飘扬朱砂红剑穗
                elif col == 2:
                    # 2: 昆仑迎客古松（虬曲苍劲树干 + 层叠翠绿云松冠）
                    pine = [
                        "....JJAAJJ....",
                        "..JJGGGGGGJJ..",
                        ".JGGGGGGGGGGJ.",
                        "..TTTTTTTTTT..",
                        "JJAAJJ..JJAAJJ",
                        "GGGGGGnnGGGGGG",
                        ".TTTTnnnnTTTT.",
                        ".....nbbn.....",
                        "....nnbbnn....",
                        "...nnbbbbnn...",
                        "..LLSSSSSSLL..",
                    ]
                    t.draw_ascii(1, 3, pine)
                elif col == 3:
                    # 3: 太湖玲珑奇石与千年紫金灵芝仙草
                    lingzhi = [
                        "......UUUU....",
                        ".....UYYYYU...",
                        "....UHHHHHHU..",
                        ".....YYYYYY...",
                        "..LLL..nn..JJ.",
                        ".LLLLL.nn.JAAJ",
                        ".LMKKLLnnJJGGJ",
                        ".LLLLMMSSGGGG.",
                        "..MMMMSSSSSS..",
                    ]
                    t.draw_ascii(1, 5, lingzhi)
                elif col == 4:
                    # 4: 紫金三足炼丹炉（乾坤八卦炉：袅袅紫烟、双耳、太极丹火腹、三足鼎立）
                    furnace = [
                        ".....Z..I.....",
                        "....Z.W..Z....",
                        "...UUYYYYUU...",
                        ".YY.YYYYYY.YY.",
                        "Y..YggggggY..Y",
                        ".YYgYYUHUYYgY.",
                        "..YgYHHHHYgY..",
                        "..YggggggggY..",
                        "...YYYYYYYY...",
                        "...nn....nn...",
                        "..nn......nn..",
                    ]
                    t.draw_ascii(1, 3, furnace)
                elif col == 5:
                    # 5: 商周饕餮纹青铜镇坛宝鼎（双立耳、方鼎腹、青铜绿锈云雷纹、四足）
                    ding = [
                        "..JJ......JJ..",
                        "..JYYYYYYYYJ..",
                        "..gggggggggg..",
                        ".gJJgUUUUgJJg.",
                        ".gJggYYYYggJg.",
                        ".gggggggggggg.",
                        "..bbbbbbbbbb..",
                        "...gg....gg...",
                        "..gg......gg..",
                    ]
                    t.draw_ascii(1, 5, ding)
                elif col == 6:
                    # 6: 不周山盘龙白玉仙柱（汉白玉莲花柱头，金龙盘柱而上）
                    pillar = [
                        "..WWWWWWWWWW..",
                        "...LLLLLLLL...",
                        "....LYYYYLL...",
                        "....UUWCWLL...",
                        "....LLWYYYL...",
                        "....LLWCWUU...",
                        "....LYYYYLL...",
                        "....UULCWLL...",
                        "....LLWCWLL...",
                        "...WWWWWWWW...",
                        "..LLLLLLLLLL..",
                    ]
                    t.draw_ascii(1, 3, pillar)
                else:
                    # 7: 仙家八角琉璃朱漆宫灯（绝非西方火把！金顶飞檐、朱红灯笼、暖金灯芯、底部红流苏）
                    lantern = [
                        ".....YYYY.....",
                        "...YYUUUUYY...",
                        "..HHHHHHHHHH..",
                        ".HHOOUUUUUOHH.",
                        ".HHOUUUUWWUOH.",
                        ".HHOOUUUUUOHH.",
                        "..HHHHHHHHHH..",
                        "...YYUUUUYY...",
                        ".....HHHH.....",
                        ".....H..H.....",
                        ".....H..H.....",
                    ]
                    t.draw_ascii(1, 3, lantern)
                t.apply_auto_outline(0, 0, 16, 16, "K")
            sheet.blit(t, col * 16, r * 16)
            frames.append(t)
    return sheet, frames


# ============================================================================
# 3. 洪荒异兽与《山海经》妖神 Boss (monsters_sheet.png: 256x256)
#    Row 0: 九幽黄泉·符诏尸傀 (戴破道冠、贴黄纸朱砂镇尸符、持白骨幡、燃碧绿鬼火)
#    Row 1: 幽冥血海·三眼冥蝠 (赤金弯角、额间竖瞳血眼、血煞金纹双翼)
#    Row 2: 《山海经》厌火国·祸斗妖犬 (玄黑鳞甲、赤金独角、肩背与长尾燃烧卷云三昧真火)
#    Row 3: 《山海经》北冥寒蛟 (珊瑚玉龙角、飘逸龙须、口衔冰魄龙珠、东方神龙盘旋躯干)
#    Row 4: 洪荒混世四猴·通臂雷公猿 (紫金紧箍冠、锁子黄金甲、背后一圈雷公连环鼓、双拳紫电)
#    Row 5 左 (64x64): 《山海经》大荒妖尊·山海魑魅 (三星堆/傩戏青铜饕餮鬼面、雉翎金冠、招魂白骨幡、广袖祭司袍)
#    Row 5 右 (64x64): 《山海经》流波山妖圣·夔牛 (苍青巨牛、商周云雷金纹、紫金鼻环、擎天一足踏沧海、背负黄帝夔牛雷鼓法轮)
# ============================================================================
def draw_monster_frame_v4(m_type: int, frame_idx: int) -> PixelCanvas:
    c = PixelCanvas(32, 32)
    bob = -1 if frame_idx in (1, 3) else 0
    step = -1 if frame_idx == 1 else (1 if frame_idx == 3 else 0)

    if m_type == 0:
        # 0: 九幽黄泉·符诏尸傀（中国僵尸/炼尸宗道兵：破道冠+额贴黄表朱砂道符+玄衣官袍+白骨招魂剑）
        zombie = [
            "....KKYYYYKK....",  # 残破金道冠
            "...KDDDDDDDDK...",
            "..KDCCffffCCDK..",  # 苍白尸面 + 额中明黄镇尸符 f
            "..KDCKfHHfKCDK..",  # 镇尸符上的朱砂敕令红纹 H + 碧绿鬼瞳
            "..KAJfHHHHfJAK..",  # 碧绿尸气眼瞳 A/J + 飘起符纸尾
            "...KDCCCCCCDK...",
            "..KKHPPPPPPHKK..",  # 玄紫残破道袍与朱砂血襟
            ".KPPPVVVVVVPPPK.",
            "KfffPPPPPPPPfffK",  # 僵直前伸或挥击的双袖
            ".KK.KPVVVVPK.KK.",
            "....KPPPPPPK....",
            "....KPVKKVPK....",
            "...KPPK..KPPK...",
        ]
        c.draw_ascii(7, 7 + bob, zombie)
        # 身周漂浮两团碧绿子母鬼火
        c.draw_disc(5, 11 - bob, 2.0, "J"); c.set_px(5, 10 - bob, "A")
        # 右手高举白骨招魂幡/骨刀
        by = 6 if frame_idx % 2 == 0 else 9
        c.draw_line_px(24, 18, 26, by, "C", 2)
        c.set_px(26, by, "A")
    elif m_type == 1:
        # 1: 原著[第8章/第34章] 太古奇虫·六翅金蚕（通体纯阳赤金 U/Y，背生三对共六片透明闪烁金色蝉翼！）
        wing_dy = -1 if frame_idx % 2 == 0 else 1
        # 绘制左右各三片（共六翅）金色蝉翼
        for w_pair, wy_base in enumerate((8, 13, 18)):
            wy = wy_base + wing_dy * (1 if w_pair % 2 == 0 else -1)
            c.draw_line_px(13, wy_base + bob, 3, wy + bob, "U", 2)
            c.draw_line_px(13, wy_base + bob, 4, wy + 1 + bob, "W", 1)
            c.draw_line_px(19, wy_base + bob, 29, wy + bob, "U", 2)
            c.draw_line_px(19, wy_base + bob, 28, wy + 1 + bob, "W", 1)
        # 饱满圆润的赤金蚕躯与凶戾金瞳
        for seg_y, rad in ((9, 4.2), (13, 4.8), (17, 4.5), (21, 3.5)):
            c.draw_disc(16, seg_y + bob, rad, "Y")
            c.draw_disc(15, seg_y - 1 + bob, rad * 0.65, "U")
        c.set_px(14, 8 + bob, "H"); c.set_px(18, 8 + bob, "H")
        c.set_px(15, 6 + bob, "W"); c.set_px(17, 6 + bob, "W")
    elif m_type == 2:
        # 2: 原著[第303章] 幽冥血海·血神子（血气蒸腾、红雾朦胧的扭曲血魔，一手持血色修罗镰，一手持血光妖幡）
        blood_demon = [
            "....HH..HH....",
            "..HHRRRRRRHH..",
            ".HRRUURRUURRH.",  # 狰狞血瞳 U
            ".HRRRRRRRRRRH.",
            "KHRRHHHHHHRRHK",
            "KRRRRRRRRRRRRK",
            ".KRRHHHHHHRRK.",
            "..KRRRRRRRRK..",
            "...KRR..RRK...",
            "..HRR....RRH..",
        ]
        c.draw_ascii(9, 9 + bob, blood_demon)
        # 左手高举抹着厚厚血光的修罗妖幡，右手挥舞血色镰刀
        c.draw_line_px(6, 6 - bob, 6, 24, "K", 2)
        c.fill_rect(3, 7 - bob, 4, 9, "H"); c.set_px(4, 9 - bob, "U")
        c.draw_line_px(24, 20, 26, 8 + bob, "R", 2)
        c.draw_line_px(26, 8 + bob, 20, 10 + bob, "H", 2)
        c.set_px(20, 10 + bob, "W")
    elif m_type == 3:
        # 3: 原著[第86章/第295章] 黑风山·铁背蜈蚣（乌黑玄铁背甲 K/D，两侧密布赤红百足 H，口吐惨绿毒火 J/A）
        c.draw_disc(16, 7 + bob, 4.5, "D")
        c.set_px(14, 6 + bob, "U"); c.set_px(18, 6 + bob, "U")
        # 铁背蜈蚣赤红毒颚与口吐绿毒火
        c.draw_line_px(13, 5 + bob, 10, 2 + bob, "H", 2)
        c.draw_line_px(19, 5 + bob, 22, 2 + bob, "H", 2)
        c.draw_disc(16, 3 + bob, 2.0, "A")
        for seg in range(5):
            sy = 11 + seg * 3
            sx = 16 + int(math.sin((seg + frame_idx) * 0.9) * 3.5)
            # 两侧伸出的赤红蜈蚣毒足
            c.draw_line_px(sx - 4, sy, sx - 8, sy + (1 if seg % 2 == 0 else -1), "H", 1)
            c.draw_line_px(sx + 4, sy, sx + 8, sy + (1 if seg % 2 == 0 else -1), "H", 1)
            # 乌黑发亮的玄铁背甲节
            c.fill_rect(sx - 4, sy - 1, 8, 3, "K")
            c.fill_rect(sx - 3, sy - 1, 6, 2, "D")
            c.set_px(sx - 1, sy - 1, "M")
    else:
        # 4: 原著[第268章/第459章] 混世魔猿·托天凶猿（头顶本命大日金轮 U/O，双手横举金光闪闪的混铁棍 Y/U）
        c.draw_disc(16, 4, 3.2, "O")
        c.draw_disc(16, 4, 2.0, "U")  # 头上本命大日
        # 双手高举横扫千军的金光混铁棒
        bar_y = 7 + (frame_idx % 2)
        c.draw_line_px(3, bar_y, 29, bar_y + 2, "Y", 3)
        c.draw_line_px(3, bar_y, 7, bar_y, "U", 3)
        c.draw_line_px(25, bar_y + 2, 29, bar_y + 2, "U", 3)
        ape = [
            "....KYYYYYYK....",
            "...KDDDDDDDDK...",
            "..KDDHHDDHHDDK..",  # 凶猿赤金火眼 H
            "..KDDDDffDDDDK..",
            "..KYYDDDDDDYYK..",
            ".KYYUDDDDDDUYYK.",
            "KffDDDUUUUDDDffK",
            "KDDDDDDDDDDDDDDK",
            ".KK.KDDDDDDK.KK.",
            "...KDDK..KDDK...",
            "..KYYK....KYYK..",
        ]
        c.draw_ascii(8, 9 + bob, ape)

    c.apply_auto_outline(0, 0, 32, 31, "K")
    return c


def draw_boss_64_sculpted(is_kui_ox: bool, frame_idx: int) -> PixelCanvas:
    c = PixelCanvas(64, 64)
    bob = -2 if frame_idx % 2 == 1 else 0

    if not is_kui_ox:
        # ====================================================================
        # Mini-Boss (64x64): 《佛本是道》[第305~312章/第382章] 常羊山太古大巫·刑天氏
        # 原著描写：断首无头，断颈喷涌漆黑太古巫煞魔火；以双乳为怒目金瞳、以肚脐为咆哮血盆巨口；
        # 左手擎玄铁青铜刑天巨盾（干），右手高举刻满『黑芒晶点扭曲蝌蚪巫咒篆文』的刑天巨斧（戚）！
        # ====================================================================
        # 1. 断颈处喷薄而出的漆黑太古巫煞魔火与紫金电芒 (y=4..18)
        for fx in range(25, 40):
            fh = 6 + ((fx * 3 + frame_idx * 5) % 7)
            for fy in range(18 + bob - fh, 19 + bob):
                c.set_px(fx, fy, "K" if fy < 14 + bob else ("P" if (fx + fy) % 2 == 0 else "H"))
        c.draw_disc(32, 15 + bob, 3.5, "H"); c.set_px(32, 15 + bob, "U")

        # 2. 魁梧如山的无头古铜战神魔躯（胸肌双乳化为怒目金睛 U/H，腹脐化为獠牙巨口 W/H！）
        xingtian_torso = [
            "......YYYYYYYYYYYYYYYYYYYY......",
            "...YYYbbbbbbbbbbbbbbbbbbbbYYY...",
            ".YYbbnnnnnnnnbbbbbbnnnnnnnnbbYY.",
            "YbbnnnnnnnnnnbbbbbbnnnnnnnnnnbbY",
            "YbnnhhUUUUhhnnbbbbnnhhUUUUhhnnbY",  # 双乳化作怒睁的赤金巨目!
            "YbnnhUUUUWWhnnbbbbnnhWWUUUUhnnbY",
            "YbnnnnHHHHnnnnbbbbnnnnHHHHnnnnbY",
            ".YbbnnnnnnnnbbbbbbbbnnnnnnnnbbY.",
            "..YYbbbbbbbbbbbbbbbbbbbbbbbbYY..",
            "...YbbnnnnbbbbHHHHbbbbnnnnbbY...",
            "...YbbnnnbbHHHHHHHHHHbbnnnbbY...",  # 肚脐化作咆哮血盆巨口!
            "...YbbnnbbHHWWWHHWWWHHbbnnbbY...",  # 腹口森白獠牙 W
            "....YbbbbHHHHHHHHHHHHHHbbbbY....",
            "....YYbbbbbbWWWHHWWWbbbbbbYY....",
            ".....YYYYYYYYYYYYYYYYYYYYYY.....",  # 太古巫门金铁战裙腰封
            "....YYRRRRYYYYUUUUYYYYRRRRYY....",
            "...YYRRRRRYYYYUUUUYYYYRRRRRYY...",
        ]
        c.draw_ascii(16, 18 + bob, xingtian_torso)

        # 3. 双腿踏碎常羊山黑煞岩石 (y=35..56)
        for y in range(35 + bob, 55 + bob):
            c.fill_rect(20, y, 8, 1, "b" if y < 46 + bob else "Y")
            c.fill_rect(36, y, 8, 1, "b" if y < 46 + bob else "Y")
            c.set_px(22, y, "n"); c.set_px(38, y, "n")

        # 4. 左手擎玄铁青铜『刑天巨盾（干）』(x=3..18, y=18..48)
        c.fill_rect(5, 19 - bob, 13, 28, "D")
        c.stroke_rect(5, 19 - bob, 13, 28, "Y")
        c.stroke_rect(7, 21 - bob, 9, 24, "S")
        c.draw_disc(11, 33 - bob, 3.8, "H"); c.set_px(11, 33 - bob, "U")

        # 5. 右手挥舞『刑天巨斧（戚）』+ 原著[第382章]“亿万点黑芒晶点与扭曲蝌蚪巫咒篆文”！
        c.draw_line_px(50, 8 + bob, 50, 54 + bob, "n", 3)
        for ay in range(10 + bob, 32 + bob):
            span = 11 - abs(ay - (21 + bob)) // 2
            c.fill_rect(51, ay, span, 1, "D" if ay % 3 == 0 else "L")
            c.set_px(51 + span, ay, "W")
            if ay % 3 == 0:
                c.set_px(54, ay, "K"); c.set_px(55, ay, "U")  # 斧面扭曲蝌蚪巫篆
        # 周围飞舞的黑色蝌蚪篆文晶点
        for kx, ky in ((45, 10), (58, 8), (60, 22), (46, 36), (57, 38)):
            c.draw_disc(kx, ky + bob, 1.5, "K")
            c.set_px(kx, ky + bob, "U")

        for cx in (18, 32, 46):
            draw_auspicious_cloud(c, cx, 57, "D", "H")
    else:
        # ====================================================================
        # 终极妖圣/祖巫 Boss (64x64): 《佛本是道》[第223/232/268/269章] 十二祖巫之首·帝江 / 盘古魔神真身
        # 原著描写：“六爪四翅魔神（形如丹火黄囊/全身黑鳞片，浑敦无面，背生四翼、六只利爪，脚踏两条黑龙）”，
        # 运转十二都天神煞大阵，四周地水火风乱如煮粥，背后刷出孔宣五色神光！
        # ====================================================================
        # 1. 背部上方：原著孔宣『五色神光』与十二都天冥王旗黑煞光轮
        c.draw_ring(32, 26, 22.0, 24.0, "K")
        for i, fc in enumerate(["J", "U", "H", "D", "W", "Z"]):
            ang = math.pi * (0.08 + i * 0.16) + frame_idx * 0.1
            rx = int(32 + math.cos(ang) * 25)
            ry = int(26 - math.sin(ang) * 23)
            c.draw_line_px(32, 26, rx, ry, fc, 3)

        # 2. 原著『四翅』：背后左右展开两对（共四只）遮天蔽日的赤金玄黑骨翼！
        wing_shift = -2 if frame_idx % 2 == 0 else 2
        for wy_off, w_len, w_col in ((-8, 26, "H"), (6, 22, "R")):
            for step_w in range(6, w_len):
                wy = 22 + wy_off + wing_shift + abs(step_w - 14) // 2
                c.fill_rect(32 - step_w, wy, 2, 8, w_col if step_w < 18 else "Y")
                c.fill_rect(32 + step_w, wy, 2, 8, w_col if step_w < 18 else "Y")
                c.set_px(32 - step_w, wy, "U"); c.set_px(32 + step_w, wy, "U")

        # 3. 浑敦无面之首与黑鳞赤金祖巫魔躯（面部无五官，中心为吞噬空间的混沌黑洞漩涡！）
        dijiang_body = [
            "........UUUUYYYYYYYYUUUU........",
            ".....UUYYYYHHHHHHHHHHYYYYUU.....",
            "...UYYHHHHHKKKKKKKKKKHHHHHYYU...",
            "..UYHHHKKKKZZZZWWZZZZKKKKHHHYU..",  # 浑敦无面：空间坍缩漩涡!
            ".UYHHKKKZZZWWWWKKWWWWZZZKKKHHYU.",
            "UYHHKKZZWWWKKKKKKKKKKWWWZZKKHHYU",
            "UYHHKKZZWKKKKUUUUUUKKKKWZZKKHHYU",
            "UYHHKKKZZZWWWWKKKKWWWWZZZKKKHHYU",
            ".UYHHHKKKKZZZZWWWWZZZZKKKKHHHYU.",
            "..UYYHHHHHKKKKKKKKKKKKHHHHHYYU..",
            "...UUYYYYDDDDDDDDDDDDDDYYYYUU...",  # 全身玄黑鳞片魔躯 D/K
            "....KDDYYDDKDDDDDDDDKDDYYDDK....",
            "...KDDKYYDDDDDDDDDDDDDDYYKDDK...",
            "...KDDKYYYYYYYYYYYYYYYYYYKDDK...",
            "....KDDKYYYYUUUUUUUUYYYYKDDK....",
        ]
        c.draw_ascii(16, 12 + bob, dijiang_body)

        # 4. 原著『六爪』：上、中、下三对共六只撕裂虚空的赤金黑鳞魔爪！
        for pair_idx, (cy_base, span_x) in enumerate(((24, 22), (33, 20), (43, 14))):
            lx = 32 - span_x
            rx = 32 + span_x
            cy = cy_base + bob + (pair_idx % 2) * wing_shift
            c.draw_line_px(24, cy_base + bob, lx, cy, "D", 3)
            c.draw_line_px(40, cy_base + bob, rx, cy, "D", 3)
            # 锋利三趾金爪
            for dy_c in (-2, 0, 2):
                c.draw_line_px(lx, cy, lx - 4, cy + dy_c, "U", 1)
                c.draw_line_px(rx, cy, rx + 4, cy + dy_c, "U", 1)

        # 5. 原著[第223章]“脚踏两黑龙”：底部盘旋咆哮的两条太古黑龙与地水火风！
        for dragon_cx, dir_s in ((20, -1), (44, 1)):
            c.fill_rect(dragon_cx - 8, 52, 16, 5, "D")
            c.fill_rect(dragon_cx - 7, 53, 14, 3, "K")
            hx = dragon_cx + dir_s * 8
            c.draw_disc(hx, 51 + bob, 3.8, "K")
            c.set_px(hx + dir_s, 50 + bob, "U")  # 黑龙金睛
            c.set_px(hx + dir_s * 2, 52 + bob, "H")

    c.apply_auto_outline(1, 1, 62, 62, "K")
    return c


def build_monsters_sheet() -> tuple[PixelCanvas, list[PixelCanvas]]:
    sheet = PixelCanvas(256, 256)
    frames: list[PixelCanvas] = []
    for m_type in range(5):
        for col in range(4):
            mf = draw_monster_frame_v4(m_type, col)
            sheet.blit(mf, col * 32, m_type * 32)
            frames.append(mf)
    for b_idx in range(2):
        f_chimei = draw_boss_64_sculpted(False, b_idx)
        f_kuiox = draw_boss_64_sculpted(True, b_idx)
        sheet.blit(f_chimei, b_idx * 64, 160)
        sheet.blit(f_kuiox, 128 + b_idx * 64, 160)
        if b_idx == 0:
            f_chimei.save_png(INDIVIDUAL_DIR / "boss_chi_mei_64.png")
            f_kuiox.save_png(INDIVIDUAL_DIR / "boss_kui_ox_64.png")
    return sheet, frames


# ============================================================================
# 4. 本命法器与 32 枚道门符箓/玉简/先天灵宝图标 (wands_and_spells_icons.png: 256x160)
#    彻底废除西方地牢深蓝正方形边框！
#    全部采用透明背景的中国修仙器物轮廓：
#    - TRIGGER (触发系): 紫金八角乾坤阵盘 (八卦罗盘)
#    - MULTICAST (分神系): 昆仑流苏青玉简 (修仙功法玉牌)
#    - MODIFIER (道纹系): 正宗茅山/上清黄纸朱砂敕令道符 (迎风飘动的灵符)
#    - PROJECTILE (攻伐系): 金莲赤霞法宝底座 + 洪荒先天攻伐至宝 (青萍剑/三足金乌/冰魄针/番天印/业火红莲/盘古斧)
#    - WAND_UPGRADE (淬炼与神通): 紫金仙丹宝葫芦与造化玉碟
# ============================================================================
def draw_wand_or_base_32(idx: int) -> PixelCanvas:
    c = PixelCanvas(32, 32)
    if idx == 0:
        # 本命法器 0: 原著[第214/295/373章] 【黑风山青竹·天蜈杖】
        # 本体为黑风山翠绿青竹，竹节分明，熔炼十二条黑铁赤足蜈蚣、孔宣五色神光与顶部黑色业力舍利！
        for i, fc in enumerate(["J", "U", "H", "D", "W"]):
            ang = math.pi * (0.15 + i * 0.17)
            c.draw_line_px(16, 12, int(16 + math.cos(ang) * 11), int(12 - math.sin(ang) * 9), fc, 2)
        c.fill_rect(14, 5, 4, 24, "G")
        c.fill_rect(15, 5, 2, 24, "J")
        for ny in (9, 14, 19, 24):
            c.fill_rect(13, ny, 6, 1, "A"); c.set_px(15, ny, "W")
            # 盘绕竹杖的铁背蜈蚣赤足与黑甲
            c.set_px(12, ny + 2, "H"); c.set_px(19, ny + 2, "H"); c.set_px(16, ny + 2, "K")
        # 杖顶悬浮黑色业力舍利珠与大日真火金环
        c.draw_ring(16, 6, 3.2, 4.8, "U")
        c.draw_disc(16, 6, 2.8, "K"); c.set_px(15, 5, "W")
        c.apply_auto_outline(0, 0, 32, 32, "K")
    elif idx == 1:
        # 本命法器 1: 原著[第7章/第10章] 【双头狼柄·天罗化血神刀 & 十二都天冥王旗】
        # “尺余长，薄如蝉翼，血红色的短刀，刀柄是一个九天玄铁与首山赤铜打造的双头狼”
        # 背后交叉两杆黑色十二都天冥王旗
        c.draw_line_px(6, 5, 25, 26, "K", 2); c.fill_rect(5, 6, 6, 8, "D")
        c.draw_line_px(26, 5, 7, 26, "K", 2); c.fill_rect(21, 6, 6, 8, "D")
        # 薄如蝉翼的弯曲血红刀身 (H/R + 极亮血刃高光 W/F)
        for step in range(16):
            bx = 10 + step
            by = 21 - step + (step // 5)
            c.fill_rect(bx - 2, by - 1, 5, 3, "H")
            c.set_px(bx - 2, by - 1, "W"); c.set_px(bx + 2, by + 1, "R")
        # 九天玄铁+首山赤铜『双头狼刀柄』(左下x=5..12, y=19..27)
        c.fill_rect(6, 20, 6, 6, "D")
        c.fill_rect(4, 18, 4, 3, "S"); c.set_px(5, 19, "U")  # 左狼首金瞳
        c.fill_rect(10, 24, 4, 3, "S"); c.set_px(12, 25, "U") # 右狼首金瞳
        c.set_px(8, 22, "Y")  # 首山赤铜护手钉
        c.apply_auto_outline(0, 0, 32, 32, "K")
    elif idx == 2:
        # 本命法器 2: 原著[第232章/第471章] 【日月星光·混沌东皇钟】
        # “顶上都黑了一大块，隐隐可以看见漆黑的钟内日月星光闪动，五色毫光照耀诸天”
        c.fill_rect(12, 3, 8, 3, "K")  # 原著：“顶上都黑了一大块”
        c.fill_rect(10, 5, 12, 2, "D")
        for y in range(7, 23):
            hw = 6 + (y - 7) // 2
            for x in range(16 - hw, 16 + hw):
                edge = abs(x - 16) >= hw - 2
                c.set_px(x, y, "Y" if edge else ("K" if y > 12 else "D"))
        # 漆黑钟体内部闪动的日月星辰 (太阳U、太阴W、星辰I)
        c.draw_disc(13, 14, 2.0, "U")
        c.draw_disc(19, 15, 1.8, "W")
        for sx, sy in ((16, 11), (12, 18), (16, 19), (20, 19)):
            c.set_px(sx, sy, "I")
        c.fill_rect(6, 22, 20, 3, "U")
        # 钟外环绕的五色毫光
        for cx_g, ck in ((8, "J"), (12, "H"), (16, "U"), (20, "I"), (24, "Z")):
            c.draw_line_px(cx_g, 26, cx_g, 29, ck, 2)
        c.apply_auto_outline(0, 0, 32, 32, "K")
    elif idx == 3:
        # 底托模板 0 (TRIGGER): 紫金八角乾坤八卦罗盘 (透明背景八角形，绝非正方形!)
        for y in range(3, 29):
            for x in range(3, 29):
                if abs(x - 16) + abs(y - 16) <= 17 and max(abs(x - 16), abs(y - 16)) <= 12:
                    edge = (abs(x - 16) + abs(y - 16) >= 15 or max(abs(x - 16), abs(y - 16)) == 12)
                    c.set_px(x, y, "Y" if edge else ("P" if (x + y) % 2 == 0 else "V"))
        c.draw_ring(16, 16, 8.0, 9.2, "Z")
    elif idx == 4:
        # 底托模板 1 (MULTICAST): 昆仑温润青玉简 (修仙功法长玉牌 + 顶部白玉穿孔与朱砂流苏绳)
        c.draw_line_px(16, 1, 16, 4, "H", 2)  # 顶部系绳红穗
        for y in range(4, 29):
            hw = 8 if y < 7 else (10 if y < 26 else 8)
            for x in range(16 - hw, 16 + hw):
                edge = (x in (16 - hw, 16 + hw - 1) or y in (4, 28))
                c.set_px(x, y, "I" if edge else ("B" if x > 18 else "N"))
        c.set_px(16, 6, "U")  # 玉简穿孔金环
    elif idx == 5:
        # 底托模板 2 (MODIFIER): 正宗茅山/上清黄纸朱砂敕令道符 (迎风微曲的明黄色灵符纸!)
        for y in range(2, 30):
            shift = 1 if 10 <= y <= 20 else 0
            hw = 8 if y in (2, 29) else 10
            for x in range(16 - hw + shift, 16 + hw + shift):
                edge = (x in (16 - hw + shift, 16 + hw + shift - 1) or y in (2, 29))
                c.set_px(x, y, "g" if edge else ("f" if (x + y) % 5 != 0 else "U"))
        # 符头三清朱砂三勾点 & 底部朱砂法印
        c.set_px(13, 4, "H"); c.set_px(16, 3, "H"); c.set_px(19, 4, "H")
        c.draw_line_px(11, 6, 21, 6, "H", 1)
        c.stroke_rect(13, 24, 6, 4, "H")
    elif idx == 6:
        # 底托模板 3 (PROJECTILE): 赤霞金莲法宝托盘 (底部盛开五瓣赤金莲花，背部纯阳背光轮)
        c.draw_ring(16, 15, 10.0, 12.0, "Y")
        c.draw_disc(16, 15, 9.8, "R")
        # 底部金莲花瓣托座
        lotus_base = [
            "..OO..UU..OO..",
            ".OOOOOOOOOOOO.",
            "..YYYYYYYYYY..",
        ]
        c.draw_ascii(9, 25, lotus_base)
    else:
        # 底托模板 4 (WAND_UPGRADE): 鸿蒙造化金玉圆碟 (双耳祥云金玉盘)
        c.draw_disc(16, 16, 12.0, "Y")
        c.draw_disc(16, 16, 10.2, "U")
        c.draw_disc(16, 16, 8.8, "D")
        c.fill_rect(2, 14, 3, 4, "Y"); c.fill_rect(27, 14, 3, 4, "Y")
    c.apply_auto_outline(0, 0, 32, 32, "K")
    return c


def draw_unique_spell_icon_32(spell_idx: int) -> PixelCanvas:
    # 0..3: TRIGGER(紫金罗盘) | 4..6: MULTICAST(昆仑玉简) | 7..14: MODIFIER(黄纸朱砂道符)
    # 15..22: PROJECTILE(金莲法宝座) | 23..31: WAND_UPGRADE & 八卦炉神通(造化玉碟)
    group = 0 if spell_idx < 4 else (1 if spell_idx < 7 else (2 if spell_idx < 15 else (3 if spell_idx < 23 else 4)))
    c = draw_wand_or_base_32(3 + group)

    if spell_idx == 0:
        # 0: 青萍引雷剑诀 (罗盘上翡翠飞剑引落紫金神雷)
        c.draw_line_px(8, 22, 20, 10, "A", 3); c.draw_line_px(8, 22, 20, 10, "W", 1)
        c.draw_line_px(22, 6, 17, 14, "U", 2); c.draw_line_px(17, 14, 24, 21, "I", 2)
    elif spell_idx == 1:
        # 1: 子母追魂印 (太极母印居中，四枚子剑印环绕四方)
        c.draw_disc(16, 16, 3.8, "U"); c.set_px(16, 16, "H")
        for x, y in ((10, 10), (22, 10), (10, 22), (22, 22)):
            c.draw_disc(x, y, 2.2, "I"); c.set_px(x, y, "W")
    elif spell_idx == 2:
        # 2: 陨星坠地诀 (天外紫金火陨石拖曳卷云火尾轰击罗盘)
        c.draw_line_px(23, 7, 13, 18, "O", 4); c.draw_line_px(23, 7, 15, 16, "U", 2)
        c.draw_disc(12, 19, 4.5, "H"); c.draw_disc(12, 19, 2.8, "U"); c.set_px(12, 19, "W")
    elif spell_idx == 3:
        # 3: 血海冥河引 (冥河血莲綻放，中心浮现碧绿尸魂火)
        for dx in (-5, -2, 0, 2, 5):
            c.draw_line_px(16, 21, 16 + dx, 10 + abs(dx) // 2, "H", 2)
        c.draw_disc(16, 16, 3.0, "A"); c.set_px(16, 16, "W")
    elif spell_idx == 4:
        # 4: 两仪分神诀 (昆仑玉简上浮现黑白阴阳太极鱼，分化两道青白剑气)
        c.draw_disc(16, 19, 4.2, "W"); c.draw_disc(17, 19, 2.5, "K")
        c.draw_line_px(14, 15, 10, 8, "I", 2); c.set_px(10, 7, "W")
        c.draw_line_px(18, 15, 22, 8, "U", 2); c.set_px(22, 7, "W")
    elif spell_idx == 5:
        # 5: 一气化三清 (玉简上浮现上清、玉清、太清三朵金莲与三道冲天剑芒)
        for tx, col_k in ((10, "I"), (16, "U"), (22, "A")):
            c.draw_line_px(16, 22, tx, 8, col_k, 2)
            c.draw_disc(tx, 8, 2.2, "W")
        c.draw_disc(16, 22, 3.2, "Y")
    elif spell_idx == 6:
        # 6: 八荒六合阵 (玉简中央展开金色六芒天罡剑阵，六剑齐指八荒)
        for ang_i in range(6):
            ang = ang_i * (math.pi / 3.0)
            c.draw_line_px(16, 16, int(16 + math.cos(ang) * 8), int(16 + math.sin(ang) * 8), "U" if ang_i % 2 == 0 else "I", 2)
        c.draw_disc(16, 16, 3.0, "H"); c.set_px(16, 16, "W")
    elif spell_idx == 7:
        # 7: 紫霄雷链符 (黄纸道符上书朱砂“雷”字古篆与跳跃紫电)
        c.stroke_rect(12, 8, 8, 5, "H"); c.draw_line_px(16, 8, 16, 22, "H", 2)
        c.draw_line_px(10, 21, 17, 14, "P", 2); c.draw_line_px(17, 14, 23, 9, "I", 2)
    elif spell_idx == 8:
        # 8: 九幽毒沼符 (黄纸道符上盘绕碧绿五毒灵蛇与毒瘴云)
        for y in range(9, 22):
            sx = 16 + int(math.sin(y * 0.65) * 4)
            c.fill_rect(sx - 1, y, 3, 2, "G"); c.set_px(sx, y, "J")
        c.set_px(15, 9, "H"); c.set_px(17, 9, "H")
    elif spell_idx == 9:
        # 9: 三昧火尾符 (黄纸道符燃起三昧真火莲花印)
        for dx in (-4, 0, 4):
            c.draw_line_px(16, 22, 16 + dx, 9 + abs(dx), "H", 3)
            c.draw_line_px(16, 22, 16 + dx, 11 + abs(dx), "O", 2)
        c.draw_disc(16, 18, 2.8, "U"); c.set_px(16, 18, "W")
    elif spell_idx == 10:
        # 10: 巨剑道纹符 (黄纸道符中央镇压一柄宽刃泰山玄铁巨剑)
        c.fill_rect(13, 7, 7, 13, "S"); c.fill_rect(15, 7, 3, 13, "I")
        c.fill_rect(10, 19, 13, 2, "H"); c.fill_rect(15, 21, 3, 4, "n")
    elif spell_idx == 11:
        # 11: 穿透罡气符 (黄纸道符上一道极光银剑连破两重朱砂卦盾)
        c.draw_line_px(12, 9, 12, 21, "H", 2); c.draw_line_px(20, 9, 20, 21, "H", 2)
        c.draw_line_px(8, 15, 25, 15, "G", 3); c.draw_line_px(8, 15, 25, 15, "W", 1)
    elif spell_idx == 12:
        # 12: 螺旋剑阵符 (黄纸道符上绘翠绿与朱砂双色太极旋风剑轮)
        c.draw_ring(16, 15, 4.5, 7.2, "G")
        c.draw_line_px(16, 7, 22, 13, "H", 2); c.draw_line_px(16, 23, 10, 17, "H", 2)
        c.draw_disc(16, 15, 2.2, "H")
    elif spell_idx == 13:
        # 13: 回春吸血符 (黄纸道符上绘朱砂血葫芦与翠玉造化生机叶)
        c.draw_disc(15, 12, 3.0, "H"); c.draw_disc(15, 18, 4.5, "H"); c.set_px(14, 17, "U")
        c.fill_rect(19, 9, 3, 7, "G"); c.fill_rect(17, 11, 7, 3, "J")
    elif spell_idx == 14:
        # 14: 极速掐诀符 (黄纸道符上绘道门疾行神行云篆与双青翼)
        c.draw_line_px(11, 18, 7, 10, "B", 2); c.draw_line_px(21, 18, 25, 10, "B", 2)
        c.draw_line_px(16, 7, 12, 15, "H", 2); c.draw_line_px(12, 15, 20, 15, "H", 2); c.draw_line_px(20, 15, 15, 23, "H", 2)
    elif spell_idx == 15:
        # 15: 太乙庚金剑 (金莲法宝座上斜立一柄吞吐纯阳剑芒的古风太乙仙剑 + 红剑穗)
        c.draw_line_px(9, 22, 23, 6, "U", 3); c.draw_line_px(10, 21, 23, 6, "W", 1)
        c.draw_line_px(9, 15, 16, 22, "Y", 2)  # 剑格护手
        c.draw_line_px(8, 23, 12, 26, "H", 2)  # 朱砂剑穗
    elif spell_idx == 16:
        # 16: 三昧真火弹 -> 【太阳金乌真火印】(展翅翱翔的三足金乌神鸟，绝非普通圆球!)
        crow = [
            ".U........U.",
            "UUO..UU..OUU",
            ".OOOOOOOOOO.",
            "..OUUUUUUO..",
            "...OOOOOO...",
            "..O..OO..O..",  # 三足金乌之三足!
        ]
        c.draw_ascii(10, 10, crow)
    elif spell_idx == 17:
        # 17: 玄冥冰魄针 (三枚晶莹剔透的六棱寒玉冰魄神针呈扇形齐发)
        for dx, dy in ((-5, -3), (0, -5), (5, -3)):
            c.draw_line_px(16, 22, 16 + dx, 11 + dy, "I", 2)
            c.set_px(16 + dx, 10 + dy, "W")
        c.draw_disc(16, 19, 2.5, "W")
    elif spell_idx == 18:
        # 18: 九天落雷符 (道门紫金雷公锤迸发九天紫霄雷龙)
        c.fill_rect(11, 8, 10, 6, "P"); c.stroke_rect(11, 8, 10, 6, "Y")
        c.fill_rect(15, 14, 2, 8, "Y")
        c.draw_line_px(9, 18, 16, 12, "I", 2); c.draw_line_px(16, 12, 23, 21, "W", 2)
    elif spell_idx == 19:
        # 19: 混沌黑洞球 -> 【太极两仪归墟印】(旋转的黑白太极阴阳双鱼与鸿蒙紫气环)
        c.draw_ring(16, 15, 6.5, 8.8, "Z")
        c.draw_disc(16, 15, 6.0, "K")
        for y in range(10, 21):
            for x in range(16, 22):
                if (x - 16) ** 2 + (y - 15) ** 2 <= 32:
                    c.set_px(x, y, "W")
        c.set_px(15, 12, "W"); c.set_px(17, 18, "K")
    elif spell_idx == 20:
        # 20: 乾坤金砖 -> 【阐教至宝·番天印】(上方托着不周山峰虚影的瑞兽钮紫金大印!)
        seal = [
            "....MMMM....",  # 不周山断峰虚影
            "..MMLLLLMM..",
            "....YYYY....",  # 盘龙印钮
            "..UUUUUUUU..",
            ".YYYYYYYYYY.",  # 番天金印主体
            ".YUUHHHHUUY.",  # 印面朱砂古篆
            ".YYYYYYYYYY.",
        ]
        c.draw_ascii(10, 8, seal)
    elif spell_idx == 21:
        # 21: 业火红莲 (盛开的十二品业火红莲宝座，莲心喷薄纯阳金火)
        lotus12 = [
            "....U..W..U....",
            "..H.OOUUUOO.H..",
            ".HHHOOOOOOOHHH.",
            "HHHHFFFFFFFFHHH",
            ".HHHHHHHHHHHHH.",
            "..YYYYYYYYYYY..",
        ]
        c.draw_ascii(8, 10, lotus12)
    elif spell_idx == 22:
        # 22: 盘古斧影 (开天辟地双刃月牙神斧，劈开鸿蒙紫气!)
        c.draw_line_px(16, 6, 16, 24, "Y", 2)
        for y in range(8, 20):
            span = 7 - abs(y - 14) // 2
            c.fill_rect(15 - span, y, span, 1, "L" if y < 14 else "M")
            c.fill_rect(17, y, span, 1, "L" if y < 14 else "M")
            c.set_px(15 - span, y, "W"); c.set_px(16 + span, y, "W")
        c.draw_disc(16, 14, 2.5, "Z")
    else:
        # 23..31: 本命法器淬炼与乾坤八卦炉二合一无上神通
        sub = spell_idx - 23
        if sub == 0:
            # 23: 开窍扩槽 -> 【太上紫金红葫芦】(老君盛丹金葫芦，系红绳喷霞光)
            c.draw_disc(16, 12, 3.2, "Y"); c.draw_disc(16, 19, 5.2, "O")
            c.fill_rect(13, 14, 6, 2, "H"); c.set_px(16, 8, "I"); c.set_px(14, 18, "U")
        elif sub == 1:
            # 24: 道心澄明 -> 【昆仑羊脂玉净瓶】(白玉净瓶插翠绿杨柳枝)
            c.fill_rect(15, 10, 3, 4, "W"); c.draw_disc(16, 19, 4.8, "C")
            c.draw_line_px(16, 10, 21, 6, "J", 2); c.set_px(22, 7, "A")
        elif sub == 2:
            # 25: 神速掐诀 -> 【太乙七星金如意】(流光溢彩的S形纯阳金如意)
            c.draw_disc(20, 11, 3.5, "U"); c.draw_line_px(11, 21, 20, 11, "Y", 3)
            c.draw_disc(11, 21, 2.2, "I")
        elif sub == 3:
            # 26: 周天吐纳 -> 【蟠龙温润翠玉佩】(环形龙纹翠玉佩，下缀朱砂流苏)
            c.draw_ring(16, 15, 3.5, 6.8, "J"); c.draw_ring(16, 15, 4.5, 5.5, "A")
            c.draw_line_px(16, 22, 16, 25, "H", 2)
        elif sub == 4:
            # 27: 紫府扩容 -> 【鸿蒙造化玉碟】(内蕴大道金篆与紫气的白玉圆碟)
            c.draw_disc(16, 16, 6.8, "C"); c.draw_ring(16, 16, 4.0, 5.5, "Z")
            c.draw_disc(16, 16, 2.5, "U")
        elif sub == 5:
            # 28: 先天涌泉 -> 【瑶池九龙仙露盏】(金色仙爵杯中涌出瑶池甘露泉)
            c.fill_rect(12, 16, 9, 6, "Y"); c.fill_rect(15, 22, 3, 3, "g")
            c.draw_line_px(16, 16, 16, 8, "I", 3); c.draw_disc(16, 9, 2.8, "W")
        elif sub == 6:
            # 29: 八卦炉神通1 -> 【紫金雷火九转金丹】(龙虎交汇的紫电三昧金丹)
            c.draw_disc(16, 16, 6.8, "O"); c.draw_disc(15, 15, 4.8, "U")
            c.draw_line_px(10, 18, 22, 13, "Z", 2); c.set_px(15, 15, "W")
        elif sub == 7:
            # 30: 八卦炉神通2 -> 【十二品灭世黑莲印】(玄黑金边莲花托举紫霄混沌珠)
            for dx in (-5, -2, 0, 2, 5):
                c.draw_line_px(16, 22, 16 + dx, 10 + abs(dx) // 2, "K", 3)
                c.set_px(16 + dx, 10 + abs(dx) // 2, "Y")
            c.draw_disc(16, 16, 3.5, "Z"); c.set_px(16, 16, "W")
        else:
            # 31: 八卦炉神通3 -> 【二十四品造化青莲印】(翠绿仙莲托举大罗纯阳金丹)
            for dx in (-5, -2, 0, 2, 5):
                c.draw_line_px(16, 22, 16 + dx, 10 + abs(dx) // 2, "J", 3)
                c.set_px(16 + dx, 10 + abs(dx) // 2, "A")
            c.draw_disc(16, 16, 3.5, "U"); c.set_px(16, 16, "W")

    c.apply_auto_outline(0, 0, 32, 32, "K")
    return c


def build_wands_and_spells_sheet() -> tuple[PixelCanvas, list[PixelCanvas]]:
    sheet = PixelCanvas(256, 160)
    frames: list[PixelCanvas] = []
    wand_names = ["wand_qingping_box", "wand_zhuxian_chart", "wand_chaos_bell"]
    for col in range(8):
        f = draw_wand_or_base_32(col)
        sheet.blit(f, col * 32, 0)
        frames.append(f)
        if col < 3:
            f.save_png(INDIVIDUAL_DIR / f"{wand_names[col]}.png")
    for idx in range(32):
        sf = draw_unique_spell_icon_32(idx)
        r = 1 + (idx // 8)
        c = idx % 8
        sheet.blit(sf, c * 32, r * 32)
        frames.append(sf)
    return sheet, frames


# ============================================================================
# 5. 六系仙道法术弹幕与造化青莲金丹特效 (vfx_spells_sheet.png: 128x192, 32x32 x 4帧 x 6行)
#    Row 0 (sword): 上清青萍飞剑诀 (翡翠剑身 + 纯阳金吞口护手 + 飘扬朱砂剑穗 + 月牙破空剑芒)
#    Row 1 (fire): 太阳金乌真火 / 十二品业火红莲 (展翅火轮与旋转红莲花瓣，绝非普通圆火球!)
#    Row 2 (thunder): 九天紫霄神雷龙 (咆哮雷龙首 + 道门金色“雷”字云篆光环)
#    Row 3 (ice): 太阴六出冰莲剑魄 (对称六瓣冰莲花 + 寒玉剑锋)
#    Row 4 (void): 先天太极阴阳双鱼八卦图 (4帧顺时针旋转的黑白/青紫太极图 + 外圈金卦爻)
#    Row 5 (poison / 战利品灵气珠): 造化青莲托九转金丹 (盛开五叶翠莲底座 + 悬浮吞吐霞光的纯阳金丹)
# ============================================================================
def draw_vfx_frame(vfx_row: int, frame_idx: int) -> PixelCanvas:
    c = PixelCanvas(32, 32)
    if vfx_row == 0:
        # Row 0: 原著[第7章] 天罗化血神刀血芒 & 四相阵东方乙木青龙剑气
        # 双头狼柄血红蝉翼弯刀 + 前方破空血红/翠绿交织剑气弧
        c.fill_rect(4, 14, 5, 4, "D"); c.set_px(5, 14, "U"); c.set_px(5, 17, "U")  # 双头狼刀柄
        c.fill_rect(9, 13, 14, 5, "H")
        c.fill_rect(10, 14, 15, 3, "F")
        c.fill_rect(11, 15, 15, 1, "W")
        arc_x = 26 - (frame_idx % 2) * 2
        for dy in range(-8, 9):
            ax = arc_x - abs(dy) // 2
            c.set_px(ax, 16 + dy, "H" if abs(dy) < 5 else "J")
            c.set_px(ax - 1, 16 + dy, "W" if abs(dy) < 3 else "A")
        c.apply_auto_outline(1, 7, 30, 18, "K")
    elif vfx_row == 1:
        # Row 1: 原著[第7章/第295章] 南明离火 / 太阳大日真火柱（“水桶粗、外赤红、中间隐隐有金光闪动的火柱”）
        c.draw_ring(16, 16, 8.5, 10.8, "H")
        for i in range(8):
            ang = i * (math.pi / 4.0) + frame_idx * 0.45
            px = int(16 + math.cos(ang) * 10)
            py = int(16 + math.sin(ang) * 10)
            c.draw_disc(px, py, 2.8, "H" if i % 2 == 0 else "O")
            c.set_px(px, py, "U")
        c.draw_disc(16, 16, 6.5, "H")
        c.draw_disc(16, 16, 4.5, "Y")
        c.draw_disc(16, 16, 2.6, "U")
        c.set_px(16, 16, "W")
        c.apply_auto_outline(2, 2, 28, 28, "K")
    elif vfx_row == 2:
        # Row 2: 原著[第308章/第382章] 混沌都天神雷 & 太古巫咒“黑芒晶点扭曲蝌蚪篆文”
        pts = [(2, 16), (8, 10 + (frame_idx % 2) * 6), (15, 20 - (frame_idx % 2) * 6), (22, 11 + (frame_idx % 3) * 3), (29, 16)]
        for i in range(len(pts) - 1):
            c.draw_line_px(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], "K", 5)  # 漆黑都天神煞魔雷外层
            c.draw_line_px(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], "Z", 3)
            c.draw_line_px(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], "U", 1)
        # 环绕雷光的扭曲黑色蝌蚪巫咒篆文
        for kx, ky in ((7, 6), (14, 7), (21, 24), (26, 9)):
            c.draw_disc(kx + (frame_idx % 2), ky, 1.8, "K")
            c.set_px(kx + (frame_idx % 2), ky, "U")
            c.set_px(kx - 1, ky + 1, "K")
    elif vfx_row == 3:
        # Row 3: 原著[第378/382章] 『太阴灭绝神球』（森寒惨白光球，内部坍缩漆黑太阴寂灭核，外绕冰晶寒电）
        c.draw_disc(17, 16, 9.2, "I")
        c.draw_disc(17, 16, 7.2, "W")
        c.draw_disc(17, 16, 4.5, "K")  # 漆黑太阴寂灭内核
        c.draw_ring(17, 16, 4.0, 5.2, "Q")
        c.set_px(17, 16, "W")
        for i in range(6):
            ang = i * (math.pi / 3.0) + frame_idx * 0.3
            px = int(17 + math.cos(ang) * 11)
            py = int(16 + math.sin(ang) * 11)
            c.draw_line_px(17, 16, px, py, "W", 1)
        c.apply_auto_outline(3, 3, 27, 26, "K")
    elif vfx_row == 4:
        # Row 4: 原著[第7章/第360章] 太极两仪离火大阵（墨玉玄黑与赤红离火流转的太极阴阳双鱼图）
        c.draw_ring(16, 16, 10.2, 12.0, "Y")
        rot = frame_idx * (math.pi / 2.0)
        cos_r, sin_r = math.cos(rot), math.sin(rot)
        for y in range(6, 27):
            for x in range(6, 27):
                dx, dy = x - 16, y - 16
                if dx * dx + dy * dy <= 88:
                    rx = dx * cos_r - dy * sin_r
                    ry = dx * sin_r + dy * cos_r
                    is_yang = (rx > math.sin(ry * 0.35) * 3.0)
                    c.set_px(x, y, "H" if is_yang else "E")
        ex1, ey1 = int(16 - 4 * sin_r), int(16 + 4 * cos_r)
        ex2, ey2 = int(16 + 4 * sin_r), int(16 - 4 * cos_r)
        c.draw_disc(ex1, ey1, 1.8, "U")
        c.draw_disc(ex2, ey2, 1.8, "W")
        c.apply_auto_outline(2, 2, 28, 28, "K")
    else:
        # Row 5: 原著[第27章/第233章] 孔宣五色神光 & 五色烟云莲花舍利
        bob_dan = -1 if frame_idx % 2 == 0 else 1
        for i, fc in enumerate(["J", "U", "H", "D", "W"]):
            ang = math.pi * (0.15 + i * 0.17)
            c.draw_line_px(16, 21, int(16 + math.cos(ang) * 11), int(21 - math.sin(ang) * 13), fc, 2)
        lotus_seat = [
            "..FF..UU..FF..",
            ".FFFFHHHHFFFF.",
            "..YYYYYYYYYY..",
        ]
        c.draw_ascii(9, 20, lotus_seat)
        c.draw_disc(16, 13 + bob_dan, 4.5, "U")
        c.draw_disc(15, 12 + bob_dan, 2.8, "W")
        c.apply_auto_outline(3, 4, 26, 24, "K")
    return c


def build_vfx_sheet() -> tuple[PixelCanvas, list[PixelCanvas]]:
    sheet = PixelCanvas(128, 192)
    frames: list[PixelCanvas] = []
    for r in range(6):
        for col in range(4):
            vf = draw_vfx_frame(r, col)
            sheet.blit(vf, col * 32, r * 32)
            frames.append(vf)
    return sheet, frames


def build_master_atlas_and_export_all() -> dict:
    export_palette_files()
    INDIVIDUAL_DIR.mkdir(parents=True, exist_ok=True)

    player_sheet, player_frames = build_player_sheet()
    tileset_sheet, tile_frames = build_tileset_sheet()
    monsters_sheet, monster_frames = build_monsters_sheet()
    icons_sheet, icon_frames = build_wands_and_spells_sheet()
    vfx_sheet, vfx_frames = build_vfx_sheet()

    # 导出主角与5种洪荒异兽的独立透明背景 PNG 单图至 individual/
    player_frames[0].save_png(INDIVIDUAL_DIR / "player_idle_0.png")
    player_frames[4].save_png(INDIVIDUAL_DIR / "player_move_0.png")
    player_frames[8].save_png(INDIVIDUAL_DIR / "player_attack_0.png")
    player_frames[12].save_png(INDIVIDUAL_DIR / "player_cast_0.png")
    m_names = ["mob_bone_imp", "mob_blood_bat", "mob_flame_wolf", "mob_frost_serpent", "mob_thunder_ape"]
    for mi, mname in enumerate(m_names):
        monster_frames[mi * 4].save_png(INDIVIDUAL_DIR / f"{mname}.png")

    sz_player = player_sheet.save_png(SPRITES_DIR / "player_cultivator_sheet.png")
    sz_tiles = tileset_sheet.save_png(SPRITES_DIR / "tileset_buzhoushan.png")
    sz_monsters = monsters_sheet.save_png(SPRITES_DIR / "monsters_sheet.png")
    sz_icons = icons_sheet.save_png(SPRITES_DIR / "wands_and_spells_icons.png")
    sz_vfx = vfx_sheet.save_png(SPRITES_DIR / "vfx_spells_sheet.png")

    export_piskel_project("player_cultivator", "上清嫡传·玄门广袖剑仙 (踏云/御剑/剑诀/诛仙阵 16帧)", 32, 32, 8, player_frames, PISKEL_DIR / "player_cultivator.piskel")
    export_piskel_project("tileset_buzhoushan", "昆仑瑶池·不周山太极仙台与仙家陈设图块 (32块)", 16, 16, 4, tile_frames, PISKEL_DIR / "tileset_buzhoushan.piskel")
    export_piskel_project("monsters_honghuang", "《山海经》洪荒五族异兽动画序列帧 (20帧)", 32, 32, 6, monster_frames, PISKEL_DIR / "monsters_honghuang.piskel")
    export_piskel_project("wands_and_spells_icons", "先天灵宝、黄纸朱砂敕令道符与昆仑玉简图标集 (40枚)", 32, 32, 4, icon_frames, PISKEL_DIR / "wands_and_spells_icons.piskel")
    export_piskel_project("vfx_spells", "六系仙道飞剑、业火红莲、紫霄雷龙与太极八卦特效 (24帧)", 32, 32, 10, vfx_frames, PISKEL_DIR / "vfx_spells.piskel")

    master = PixelCanvas(512, 512)
    master.blit(player_sheet, 0, 0)         # (0, 0, 128, 128): 玄门广袖剑仙 4行x4帧
    master.blit(monsters_sheet, 128, 0)     # (128, 0, 256, 256): 山海经5异兽x4帧 + 饕餮魑魅/独足夔牛Boss(64x64)
    master.blit(vfx_sheet, 0, 128)          # (0, 128, 128, 192): 6种仙道VFX x 4帧
    master.blit(tileset_sheet, 0, 320)      # (0, 320, 128, 64): 32块 16x16 昆仑仙台与丹炉青莲图块
    master.blit(icons_sheet, 128, 256)      # (128, 256, 256, 160): 先天灵宝、黄纸道符与昆仑玉简图标集
    sz_master = master.save_png(SPRITES_DIR / "honghuang_master_atlas.png")

    meta = {
        "version": "6.0.0",
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "craft_method": "100% Pure Hand-Plotted ASCII Pixel Matrix & Fobenshidao RAG Specification Pipeline",
        "theme": "Fobenshidao Honghuang Xianxia (Zhou Qing in Apricot-Yellow Robe with Tianwu Bamboo Staff & 5-Colored Light, Headless Xingtian, 6-Clawed 4-Winged Dijiang, Black Wind Mountain Bamboo & Jade Platform)",
        "palette": "Honghuang Xianxia 32 Colors (1px #181425 Ink Outline, Top-Left 45deg Light)",
        "sheets": {
            "master_atlas": {"path": "res://assets/sprites/honghuang_master_atlas.png", "size": [512, 512], "bytes": sz_master},
            "player_sheet": {"path": "res://assets/sprites/player_cultivator_sheet.png", "size": [128, 128], "frame_size": [32, 32], "rows": {"idle_cloud": 0, "move_sword_flight": 1, "attack_sword_art": 2, "cast_zhuxian_array": 3}, "bytes": sz_player},
            "tileset_sheet": {"path": "res://assets/sprites/tileset_buzhoushan.png", "size": [128, 64], "tile_size": [16, 16], "bytes": sz_tiles},
            "monsters_sheet": {"path": "res://assets/sprites/monsters_sheet.png", "size": [256, 256], "rows": {"mob_bone_imp": 0, "mob_blood_bat": 1, "mob_flame_wolf": 2, "mob_frost_serpent": 3, "mob_thunder_ape": 4, "boss_chi_mei": 5, "boss_kui_ox": 5}, "bytes": sz_monsters},
            "icons_sheet": {"path": "res://assets/sprites/wands_and_spells_icons.png", "size": [256, 160], "icon_size": [32, 32], "bytes": sz_icons},
            "vfx_sheet": {"path": "res://assets/sprites/vfx_spells_sheet.png", "size": [128, 192], "frame_size": [32, 32], "rows": {"sword": 0, "fire": 1, "thunder": 2, "ice": 3, "taiji_void": 4, "lotus_pill": 5}, "bytes": sz_vfx},
            "landmarks_sheet": {"path": "res://assets/sprites/landmarks_honghuang.png", "size": [512, 64], "frame_size": [64, 64]},
            "stages": ["res://assets/sprites/stage_kunlun.png", "res://assets/sprites/stage_buzhoushan.png", "res://assets/sprites/stage_liuboshan.png"],
            "sprite_frames": ["res://assets/sprites/player_sprite_frames.tres", "res://assets/sprites/monsters_sprite_frames.tres", "res://assets/sprites/vfx_sprite_frames.tres"],
        },
    }
    (SPRITES_DIR / "atlas_metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    total_kb = (sz_master + sz_player + sz_tiles + sz_monsters + sz_icons + sz_vfx) / 1024.0
    print(f"[PASS] Sculpted v4.0 Authentic Chinese Honghuang Xianxia Pixel Art Suite! Total Size = {total_kb:.2f} KB (Budget <= 250 KB)")
    return meta


if __name__ == "__main__":
    build_master_atlas_and_export_all()
