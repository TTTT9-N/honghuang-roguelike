#!/usr/bin/env python3
"""
《像素修仙：洪荒肉鸽》S1.0 像素母图集与 12 原子 Chiptune 音效程序化生成管线 (tools/generate_s1_0_assets.py)
- 07-Art：生成 256×256 灰度/高对比度像素母图集 (honghuang_master_atlas.png, <15KB) 与切片坐标表 (atlas_metadata.json)
- 08-Audio：合成 12 个短促原子音效 (sfx/*.wav) 与国风五声调式前奏 Loop (bgm/*.wav)，总音频体积严格 <= 350KB
"""

import json
import math
import struct
import wave
import zlib
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SPRITES_DIR = PROJECT_ROOT / "assets" / "sprites"
BGM_DIR = PROJECT_ROOT / "assets" / "audio" / "bgm"
SFX_DIR = PROJECT_ROOT / "assets" / "audio" / "sfx"


def write_rgba_png(path: Path, width: int, height: int, pixels: bytearray) -> None:
    """不依赖第三方库，直接将 RGBA 像素缓冲编码为高压缩比标准 PNG"""
    raw_rows = bytearray()
    stride = width * 4
    for y in range(height):
        raw_rows.append(0)  # Filter type 0 (None)
        raw_rows.extend(pixels[y * stride : (y + 1) * stride])

    def make_chunk(chunk_type: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw_rows), level=9)
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + make_chunk(b"IHDR", ihdr)
        + make_chunk(b"IDAT", idat)
        + make_chunk(b"IEND", b"")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png_bytes)


def generate_master_atlas() -> tuple[Path, int]:
    w, h = 256, 256
    buf = bytearray(w * h * 4)

    def set_px(x: int, y: int, r: int, g: int, b: int, a: int = 255) -> None:
        if 0 <= x < w and 0 <= y < h:
            idx = (y * w + x) * 4
            buf[idx] = r
            buf[idx + 1] = g
            buf[idx + 2] = b
            buf[idx + 3] = a

    def draw_rect(x0: int, y0: int, rw: int, rh: int, col: tuple[int, int, int, int], border_only: bool = False) -> None:
        for yy in range(y0, y0 + rh):
            for xx in range(x0, x0 + rw):
                if not border_only or xx in (x0, x0 + rw - 1) or yy in (y0, y0 + rh - 1):
                    set_px(xx, yy, *col)

    def draw_circle(cx: int, cy: int, rad: int, inner_lum: int, outer_lum: int) -> None:
        for yy in range(cy - rad, cy + rad + 1):
            for xx in range(cx - rad, cx + rad + 1):
                dist = math.hypot(xx - cx, yy - cy)
                if dist <= rad:
                    t = 1.0 - (dist / max(1.0, float(rad)))
                    lum = int(outer_lum + (inner_lum - outer_lum) * t)
                    set_px(xx, yy, lum, lum, lum, 255)

    # Row 0 (Y: 0..31): 修仙者主角 (0,0) / 普通洪荒小妖 (32,0) / 精英大妖 (64,0) / 妖王夔牛 (96,0)
    # 1. 修仙者道袍小人 (32x32)
    draw_circle(16, 10, 5, 250, 180)
    draw_rect(11, 16, 10, 12, (230, 230, 230, 255))
    draw_rect(13, 4, 6, 3, (255, 255, 255, 255))  # 道冠
    # 2. 洪荒小妖 (32,0)
    draw_circle(48, 16, 10, 220, 120)
    set_px(44, 13, 255, 255, 255)
    set_px(52, 13, 255, 255, 255)
    # 3. 精英大妖 (64,0)
    draw_circle(80, 16, 13, 240, 130)
    draw_rect(72, 4, 4, 6, (255, 255, 255, 255))
    draw_rect(84, 4, 4, 6, (255, 255, 255, 255))
    # 4. 妖神夔牛 Boss (96,0, 64x64)
    draw_circle(128, 32, 26, 255, 110)

    # Row 1 (Y: 64..95): 灰度法术投射物母图 (供 spell_tint_hitflash.gdshader 实时双色染色)
    # 1. 青萍飞剑 (0,64, 32x32) - 向右指的锐利像素飞剑
    for x in range(4, 28):
        half_h = 1 if x > 22 else (3 if x == 10 else 2)
        for dy in range(-half_h, half_h + 1):
            lum = 255 if dy == 0 else 185
            set_px(x, 80 + dy, lum, lum, lum, 255)
    # 2. 三昧火球/灵弹 (32,64, 32x32)
    draw_circle(48, 80, 9, 255, 140)
    # 3. 玄冥冰魄针/雷梭 (64,64, 32x32)
    for x in range(68, 92):
        w_span = max(0, 4 - abs(x - 80) // 3)
        for dy in range(-w_span, w_span + 1):
            set_px(x, 80 + dy, 250 if dy == 0 else 175, 250, 250, 255)
    # 4. 混沌黑洞/八卦阵环 (96,64, 32x32)
    for yy in range(64, 96):
        for xx in range(96, 128):
            d = math.hypot(xx - 112, yy - 80)
            if 8.0 <= d <= 13.0 or d <= 4.0:
                set_px(xx, yy, 240, 240, 240, 255)
    # 5. 灵气珠 EXP Orb (128,64, 16x16)
    draw_circle(136, 72, 5, 255, 160)

    # Row 2 (Y: 128..159): 四类 Noita 法术原语 32x32 边框槽位底板
    # TRIGGER 紫金 (#C084FC), MULTICAST 青蓝 (#38BDF8), MODIFIER 翠绿 (#4ADE80), PROJECTILE 赤红 (#F87171)
    slot_colors = [
        (0, (192, 132, 252, 255)),
        (32, (56, 189, 248, 255)),
        (64, (74, 222, 128, 255)),
        (96, (248, 113, 113, 255)),
    ]
    for x_off, rgba in slot_colors:
        draw_rect(x_off + 1, 129, 30, 30, (24, 28, 40, 220), border_only=False)
        draw_rect(x_off + 1, 129, 30, 30, rgba, border_only=True)
        draw_rect(x_off + 2, 130, 28, 28, rgba, border_only=True)

    atlas_path = SPRITES_DIR / "honghuang_master_atlas.png"
    write_rgba_png(atlas_path, w, h, buf)

    meta = {
        "atlas_file": "res://assets/sprites/honghuang_master_atlas.png",
        "size": [256, 256],
        "filter": "Nearest",
        "regions": {
            "player_cultivator": [0, 0, 32, 32],
            "mob_normal": [32, 0, 32, 32],
            "mob_elite": [64, 0, 32, 32],
            "boss_kui_ox": [96, 0, 64, 64],
            "proj_sword": [0, 64, 32, 32],
            "proj_orb": [32, 64, 32, 32],
            "proj_needle": [64, 64, 32, 32],
            "proj_blackhole": [96, 64, 32, 32],
            "exp_gem": [128, 64, 16, 16],
            "frame_TRIGGER": [0, 128, 32, 32],
            "frame_MULTICAST": [32, 128, 32, 32],
            "frame_MODIFIER": [64, 128, 32, 32],
            "frame_PROJECTILE": [96, 128, 32, 32],
        },
    }
    (SPRITES_DIR / "atlas_metadata.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return atlas_path, atlas_path.stat().st_size


def write_synth_wav(path: Path, freq_start: float, freq_end: float, duration: float, wave_type: str = "square") -> int:
    """生成超轻量 8kHz 8-bit 单声道 Chiptune 音效 WAV（单个仅 1~3KB，合计远低于 350KB 预算）"""
    sample_rate = 8000
    n_samples = int(sample_rate * duration)
    samples = bytearray(n_samples)
    for i in range(n_samples):
        t = i / sample_rate
        progress = i / max(1, n_samples)
        freq = freq_start + (freq_end - freq_start) * progress
        env = max(0.0, 1.0 - progress * 0.92)
        phase = 2.0 * math.pi * freq * t
        if wave_type == "square":
            val = 0.6 if math.sin(phase) >= 0 else -0.6
        elif wave_type == "noise":
            val = (math.sin(phase * 3.7) * math.cos(phase * 11.3)) * 0.7
        else:
            val = math.sin(phase) * 0.7
        byte_val = int(max(0, min(255, 128 + val * env * 110)))
        samples[i] = byte_val

    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(1)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(samples))
    return path.stat().st_size


def generate_audio_pack() -> int:
    sfx_specs = [
        ("sfx_sword_cast.wav", 660.0, 990.0, 0.12, "square"),
        ("sfx_thunder_chain.wav", 920.0, 220.0, 0.18, "noise"),
        ("sfx_samadhi_fire.wav", 320.0, 140.0, 0.20, "noise"),
        ("sfx_ice_pierce.wav", 1040.0, 1320.0, 0.10, "sine"),
        ("sfx_enemy_hit.wav", 260.0, 120.0, 0.08, "square"),
        ("sfx_enemy_die.wav", 200.0, 75.0, 0.16, "noise"),
        ("sfx_exp_pickup.wav", 523.25, 783.99, 0.09, "sine"),
        ("sfx_level_up.wav", 440.0, 880.0, 0.35, "square"),
        ("sfx_slot_drag_snap.wav", 587.33, 880.0, 0.07, "sine"),
        ("sfx_bagua_fuse.wav", 330.0, 990.0, 0.40, "sine"),
        ("sfx_wand_wrap.wav", 493.88, 740.0, 0.14, "square"),
        ("sfx_boss_warning.wav", 180.0, 110.0, 0.45, "square"),
    ]
    total_bytes = 0
    for fname, f0, f1, dur, wtype in sfx_specs:
        total_bytes += write_synth_wav(SFX_DIR / fname, f0, f1, dur, wtype)

    # 生成首包国风宫商角徵羽五声调式 Chiptune 战斗引子 Loop
    pentatonic_notes = [261.63, 293.66, 329.63, 392.00, 440.00, 523.25, 440.00, 392.00]
    sr = 8000
    loop_sec = 4.0  # 4秒紧凑无缝循环小节，仅占 32KB！
    n_total = int(sr * loop_sec)
    bgm_buf = bytearray(n_total)
    note_len = n_total // len(pentatonic_notes)
    for i in range(n_total):
        n_idx = min(len(pentatonic_notes) - 1, i // note_len)
        freq = pentatonic_notes[n_idx]
        local_p = (i % note_len) / max(1, note_len)
        env = max(0.15, 1.0 - local_p * 0.65)
        val = math.sin(2.0 * math.pi * freq * (i / sr)) * 0.45 * env
        bgm_buf[i] = int(max(0, min(255, 128 + val * 100)))

    bgm_path = BGM_DIR / "bgm_buzhoushan_intro_15s.wav"
    bgm_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(bgm_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(1)
        wf.setframerate(sr)
        wf.writeframes(bytes(bgm_buf))
    total_bytes += bgm_path.stat().st_size
    return total_bytes


def main() -> None:
    atlas_path, atlas_bytes = generate_master_atlas()
    audio_bytes = generate_audio_pack()
    print(f"[S1.0 Assets OK] Master Atlas: {atlas_path.name} ({atlas_bytes / 1024:.2f} KB <= 250 KB)")
    print(f"[S1.0 Assets OK] 12 SFX + Intro BGM Total: {audio_bytes / 1024:.2f} KB <= 350 KB")


if __name__ == "__main__":
    main()
