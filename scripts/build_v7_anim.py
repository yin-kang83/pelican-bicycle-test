# -*- coding: utf-8 -*-
"""v7 24 帧动画管线（传动系统自洽版）。

运动学自洽关系（全片统一一套参数，见 README §5）：
  曲柄/牙盘 1:1；链条线速度 = 牙盘缘速度 = 飞轮缘速度；
  飞轮与后轮同轴同速；车轮滚动线速度 = 背景滚动速度。
  链线半径：牙盘 29.5、飞轮 19.7 → 传动比 ≈1.5。

24 帧短循环（1.44s，GIF 60ms/帧）：
  曲柄/牙盘 15°/帧（1 圈）；链条 7.6px/帧（19 个链节周期）；
  飞轮/车轮 22.5°/帧（1.5 圈 = 540°）；地面/背景 33.33px/帧（800px/循环）。
  车轮 180° 对置标记 + 飞轮 20 齿周期 → 540° 循环无缝；
  背景改为 800px 同图块拼接（循环无缝）。

产物：GIF 640×480 / 400×300、MP4 800×600 24fps 1s；自检与接触表。
用法：python build_v7_anim.py
"""
import math
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from copy import deepcopy
from pathlib import Path

import build_v7 as B

FRAMES = 24
FRAME_MS = 60
GIF_W, GIF_H = 640, 480
SMALL_W, SMALL_H = 400, 300
THETA0 = B.STATIC_CRANK_DEG

# 短循环运动学（传动系统自洽）
CRANK_DPS = 15.0          # 曲柄/牙盘 °/帧
WHEEL_DPS = 22.5          # 飞轮/车轮 °/帧（= 1.5 × 曲柄）
CHAIN_PX = 7.6            # 链条 px/帧（= 牙盘缘速度 15°×π/180×29.5 ≈ 7.72）
FISH_DPS = 15.0           # 蓝鱼 °/帧（1 圈/循环，品牌彩蛋；与车轮不必严格联动）
BODY_AMP = 2.2
BG_PX = 800.0 / FRAMES   # 背景/地面 px/帧（= 车轮滚动线速度 22.5°×π/180×86 ≈ 33.77）

FRAME_DIR = B.SCRIPT_DIR / "_v7_frames"
PREVIEW = B.PREVIEW
STATIC_SVG = B.WS / "pelican-on-bicycle-v7-seaside-final.svg"
STATIC_PNG = B.WS / "pelican-on-bicycle-v7-seaside-final.png"
OUT_GIF = B.WS / "pelican-riding-sea-v7.gif"
OUT_GIF_SMALL = B.WS / "pelican-riding-sea-v7-small.gif"
OUT_MP4 = B.WS / "pelican-riding-sea-v7.mp4"

_SVG_NS = "{http://www.w3.org/2000/svg}"
_tiled_cache = None


# ---------------- 背景同图块化（短循环 800px 无缝） ----------------
def tiled_static_text(static_text):
    """把 scroll-a/scroll-p/scroll-b 的 4 份“不同图块”改成同一图块重复，

    这样短循环按 800px 平移时图片内容相位一致，循环处无跳变。
    """
    global _tiled_cache
    if _tiled_cache is not None:
        return _tiled_cache
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    root = ET.fromstring(static_text)
    for gid in ("scroll-a", "scroll-p", "scroll-b"):
        g = root.find(".//%sg[@id='%s']" % (_SVG_NS, gid))
        if g is None:
            raise RuntimeError("scroll group not found: " + gid)
        children = list(g)
        idxs = [k for k, c in enumerate(children)
                if c.tag == _SVG_NS + "g" and (c.get("transform") or "").startswith("translate(")]
        if not idxs:
            raise RuntimeError("scroll copies not found: " + gid)
        tile_children = [deepcopy(c) for c in children[:idxs[0]]]
        # 静态图右缘原本会露出一只“第二图块”的小帆船（x≈778）：
        # 同块拼接后补到每个图块末尾，保证动画第 0 帧 = 静态图。
        if gid == "scroll-b":
            for c in tile_children:
                if c.tag == _SVG_NS + "g" and c.get("id") == "sailboats":
                    boats = list(c)
                    if boats:
                        extra = deepcopy(boats[0])
                        extra.set("transform", "translate(778 352)")
                        c.append(extra)
        for c in children:
            g.remove(c)
        for k in range(4):
            wg = ET.SubElement(g, _SVG_NS + "g")
            wg.set("transform", "translate(%d 0)" % (k * 800))
            for c in tile_children:
                wg.append(deepcopy(c))
    _tiled_cache = ET.tostring(root, encoding="unicode")
    return _tiled_cache


# ---------------- 腿 IK ----------------
def poses_for(step_deg, count):
    """逐帧独立两段 IK（帧 0 = 静态解）。step_deg 为曲柄每帧角度增量。"""
    poses = []
    for i in range(count):
        theta = THETA0 + step_deg * i
        near_pedal = B.pedal_center(theta)
        far_pedal = B.pedal_center(theta + 180.0)
        F_near = B.foot_joint(near_pedal)
        F_far = B.foot_joint(far_pedal)
        Kn, An, dn, bn, cn = B.solve_leg(B.HIP_NEAR, F_near, B.KNEE_DEFAULT_NEAR)
        Kf, Af, df, bf, cf = B.solve_leg(B.HIP_FAR, F_far, B.KNEE_DEFAULT_FAR)
        poses.append(dict(theta=theta, near_pedal=near_pedal, far_pedal=far_pedal,
                          Fn=F_near, Ff=F_far, Kn=Kn, An=An, Kf=Kf, Af=Af,
                          diag=(dn, bn, round(cn, 2), df, bf, round(cf, 2))))
    return poses


def leg_blocks(p):
    far_tibia = ('<g id="leg-far">'
                 + B.tapered_limb(p["Kf"], p["Af"], 6.0, 4.6, "#c08a45", "#7c5520", 1.4) + '</g>')
    far_lower = ('<g id="leg-far-lower">' + B.ankle_svg(p["Af"], near=False)
                 + B.tapered_limb(p["Af"], p["Ff"], 4.6, 3.8, "#b47f40", "#7c5520", 1.3)
                 + B.foot_svg(p["Ff"], near=False) + '</g>')
    near_leg = ('<g id="leg-near">' + B.ankle_svg(p["An"], near=True)
                + B.tapered_limb(p["Kn"], p["An"], 7.4, 5.6, "#e0a24a", "#a06f24", 1.7)
                + B.tapered_limb(p["An"], p["Fn"], 5.6, 4.8, "#d89a44", "#a06f24", 1.6)
                + B.foot_svg(p["Fn"], near=True) + '</g>')
    return far_tibia, far_lower, near_leg


def patch(text, start, end, inner):
    return re.sub(start + r'.*?' + end, lambda m: start + inner + end, text, count=1, flags=re.S)


def set_group_transform_by_attr(text, attr_marker, dy):
    """把带某属性的 <g> 标签补上/替换 translate(0, dy)（远景海鸥起伏用）。"""
    def repl(m):
        tag = m.group(0)
        if "transform=" in tag:
            tag = re.sub(r'transform="[^"]*"', 'transform="translate(0 %.2f)"' % dy, tag)
        else:
            tag = tag[:-1] + ' transform="translate(0 %.2f)">' % dy
        return tag
    return re.sub(r'<g[^>]*' + re.escape(attr_marker) + r'[^>]*>', repl, text)


def frame_svg(static_text, i, p, *, crank_deg, wheel_deg, flywheel_deg, fish_deg, bob,
              ground_shift, chain_offset, fg_shift=0.0, gull_dy=0.0, boat_dy=0.0,
              sky_shift=None, remove_sun=False):
    """通用帧：腿部/传动/轮/鱼/身体/背景/近景/远景物体全部由显式参数驱动。"""
    t = static_text
    if remove_sun:
        t = re.sub(r'<g id="sun-drift">.*?</g>\s*', '', t, count=1, flags=re.S)

    far_tibia, far_lower, near_leg = leg_blocks(p)
    t = patch(t, '<!--V7FAR_START-->', '<!--V7FAR_END-->', "\n  " + far_tibia + "\n  ")
    t = patch(t, '<!--V7FARLOW_START-->', '<!--V7FARLOW_END-->', "\n  " + far_lower + "\n  ")
    t = patch(t, '<!--V7NEAR_START-->', '<!--V7NEAR_END-->', "\n  " + near_leg + "\n  ")
    crank_inner = B.crank_svg(p["theta"])
    crank_inner = crank_inner.replace('<!--V7CRANK_START-->', '').replace('<!--V7CRANK_END-->', '')
    t = patch(t, '<!--V7CRANK_START-->', '<!--V7CRANK_END-->', "\n" + crank_inner.strip("\n ") + "\n    ")

    t = t.replace('<g id="wheel-rear" transform="rotate(0.0 272 432)">',
                  '<g id="wheel-rear" transform="rotate(%.3f 272 432)">' % wheel_deg)
    t = t.replace('<g id="wheel-front" transform="rotate(37.0 578 432)">',
                  '<g id="wheel-front" transform="rotate(%.3f 578 432)">' % (37.0 + wheel_deg))
    t = t.replace('<g id="wheel-fish" transform="rotate(-140.00 578 432)">',
                  '<g id="wheel-fish" transform="rotate(%.3f 578 432)">' % fish_deg)
    t = t.replace('<g id="chainring">',
                  '<g id="chainring" transform="rotate(%.3f 430 432)">' % crank_deg)
    t = t.replace('<g id="freewheel">',
                  '<g id="freewheel" transform="rotate(%.3f 272 432)">' % flywheel_deg)

    t = t.replace('<g id="pelican-body" transform="translate(0 0.00)">',
                  '<g id="pelican-body" transform="translate(0 %.2f)">' % bob)
    t = t.replace('<path id="chain" ',
                  '<path id="chain" stroke-dashoffset="%.2f" ' % chain_offset)
    for gid in ("scroll-a", "scroll-p", "scroll-b"):
        t = t.replace('<g id="%s">' % gid,
                      '<g id="%s" transform="translate(%.2f 0)">' % (gid, ground_shift))
    if sky_shift is not None:
        t = t.replace('<g id="scroll-sky">',
                      '<g id="scroll-sky" transform="translate(%.2f 0)">' % sky_shift)

    # 近景层（2× 地面速度，画在单车之前）
    t = t.replace('<g id="scroll-fg">',
                  '<g id="scroll-fg" transform="translate(%.2f 0)">' % fg_shift)
    # 远景其他运动物体：海鸥起伏、帆船随浪轻微上下
    if abs(gull_dy) > 1e-6:
        t = set_group_transform_by_attr(t, 'stroke="#6f8fa3"', gull_dy)
    if abs(boat_dy) > 1e-6:
        t = t.replace('<g transform="translate(238 352)">',
                      '<g transform="translate(238 %.2f)">' % (352 + boat_dy))
        t = t.replace('<g transform="translate(430 330) scale(0.7)">',
                      '<g transform="translate(430 %.2f) scale(0.7)">' % (330 + 0.8 * boat_dy))
        t = t.replace('<g transform="translate(660 360)">',
                      '<g transform="translate(660 %.2f)">' % (360 + 1.4 * boat_dy))
    return t


def short_frame_svg(static_text, i, p):
    return frame_svg(
        static_text, i, p,
        crank_deg=CRANK_DPS * i,
        wheel_deg=WHEEL_DPS * i,
        flywheel_deg=WHEEL_DPS * i,
        fish_deg=-140.0 + FISH_DPS * i,
        bob=BODY_AMP * math.sin(2.0 * math.pi * 2.0 * i / FRAMES),
        ground_shift=-BG_PX * i,
        chain_offset=-CHAIN_PX * i,
        fg_shift=-1600.0 * i / FRAMES,          # 近景 2× 地面速度（800px 图块周期，无缝）
        gull_dy=2.5 * math.sin(2.0 * math.pi * 2.0 * i / FRAMES),
        boat_dy=1.2 * math.sin(2.0 * math.pi * 3.0 * i / FRAMES))


# ---------------- 渲染 ----------------
def render_frames():
    raw = STATIC_SVG.read_text(encoding="utf-8")
    tiled = tiled_static_text(raw)
    poses = poses_for(CRANK_DPS, FRAMES)
    FRAME_DIR.mkdir(exist_ok=True)
    for old in list(FRAME_DIR.glob("f*.png")) + list(FRAME_DIR.glob("f*.svg")):
        old.unlink()
    for i, p in enumerate(poses):
        svg_path = FRAME_DIR / ("f%02d.svg" % i)
        svg_path.write_text(short_frame_svg(tiled, i, p), encoding="utf-8")
        B.render(svg_path, FRAME_DIR / ("f%02d.png" % i))
        print("rendered frame %02d/%d" % (i, FRAMES))
    return poses


def check_frames(poses):
    from PIL import Image
    import numpy as np

    lines = []
    a = np.asarray(Image.open(STATIC_PNG).convert("RGB")).astype(np.int16)
    b = np.asarray(Image.open(FRAME_DIR / "f00.png").convert("RGB")).astype(np.int16)
    d0 = np.abs(a - b).sum(axis=2)
    lines.append("frame0 vs static png: changed px=%d (max diff=%d)" % (int((d0 > 30).sum()), int(d0.max())))

    dev = 0.0
    for p in poses:
        dev = max(dev,
                  abs(math.dist(p["Kn"], p["An"]) - B.TIBIA_L),
                  abs(math.dist(p["An"], p["Fn"]) - B.TARSUS_L),
                  abs(math.dist(p["Kf"], p["Af"]) - B.TIBIA_L),
                  abs(math.dist(p["Af"], p["Ff"]) - B.TARSUS_L))
    lines.append("leg length max deviation: %.6f px (tibia=%.0f, tarsus=%.0f)" % (dev, B.TIBIA_L, B.TARSUS_L))
    jump_n = max(math.dist(poses[i]["An"], poses[(i + 1) % FRAMES]["An"]) for i in range(FRAMES))
    jump_f = max(math.dist(poses[i]["Af"], poses[(i + 1) % FRAMES]["Af"]) for i in range(FRAMES))
    lines.append("ankle max frame-to-frame jump: near=%.1f px, far=%.1f px" % (jump_n, jump_f))
    offs = []
    for p in poses:
        offs.append(math.hypot(p["Fn"][0] - p["near_pedal"][0], p["Fn"][1] - p["near_pedal"][1]))
        offs.append(math.hypot(p["Ff"][0] - p["far_pedal"][0], p["Ff"][1] - p["far_pedal"][1]))
    lines.append("foot-on-pedal offset: min=%.2f max=%.2f px" % (min(offs), max(offs)))

    # 传动系统区域逐帧变化
    for name, box in (("chainring", (398, 398, 465, 468)), ("freewheel", (248, 408, 298, 458))):
        fr = [np.asarray(Image.open(FRAME_DIR / ("f%02d.png" % i)).convert("RGB").crop(box)).astype(np.int16)
              for i in range(FRAMES)]
        diffs = [int((np.abs(fr[i] - fr[(i + 1) % FRAMES]).sum(axis=2) > 30).sum()) for i in range(FRAMES)]
        lines.append("%s region: %d/%d 帧相邻帧有变化（min=%d max=%d px）"
                     % (name, sum(1 for x in diffs if x > 10), FRAMES, min(diffs), max(diffs)))

    # 运动学自洽表
    cr = math.radians(CRANK_DPS)
    wh = math.radians(WHEEL_DPS)
    chainring_rim = cr * B.CHAINRING_R
    flywheel_rim = wh * B.FLYWHEEL_R
    ground = wh * 86.0
    lines.append("kinematics: crank=%.2f°/f chainring=%.2f°/f chain=%.2fpx/f chainring_rim=%.2fpx/f"
                 % (CRANK_DPS, CRANK_DPS, CHAIN_PX, chainring_rim))
    lines.append("            flywheel=%.2f°/f flywheel_rim=%.2fpx/f wheel=%.2f°/f ground=%.2fpx/f bg=%.2fpx/f"
                 % (WHEEL_DPS, flywheel_rim, WHEEL_DPS, ground, BG_PX))
    lines.append("            chain slip vs chainring=%.1f%% vs flywheel=%.1f%%; wheel-ground slip=%.1f%%; ratio=%.3f"
                 % (100 * (CHAIN_PX / chainring_rim - 1), 100 * (CHAIN_PX / flywheel_rim - 1),
                    100 * (BG_PX / ground - 1), B.CHAINRING_R / B.FLYWHEEL_R))
    lines.append("loop totals: crank=%.0f° chain=%.1fpx(=%d 链节周期) flywheel=%.0f° wheel=%.0f° bg=%.0fpx"
                 % (CRANK_DPS * FRAMES, CHAIN_PX * FRAMES, round(CHAIN_PX * FRAMES / 9.6),
                    WHEEL_DPS * FRAMES, WHEEL_DPS * FRAMES, BG_PX * FRAMES))

    # pose 表
    table = ["i,theta,An.x,An.y,Af.x,Af.y,near_diag,far_diag"]
    for i, p in enumerate(poses):
        table.append("%02d,%.1f,%.2f,%.2f,%.2f,%.2f,%s,%s" % (
            i, p["theta"], p["An"][0], p["An"][1], p["Af"][0], p["Af"][1],
            "/".join(str(x) for x in p["diag"][:3]), "/".join(str(x) for x in p["diag"][3:])))
    (PREVIEW / "anim_pose_table.txt").write_text("\n".join(table), encoding="utf-8")
    (PREVIEW / "anim_check.txt").write_text("\n".join(lines), encoding="utf-8")
    return lines


# ---------------- 合成 ----------------
def compose_gif():
    from PIL import Image
    frames = [Image.open(FRAME_DIR / ("f%02d.png" % i)).convert("RGB") for i in range(FRAMES)]
    big = [f.resize((GIF_W, GIF_H), Image.LANCZOS) for f in frames]
    big[0].save(OUT_GIF, save_all=True, append_images=big[1:], duration=FRAME_MS, loop=0, optimize=True)
    small = [f.resize((SMALL_W, SMALL_H), Image.LANCZOS) for f in frames]
    small[0].save(OUT_GIF_SMALL, save_all=True, append_images=small[1:], duration=FRAME_MS, loop=0, optimize=True)


def find_ffmpeg():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def compose_mp4():
    ff = find_ffmpeg()
    cmd = [ff, "-y", "-framerate", "24", "-i", str(FRAME_DIR / "f%02d.png"),
           "-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p",
           "-crf", "18", "-movflags", "+faststart", "-an", str(OUT_MP4)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    if not OUT_MP4.exists():
        return "ffmpeg failed rc=%s: %s" % (r.returncode, (r.stderr or "")[-600:])
    return "ok"


def contact_sheets():
    from PIL import Image
    idx = [0, 4, 8, 12, 16, 20]
    tw, th = 400, 300
    sheet = Image.new("RGB", (tw * 3 + 16, th * 2 + 8), (255, 255, 255))
    for k, i in enumerate(idx):
        im = Image.open(FRAME_DIR / ("f%02d.png" % i)).convert("RGB").resize((tw, th), Image.LANCZOS)
        sheet.paste(im, ((k % 3) * (tw + 8), (k // 3) * (th + 8)))
    sheet.save(PREVIEW / "anim_frames_6.png")

    idx = [0, 3, 6, 9, 12, 15, 18, 21]
    cw, chh, scale = 240, 250, 1.5
    crop_box = (290, 260, 290 + cw, 260 + chh)
    w2, h2 = int(cw * scale), int(chh * scale)
    sheet2 = Image.new("RGB", (w2 * 4 + 18, h2 * 2 + 6), (255, 255, 255))
    for k, i in enumerate(idx):
        im = Image.open(FRAME_DIR / ("f%02d.png" % i)).convert("RGB").crop(crop_box)
        im = im.resize((w2, h2), Image.LANCZOS)
        sheet2.paste(im, ((k % 4) * (w2 + 6), (k // 4) * (h2 + 6)))
    sheet2.save(PREVIEW / "anim_legs_8.png")

    idx = [0, 3, 6, 9]
    crop_box = (240, 380, 500, 480)
    cw, chh = crop_box[2] - crop_box[0], crop_box[3] - crop_box[1]
    scale = 2.2
    w2, h2 = int(cw * scale), int(chh * scale)
    sheet3 = Image.new("RGB", (w2 * 2 + 6, h2 * 2 + 6), (255, 255, 255))
    for k, i in enumerate(idx):
        im = Image.open(FRAME_DIR / ("f%02d.png" % i)).convert("RGB").crop(crop_box)
        im = im.resize((w2, h2), Image.LANCZOS)
        sheet3.paste(im, ((k % 2) * (w2 + 6), (k // 2) * (h2 + 6)))
    sheet3.save(PREVIEW / "anim_drivetrain_4.png")


def main():
    PREVIEW.mkdir(exist_ok=True)
    poses = render_frames()
    lines = check_frames(poses)
    compose_gif()
    mp4_msg = compose_mp4()
    contact_sheets()
    print("ANIM OK")
    for ln in lines:
        print("check:", ln)
    print("mp4:", mp4_msg, "->", OUT_MP4)
    print("gif:", OUT_GIF, OUT_GIF.stat().st_size if OUT_GIF.exists() else "-")
    print("gif small:", OUT_GIF_SMALL, OUT_GIF_SMALL.stat().st_size if OUT_GIF_SMALL.exists() else "-")


if __name__ == "__main__":
    main()
