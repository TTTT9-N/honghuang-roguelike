#!/usr/bin/env python3
"""
基础自然场景生成管线：清爽连续草地 (Meadow/Grassland) + 树林灌木青石 (Trees, Bushes & Rocks)
目标：
1. 移除复杂晦暗的阵纹与人造杂物，回归清新、明亮、舒适的自然草地与树林环境；
2. 生成 640x360 连续平滑的自然草地场景图 (stage_kunlun.png 等)：
   - 明亮柔和的多层次自然草甸绿 (#4E8B41 ~ #66A654 ~ #7DBD65)
   - 自然蜿蜒的林间暖色泥土小径 (#B59668 ~ #C8AC7E) 与中央开阔草坪
   - 右侧清澈的林间浅溪 (#4EA6BA ~ #7CD0E0) 与浅滩
   - 丰富的细小草叶笔触与零星白/黄小野花点缀
3. 生成 512x64 (8个 64x64) 纯粹的自然树林与山石元素图集 (landmarks_honghuang.png)：
   - 0: 茂密阔叶乔木 | 1: 苍翠青松 | 2: 嫩绿林木 | 3: 双生树丛
   - 4: 翠绿花果灌木 | 5: 覆苔大青石 | 6: 溪畔叠石草丛 | 7: 古树桩与林间小花
"""

import math
import struct
import zlib
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SPRITES_DIR = PROJECT_ROOT / "assets" / "sprites"


def clamp_u8(v: float) -> int:
    return 0 if v <= 0.0 else (255 if v >= 255.0 else int(v))


def clamp_01(v: float) -> float:
    return 0.0 if v <= 0.0 else (1.0 if v >= 1.0 else v)


def lerp_rgb(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = clamp_01(t)
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def save_rgba_png(path: Path, width: int, height: int, raw_rows: bytearray) -> int:
    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw_rows), level=6)
    png_bytes = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png_bytes)
    return len(png_bytes)


def meadow_fbm(x: float, y: float, seed: float = 0.0) -> float:
    """生成柔和自然的草地起伏噪声"""
    n1 = math.sin(x * 0.021 + seed) * math.cos(y * 0.025 - seed * 0.6)
    n2 = math.sin((x * 0.048 - y * 0.039) + seed * 1.4) * 0.5
    n3 = math.cos((x * 0.11 + y * 0.095) - seed * 2.0) * 0.25
    return (n1 + n2 + n3) / 1.75


def hash2d(ix: int, iy: int) -> float:
    n = (ix * 374761393 + iy * 668265263) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def render_natural_meadow(variant: int, out_path: Path) -> int:
    w, h = 640, 360
    canvas: list[list[tuple[int, int, int]]] = [[(0, 0, 0) for _ in range(w)] for _ in range(h)]

    grass_dark = (68, 124, 58)
    grass_mid = (94, 158, 74) if variant != 1 else (86, 152, 78)
    grass_light = (126, 188, 92) if variant != 2 else (136, 192, 88)
    dirt_edge = (154, 128, 88)
    dirt_core = (194, 166, 120)
    water_shallow = (108, 194, 208)
    water_deep = (68, 154, 178)
    forest_edge_shade = (46, 92, 44)
    seed = 0.8 + variant * 1.5

    for y in range(h):
        for x in range(w):
            n = meadow_fbm(x, y, seed)

            # 1. 基础连续自然草地（阳光斑驳的深浅草甸平滑过渡，无交叉格纹）
            t_grass = clamp_01(0.52 + n * 0.46)
            if t_grass < 0.5:
                col = lerp_rgb(grass_dark, grass_mid, t_grass * 2.0)
            else:
                col = lerp_rgb(grass_mid, grass_light, (t_grass - 0.5) * 2.0)

            # 2. 原著[第215章]: "石台排排，景玉翠苍，有山还有开凿出来的石阶"
            path_y = 195.0 + math.sin(x * 0.012 + 0.5) * 38.0 + n * 10.0
            dist_path = abs(y - path_y)
            dist_center = math.hypot((x - 310.0) * 0.8, (y - 195.0) * 1.2)
            path_factor = max(
                clamp_01(1.0 - (dist_path - 9.0) / 14.0),
                clamp_01(1.0 - (dist_center - 30.0) / 34.0) * 0.75,
            )
            if path_factor > 0.01:
                pf = path_factor * path_factor * (3.0 - 2.0 * path_factor)
                # 开凿出的古朴青白石阶与青玉石台肌理
                is_step_seam = (dist_center > 38.0 and int(x) % 14 == 0 and dist_path < 11.0)
                stone_light = (206, 218, 212) if not is_step_seam else (128, 146, 138)
                p_col = lerp_rgb((138, 156, 144), stone_light, pf)
                col = lerp_rgb(col, p_col, pf * 0.84)

            # 3. 右侧自然流淌的清澈林间浅溪 + 跨溪原木小桥
            stream_x = 548.0 + math.sin(y * 0.022 + 0.8) * 24.0 + n * 8.0
            dist_stream = abs(x - stream_x)
            if dist_stream < 25.0:
                if abs(y - path_y) < 13.0 and dist_stream < 22.0:
                    # 跨溪原木小桥（温暖木纹桥面与桥栏）
                    is_rail = abs(y - path_y) > 9.5
                    plank = (int(x) % 5 == 0)
                    col = (112, 72, 40) if (is_rail or plank) else (168, 118, 72)
                elif dist_stream > 17.5:
                    bank_t = (25.0 - dist_stream) / 7.5
                    col = lerp_rgb(col, (176, 162, 128), bank_t * 0.7)
                else:
                    wt = 1.0 - dist_stream / 17.5
                    w_col = lerp_rgb(water_shallow, water_deep, clamp_01(wt * 0.85))
                    ripple = math.sin(dist_stream * 0.55 + math.sin(y * 0.08) * 2.0)
                    if ripple > 0.82:
                        w_col = lerp_rgb(w_col, (215, 246, 252), (ripple - 0.82) * 2.5)
                    col = lerp_rgb(col, w_col, clamp_01(wt * 1.4))

            # 4. 四周树林边缘的自然树冠与树荫环绕带
            edge_dx = max(0.0, (abs(x - 320.0) - 255.0) / 65.0)
            edge_dy = max(0.0, (abs(y - 190.0) - 135.0) / 55.0)
            forest_shade = clamp_01(math.hypot(edge_dx, edge_dy) + n * 0.16)
            if forest_shade > 0.05:
                col = lerp_rgb(col, forest_edge_shade, forest_shade * 0.6)

            canvas[y][x] = col

    # 5. 在草地上点缀柔和自然的草叶细节与小花（避开泥土路与溪流，且不产生密集麻点）
    for gy in range(28, h - 28, 16):
        for gx in range(28, w - 28, 18):
            h_val = hash2d(gx, gy)
            if h_val < 0.28:
                ox = gx + int((h_val * 29) % 11) - 5
                oy = gy + int((h_val * 53) % 11) - 5
                stream_x = 548.0 + math.sin(oy * 0.022 + 0.8) * 24.0
                path_y = 195.0 + math.sin(ox * 0.012 + 0.5) * 38.0
                if abs(ox - stream_x) < 28.0 or abs(oy - path_y) < 26.0 or math.hypot(ox - 310.0, oy - 195.0) < 58.0:
                    continue
                for b_dx, b_h in ((-1, 2), (0, 3), (1, 2)):
                    for sy in range(b_h):
                        px, py = ox + b_dx, oy - sy
                        if 0 <= px < w and 0 <= py < h:
                            canvas[py][px] = (142, 204, 98) if sy >= b_h - 1 else (62, 118, 52)
                if h_val < 0.09 and 3 < ox < w - 4 and 3 < oy < h - 4:
                    f_col = (255, 250, 235) if int(h_val * 1000) % 2 == 0 else (252, 224, 92)
                    canvas[oy - 2][ox + 2] = f_col
                    canvas[oy - 3][ox + 2] = f_col

    raw = bytearray()
    for y in range(h):
        raw.append(0)
        for x in range(w):
            r, g, b = canvas[y][x]
            raw.extend((r, g, b, 255))
    return save_rgba_png(out_path, w, h, raw)


def build_natural_trees_and_rocks(out_path: Path) -> int:
    """
    生成 512x64 (8个 64x64) 纯粹、清晰、立体的自然树木、灌木与山石图集 (landmarks_honghuang.png)
    0: 茂密阔叶乔木 | 1: 苍翠青松 | 2: 暖绿阔叶树 | 3: 双生林木丛
    4: 花果灌木丛   | 5: 覆苔大青石 | 6: 溪畔叠石草丛 | 7: 古树桩与林间蘑菇
    """
    w, h = 512, 64
    canvas = [[(0, 0, 0, 0) for _ in range(w)] for _ in range(h)]

    def blend_px(px: int, py: int, r: int, g: int, b: int, a: int) -> None:
        if 0 <= px < w and 0 <= py < h and a > 0:
            dr, dg, db, da = canvas[py][px]
            if da == 0:
                canvas[py][px] = (r, g, b, a)
            else:
                af = a / 255.0
                nr = clamp_u8(dr * (1.0 - af) + r * af)
                ng = clamp_u8(dg * (1.0 - af) + g * af)
                nb = clamp_u8(db * (1.0 - af) + b * af)
                na = min(255, da + int(a * (1.0 - da / 255.0)))
                canvas[py][px] = (nr, ng, nb, na)

    def draw_soft_disc(cx: float, cy: float, rad: float, col: tuple[int, int, int], max_a: int = 255, hard: float = 0.78) -> None:
        ir = int(math.ceil(rad + 1))
        for y in range(int(cy) - ir, int(cy) + ir + 1):
            for x in range(int(cx) - ir, int(cx) + ir + 1):
                d = math.hypot(x - cx, y - cy)
                if d <= rad:
                    t = 1.0 if d <= rad * hard else clamp_01(1.0 - (d - rad * hard) / max(0.01, rad * (1.0 - hard)))
                    blend_px(x, y, col[0], col[1], col[2], int(max_a * (t ** 1.4)))

    def draw_soft_ellipse(cx: float, cy: float, rx: float, ry: float, col: tuple[int, int, int], max_a: int = 255) -> None:
        irx, iry = int(math.ceil(rx + 1)), int(math.ceil(ry + 1))
        for y in range(int(cy) - iry, int(cy) + iry + 1):
            for x in range(int(cx) - irx, int(cx) + irx + 1):
                d = math.hypot((x - cx) / max(1.0, rx), (y - cy) / max(1.0, ry))
                if d <= 1.0:
                    t = 1.0 if d <= 0.72 else (1.0 - (d - 0.72) / 0.28)
                    blend_px(x, y, col[0], col[1], col[2], int(max_a * t))

    def draw_trunk(x0: float, y0: float, x1: float, y1: float, r0: float, r1: float, dark_c: tuple[int, int, int], light_c: tuple[int, int, int]) -> None:
        steps = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 1
        for i in range(steps + 1):
            t = i / max(1, steps)
            px = x0 + (x1 - x0) * t
            py = y0 + (y1 - y0) * t
            rad = r0 + (r1 - r0) * t
            draw_soft_disc(px, py, rad, dark_c, 255, 0.85)
            draw_soft_disc(px - rad * 0.25, py, rad * 0.65, light_c, 255, 0.8)

    def draw_canopy_cluster(blobs: list[tuple[float, float, float]], c_shadow: tuple[int, int, int], c_mid: tuple[int, int, int], c_high: tuple[int, int, int]) -> None:
        for bx, by, br in blobs:
            draw_soft_disc(bx, by + 2.5, br, c_shadow, 255, 0.82)
        for bx, by, br in blobs:
            draw_soft_disc(bx, by, br * 0.92, c_mid, 255, 0.78)
        for bx, by, br in blobs:
            draw_soft_disc(bx - br * 0.22, by - br * 0.24, br * 0.62, c_high, 250, 0.72)

    for idx in range(8):
        ox = idx * 64
        cx = ox + 32

        # 底部柔和的草地树影椭圆
        draw_soft_ellipse(cx, 53, 19.0, 6.0, (34, 72, 32), 145)
        draw_soft_ellipse(cx, 52, 12.0, 4.0, (48, 96, 42), 180)

        if idx == 0:
            # 0: 茂密阔叶大乔木
            draw_trunk(cx, 52, cx, 30, 5.2, 3.5, (92, 58, 34), (138, 92, 54))
            draw_trunk(cx, 35, cx - 8, 25, 2.8, 1.8, (92, 58, 34), (138, 92, 54))
            draw_trunk(cx, 35, cx + 8, 26, 2.8, 1.8, (92, 58, 34), (138, 92, 54))
            blobs = [(cx - 12, 28, 11.5), (cx + 12, 29, 11.0), (cx - 7, 18, 11.5), (cx + 8, 19, 11.0), (cx, 14, 13.0), (cx, 25, 12.5)]
            draw_canopy_cluster(blobs, (38, 92, 42), (64, 142, 62), (118, 196, 88))
        elif idx == 1:
            # 1: 苍翠青松
            draw_trunk(cx + 2, 52, cx - 2, 34, 4.5, 3.2, (84, 50, 30), (126, 78, 46))
            draw_trunk(cx - 2, 34, cx + 3, 20, 3.0, 2.0, (84, 50, 30), (126, 78, 46))
            blobs = [(cx - 12, 32, 9.5), (cx + 11, 28, 9.5), (cx - 6, 22, 10.0), (cx + 6, 19, 9.5), (cx, 13, 11.0)]
            draw_canopy_cluster(blobs, (26, 78, 52), (46, 124, 78), (92, 178, 112))
        elif idx == 2:
            # 2: 原著[第215章/第295章] 黑风山苍翠青竹林（成簇修长青竹，竹节分明、翠叶婆娑——周青天蜈竹杖本体！）
            for bx, top_y in ((cx - 9, 12), (cx - 3, 8), (cx + 4, 10), (cx + 10, 15)):
                draw_trunk(bx, 52, bx, top_y, 2.2, 1.6, (28, 108, 52), (96, 198, 108))
                # 清晰的青竹竹节环纹
                for ny in range(top_y + 6, 50, 7):
                    draw_soft_ellipse(bx, ny, 2.5, 1.0, (182, 238, 168), 245)
            # 顶部婆娑翠竹叶簇
            blobs = [(cx - 11, 16, 7.5), (cx + 11, 18, 7.5), (cx - 4, 11, 8.5), (cx + 5, 12, 8.0)]
            draw_canopy_cluster(blobs, (24, 92, 46), (52, 156, 78), (124, 218, 122))
        elif idx == 3:
            # 3: 原著[第215章] 松竹交映双生林簇（一株苍松 + 两竿翠竹）
            draw_trunk(cx - 7, 52, cx - 8, 28, 4.0, 2.8, (88, 54, 32), (134, 86, 50))
            blobs_big = [(cx - 14, 27, 9.0), (cx - 2, 27, 9.0), (cx - 8, 18, 10.5)]
            draw_canopy_cluster(blobs_big, (34, 88, 44), (58, 138, 64), (112, 192, 88))
            for bx, top_y in ((cx + 6, 16), (cx + 12, 20)):
                draw_trunk(bx, 52, bx, top_y, 2.0, 1.5, (28, 108, 52), (96, 198, 108))
            blobs_sml = [(cx + 6, 18, 6.8), (cx + 13, 21, 6.5)]
            draw_canopy_cluster(blobs_sml, (26, 96, 48), (58, 162, 82), (132, 222, 126))
        elif idx == 4:
            # 4: 原著[第214章] 洞府奇花瑶草丛（翠绿灵草簇拥五色瑶花）
            blobs = [(cx - 11, 45, 9.0), (cx + 11, 45, 9.0), (cx - 5, 38, 9.5), (cx + 5, 38, 9.5), (cx, 34, 10.5)]
            draw_canopy_cluster(blobs, (32, 88, 46), (58, 142, 68), (112, 198, 96))
            for fx, fy, fc in ((cx - 9, 41, (244, 114, 182)), (cx + 7, 36, (250, 204, 21)), (cx - 2, 32, (103, 232, 249)), (cx + 9, 44, (248, 113, 113)), (cx - 4, 45, (255, 255, 255))):
                draw_soft_disc(fx, fy, 2.6, fc, 255, 0.78)
        elif idx == 5:
            # 5: 原著[第215章] 排排青玉石台（开凿规整的古朴双层青玉石台，覆有翠苔）
            draw_soft_ellipse(cx, 46, 18.0, 9.5, (84, 108, 106), 255)
            draw_soft_ellipse(cx, 43, 16.5, 8.0, (148, 178, 172), 255)
            draw_soft_ellipse(cx, 38, 12.5, 6.5, (96, 124, 120), 255)
            draw_soft_ellipse(cx, 36, 11.5, 5.5, (188, 216, 208), 255)
            draw_soft_ellipse(cx - 5, 35, 5.5, 2.5, (82, 158, 78), 235)
        elif idx == 6:
            # 6: 原著[第215章] 幽泉山涧景玉苍石
            draw_soft_ellipse(cx - 5, 43, 12.5, 9.5, (64, 106, 98), 255)
            draw_soft_ellipse(cx - 7, 40, 8.5, 6.5, (112, 168, 154), 255)
            draw_soft_ellipse(cx + 9, 47, 8.5, 6.5, (52, 88, 82), 255)
            draw_soft_ellipse(cx + 8, 45, 6.0, 4.5, (96, 146, 136), 255)
            draw_soft_disc(cx + 2, 36, 4.5, (74, 158, 76), 245)
        else:
            # 7: 原著[第175章] 翠绿晶莹、光滑鉴人的仙府碧玉柱（高耸碧绿晶莹玉柱，柱顶泛灵玉瑞光）
            draw_soft_ellipse(cx, 50, 12.0, 5.0, (142, 172, 168), 255)
            for y in range(14, 49):
                draw_soft_disc(cx, y, 6.8, (24, 118, 92), 255, 0.88)
                draw_soft_disc(cx - 2.0, y, 4.2, (74, 212, 168), 250, 0.82)
                draw_soft_disc(cx - 3.0, y, 1.8, (208, 252, 236), 245, 0.8)
            draw_soft_ellipse(cx, 14, 7.5, 3.2, (156, 242, 212), 255)

    raw = bytearray()
    for y in range(h):
        raw.append(0)
        for x in range(w):
            r, g, b, a = canvas[y][x]
            raw.extend((r, g, b, a))
    return save_rgba_png(out_path, w, h, raw)


def main() -> None:
    sz0 = render_natural_meadow(0, SPRITES_DIR / "stage_kunlun.png")
    sz1 = render_natural_meadow(1, SPRITES_DIR / "stage_buzhoushan.png")
    sz2 = render_natural_meadow(2, SPRITES_DIR / "stage_liuboshan.png")
    sz_lm = build_natural_trees_and_rocks(SPRITES_DIR / "landmarks_honghuang.png")
    print(
        f"[PASS] Built Natural Meadow & Forest Assets! "
        f"Meadow={sz0/1024:.1f}KB, Trees&Rocks={sz_lm/1024:.1f}KB"
    )


if __name__ == "__main__":
    main()
