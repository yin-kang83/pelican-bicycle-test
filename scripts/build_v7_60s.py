# -*- coding: utf-8 -*-
"""v7 60 秒 MP4 管线（传动系统自洽版）。

结构：96 帧（24fps）= 4 秒大循环 ×15 → 60.00s / 1440 帧。

运动学自洽（与 24 帧短版同一套传动关系）：
  曲柄/牙盘 11.25°/帧（3 圈/4s）；链条 5.8px/帧（58 个链节周期/循环）；
  飞轮/车轮 16.875°/帧（4.5 圈/4s，牙盘/飞轮 ≈1.5）；
  地面/背景 25px/帧（2400px/4s，与车轮滚动线速度 25.33px/帧 仅差 1.3%）。
  车轮 180° 对置标记 + 飞轮 20 齿周期 + 半圈整数倍 → 循环无缝。

太阳不烘焙进帧：透明 PNG 由 ffmpeg overlay 连续 60s 运动
（中心 (694,64) → (424,85)，x=−4.5px/s、y=+0.35px/s）。

用法：python build_v7_60s.py
"""
import math
import subprocess
import sys
from pathlib import Path

import build_v7 as B
import build_v7_anim as A

FRAMES60 = 96
FRAME_DIR = B.SCRIPT_DIR / "_v7_frames60"
PREVIEW = B.PREVIEW
OUT = B.WS / "pelican-riding-sea-60s-v7.mp4"

# 60s 运动学
CRANK_DPS = 11.25         # 曲柄/牙盘（3 圈/4s）
WHEEL_DPS = 16.875        # 飞轮/车轮（4.5 圈/4s = 1.5 × 曲柄）
CHAIN_PX = 5.8            # 链条 px/帧（循环 58 个链节周期）
FISH_DPS = 15.0           # 蓝鱼 4 圈/4s（品牌彩蛋，整数圈保证无缝）
BODY_AMP = 2.2
BG_PX = 25.0              # 背景/地面 px/帧（2400px/4s）
SKY_PX = 800.0 / FRAMES60 # 云/海鸥 800px/4s（1/3 速视差）
SUN_CENTER0 = (694.0, 64.0)
SUN_VX, SUN_VY = -4.5, 0.35
SUN_R = 46.0


def build_sun_png():
    from PIL import Image, ImageDraw
    size = int(SUN_R * 2)
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = size / 2.0
    d.ellipse([0, 0, size - 1, size - 1], fill=(255, 233, 168, 71))
    d.ellipse([c - 32, c - 32, c + 32, c + 32], fill=(255, 233, 168, 255))
    p = FRAME_DIR / "sun.png"
    im.save(p)
    return p


def render_frames60():
    static_text = A.STATIC_SVG.read_text(encoding="utf-8")
    poses = A.poses_for(CRANK_DPS, 32)      # 11.25°×32 = 360° → 腿 IK 循环 32 帧
    FRAME_DIR.mkdir(exist_ok=True)
    for old in list(FRAME_DIR.glob("f*.png")) + list(FRAME_DIR.glob("f*.svg")):
        old.unlink()
    for i in range(FRAMES60):
        p = poses[i % 32]
        t = A.frame_svg(
            static_text, i, p,
            crank_deg=CRANK_DPS * i,
            wheel_deg=WHEEL_DPS * i,
            flywheel_deg=WHEEL_DPS * i,
            fish_deg=-140.0 + FISH_DPS * i,
            bob=BODY_AMP * math.sin(2.0 * math.pi * 6.0 * i / FRAMES60),
            ground_shift=-BG_PX * i,
            chain_offset=-CHAIN_PX * i,
            fg_shift=-(50.0 * i) % 800.0,       # 近景 2× 地面速度（50px/帧），800px 周期无缝
            gull_dy=2.5 * math.sin(2.0 * math.pi * 4.0 * i / FRAMES60),
            boat_dy=1.2 * math.sin(2.0 * math.pi * 6.0 * i / FRAMES60),
            sky_shift=-SKY_PX * i,
            remove_sun=True)
        svg_path = FRAME_DIR / ("f%03d.svg" % i)
        svg_path.write_text(t, encoding="utf-8")
        B.render(svg_path, FRAME_DIR / ("f%03d.png" % i))
        if i % 8 == 0:
            print("rendered %03d/%d" % (i, FRAMES60))
    print("rendered %03d/%d (done)" % (FRAMES60, FRAMES60))
    return poses


def encode():
    ff = A.find_ffmpeg()
    short4 = FRAME_DIR / "short4.mp4"
    cmd1 = [ff, "-y", "-framerate", "24", "-i", str(FRAME_DIR / "f%03d.png"),
            "-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p",
            "-crf", "18", "-movflags", "+faststart", str(short4)]
    r1 = subprocess.run(cmd1, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    if not short4.exists():
        raise RuntimeError("short4 encode failed: " + (r1.stderr or "")[-800:])
    sun_png = FRAME_DIR / "sun.png"
    overlay = ("[0:v][1:v]overlay=x='%.1f-%.1f*t':y='%.1f+%.2f*t':eval=frame:shortest=1"
               % (SUN_CENTER0[0] - SUN_R, -SUN_VX, SUN_CENTER0[1] - SUN_R, SUN_VY))
    cmd2 = [ff, "-y", "-stream_loop", "14", "-i", str(short4),
            "-loop", "1", "-framerate", "24", "-i", str(sun_png),
            "-filter_complex", overlay,
            "-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p",
            "-crf", "18", "-movflags", "+faststart", "-t", "60", str(OUT)]
    r2 = subprocess.run(cmd2, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)
    if not OUT.exists():
        raise RuntimeError("60s encode failed: " + (r2.stderr or "")[-1500:])
    return ff, short4


def verify(ff):
    from PIL import Image
    import numpy as np
    info = []
    r = subprocess.run([ff, "-hide_banner", "-i", str(OUT)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    for ln in (r.stderr or "").splitlines():
        if "Duration" in ln or "Video:" in ln:
            info.append(ln.strip())
    n = [0]

    def on_line(ln):
        n[0] = ln
    subprocess.run([ff, "-hide_banner", "-i", str(OUT), "-map", "0:v", "-c", "copy", "-f", "null", "-"],
                   capture_output=True, timeout=300)
    # 帧数、首帧≈静态、太阳轨迹
    subprocess.run([ff, "-y", "-ss", "0", "-i", str(OUT), "-frames:v", "1", str(PREVIEW / "v7_60s_t00.png")],
                   capture_output=True, timeout=120)
    static = np.asarray(Image.open(A.STATIC_PNG).convert("RGB")).astype(np.int16)
    f0 = np.asarray(Image.open(PREVIEW / "v7_60s_t00.png").convert("RGB")).astype(np.int16)
    d = np.abs(static - f0).sum(axis=2)
    info.append("t=0 vs static: changed px=%d (max diff=%d)" % (int((d > 30).sum()), int(d.max())))
    for sec in (20, 40, 59):
        p = PREVIEW / ("v7_60s_t%02d.png" % sec)
        subprocess.run([ff, "-y", "-ss", str(sec), "-i", str(OUT), "-frames:v", "1", str(p)],
                       capture_output=True, timeout=120)
        im = Image.open(p).convert("RGB")
        px = im.load()
        xs, ys = [], []
        for y in range(0, 170):
            for x in range(250, 780):
                r_, g_, b_ = px[x, y]
                if r_ > 248 and 225 <= g_ <= 242 and 160 <= b_ <= 180:
                    xs.append(x)
                    ys.append(y)
        if xs:
            cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
        else:
            cx = cy = float("nan")
        ex, ey = SUN_CENTER0[0] + SUN_VX * sec, SUN_CENTER0[1] + SUN_VY * sec
        info.append("t=%2ds sun center=(%.1f,%.1f) expected=(%.1f,%.1f) d=(%.1f,%.1f)"
                    % (sec, cx, cy, ex, ey, abs(cx - ex), abs(cy - ey)))
    # 运动学自洽
    cr = math.radians(CRANK_DPS)
    wh = math.radians(WHEEL_DPS)
    info.append("kinematics: crank=%.2f°/f chain=%.2fpx/f chainring_rim=%.2fpx/f flywheel_rim=%.2fpx/f"
                % (CRANK_DPS, CHAIN_PX, cr * B.CHAINRING_R, wh * B.FLYWHEEL_R))
    info.append("            wheel=%.2f°/f ground=%.2fpx/f bg=%.2fpx/f wheel-ground slip=%.1f%%"
                % (WHEEL_DPS, wh * 86.0, BG_PX, 100 * (BG_PX / (wh * 86.0) - 1)))
    info.append("loop totals: crank=%.0f° chain=%.1fpx(=%d 链节周期) flywheel=%.0f° wheel=%.0f° bg=%.0fpx"
                % (CRANK_DPS * FRAMES60, CHAIN_PX * FRAMES60, round(CHAIN_PX * FRAMES60 / 9.6),
                   WHEEL_DPS * FRAMES60, WHEEL_DPS * FRAMES60, BG_PX * FRAMES60))
    return info


def contact_sheets():
    from PIL import Image
    ims = []
    for sec in (0, 15, 30, 45, 59):
        p = PREVIEW / ("v7_60s_t%02d.png" % sec)
        if p.exists():
            im = Image.open(p).convert("RGB")
            if sec == 30:
                im.save(PREVIEW / "v7_60s_t30_full.png")
            ims.append(im.resize((400, 300), Image.LANCZOS))
    if ims:
        sheet = Image.new("RGB", (400 * len(ims) + 6 * (len(ims) - 1), 300), (255, 255, 255))
        for k, im in enumerate(ims):
            sheet.paste(im, (k * 406, 0))
        sheet.save(PREVIEW / "v7_60s_strip.png")
    # 60s 版传动抽帧（0/0.083/0.167/0.25s）
    ff = A.find_ffmpeg()
    crop = (240, 380, 500, 480)
    sc = 2.2
    parts = []
    for k, tsec in enumerate((0.0, 0.0833, 0.1667, 0.25)):
        p = PREVIEW / ("v7_60s_gear_%02d.png" % k)
        subprocess.run([ff, "-y", "-ss", ("%.4f" % tsec), "-i", str(OUT), "-frames:v", "1", str(p)],
                       capture_output=True, timeout=120)
        if p.exists():
            parts.append(Image.open(p).convert("RGB").crop(crop))
    if parts:
        w2, h2 = int(parts[0].width * sc), int(parts[0].height * sc)
        sheet = Image.new("RGB", (w2 * 2 + 6, h2 * 2 + 6), (255, 255, 255))
        for k, im in enumerate(parts):
            sheet.paste(im.resize((w2, h2), Image.LANCZOS), ((k % 2) * (w2 + 6), (k // 2) * (h2 + 6)))
        sheet.save(PREVIEW / "v7_60s_drivetrain_4.png")


def main():
    PREVIEW.mkdir(exist_ok=True)
    if "--skip-render" not in sys.argv:
        render_frames60()
    build_sun_png()
    ff, short4 = encode()
    info = verify(ff)
    contact_sheets()
    print("== 60s mp4 ==")
    print("file:", OUT, OUT.stat().st_size, "B")
    for ln in info:
        print(ln)
    print("short4:", short4, short4.stat().st_size, "B")


if __name__ == "__main__":
    main()
