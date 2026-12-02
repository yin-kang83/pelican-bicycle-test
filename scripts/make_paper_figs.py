# -*- coding: utf-8 -*-
"""生成论文插图：实验框架图、传动几何示意图、腿部合成图、车轮细节标注图。

用法：python make_paper_figs.py
输出：鹈鹕测试/论文/figures/*.png
"""
import math
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WS = Path(__file__).resolve().parent.parent
PAPER = WS / "论文"
FIG = PAPER / "figures"
PV = WS / "scripts" / "_v7_preview"
EV = WS / "迭代" / "自审" / "v7"

FONT_CN = "C:/Windows/Fonts/msyh.ttc"
FONT_CN_BD = "C:/Windows/Fonts/msyhbd.ttc"


def font(size, bold=False):
    return ImageFont.truetype(FONT_CN_BD if bold else FONT_CN, size)


def center_text(d, box, text, f, fill="#1f2a33"):
    x0, y0, x1, y1 = box
    lines = text.split("\n")
    hs = [d.textbbox((0, 0), ln, font=f)[3] for ln in lines]
    total = sum(h + 6 for h in hs) - 6
    y = y0 + (y1 - y0 - total) / 2
    for ln, h in zip(lines, hs):
        w = d.textbbox((0, 0), ln, font=f)[2]
        d.text((x0 + (x1 - x0 - w) / 2, y), ln, font=f, fill=fill)
        y += h + 6


def box(d, xy, text, f, fill="#eef4f8", outline="#2b6f8e", width=3, radius=14):
    d.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)
    center_text(d, xy, text, f)


def arrow(d, p0, p1, color="#2b6f8e", width=4, head=12):
    d.line([p0, p1], fill=color, width=width)
    ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    for s in (-math.pi / 7, math.pi / 7):
        d.line([p1, (p1[0] - head * math.cos(ang + s), p1[1] - head * math.sin(ang + s))],
               fill=color, width=width)


def fig_framework():
    W, H = 1720, 760
    im = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(im)
    f_title = font(34, bold=True)
    f_box = font(24)
    f_small = font(21)
    f_note = font(21)

    d.text((W / 2 - d.textbbox((0, 0), "图 1  鹈鹕测试实验框架：五步循环", font=f_title)[2] / 2, 22),
           "图 1  鹈鹕测试实验框架：五步循环", font=f_title, fill="#12354a")

    # 上行：生成管线
    d.text((40, 92), "生成管线（单一 SVG 源 → 多格式交付）", font=font(22, bold=True), fill="#1f6f4a")
    y0, h = 130, 120
    boxes = [
        (40, 230, "① v6 SVG 模板\n（既有资产）"),
        (300, 270, "② 参数化改写\n（形态 / 传动 / 标记）"),
        (600, 250, "③ 逐帧补丁\n（腿 IK、曲柄、轮、\n齿轮、链条、背景）"),
        (880, 240, "④ Edge 无头渲染\n（确定性、逐帧 PNG）"),
        (1150, 260, "⑤ 多格式合成\n（GIF / MP4 / SMIL）"),
    ]
    xs = []
    for i, (x, w, text) in enumerate(boxes):
        box(d, (x, y0, x + w, y0 + h), text, f_box)
        xs.append((x, x + w))
    for i in range(len(xs) - 1):
        arrow(d, (xs[i][1] + 8, y0 + h / 2), (xs[i + 1][0] - 8, y0 + h / 2))

    d.text((40, 280), "交付矩阵：静态 SVG/PNG ｜ 24 帧 GIF（640/400）｜ 1 s MP4 ｜ 60 s MP4 ｜ SMIL ｜ 构建脚本 ｜ 自审证据",
           font=f_note, fill="#4a5b66")

    # 下行：实验方法五步
    d.line([(40, 360), (1680, 360)], fill="#c9d6de", width=3)
    d.text((40, 380), "实验方法（本文命题：如何更好地做鹈鹕测试）", font=font(22, bold=True), fill="#1f6f4a")
    y1, h1 = 430, 150
    steps = [
        (40, 260, "S1 定义“对”\n验收标准 →\n可判定命题"),
        (330, 260, "S2 约束建模\n解剖 / 机械 / 视觉\n→ 方程与参数"),
        (620, 260, "S3 参数化生成\n单模板 + 可替换块\n+ 参数表"),
        (910, 260, "S4 可验证性\n像素级 / 参数级\n/ 语义级"),
        (1200, 260, "S5 迭代协议\n问题 → 证据 →\n修正 → 回归"),
    ]
    xs2 = []
    for x, w, text in steps:
        box(d, (x, y1, x + w, y1 + h1), text, font(23), fill="#fdf3e7", outline="#b06a2c")
        xs2.append((x, x + w))
    for i in range(len(xs2) - 1):
        arrow(d, (xs2[i][1] + 8, y1 + h1 / 2), (xs2[i + 1][0] - 8, y1 + h1 / 2), color="#b06a2c")
    d.text((40, 610), "循环：每一轮迭代都留下“问题证据 + 修正 + 回归验证 + 取舍记录”，形成可审计的实验档案。",
           font=f_note, fill="#4a5b66")
    d.text((40, 650), "硬件/环境：Windows 11 · Edge headless 156 · Python 3.12 + Pillow · imageio-ffmpeg 9.0.2 · 无需 GPU",
           font=f_small, fill="#6a7a85")
    im.save(FIG / "fig1_framework.png")
    print("fig1 saved", im.size)


# ---------------- 传动几何示意图 ----------------
def fig_drivetrain_geometry():
    W, H = 1760, 820
    im = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(im)
    f_t = font(30, bold=True)
    f = font(22)
    f_b = font(22, bold=True)

    d.text((40, 18), "传动系统几何与速度闭环", font=f_t, fill="#12354a")

    # 世界坐标 → 画布
    sx, sy = 4.2, 4.2
    ox, oy = 60, 120

    def P(x, y):
        return (ox + (x - 240) * sx, oy + (y - 390) * sy)

    c1 = (430, 432)
    c2 = (272, 432)
    R1, R2 = 29.5, 19.7

    for (cx, cy, R) in ((c1[0], c1[1], R1), (c2[0], c2[1], R2)):
        bb = [P(cx - R, cy - R)[0], P(cx - R, cy - R)[1],
              P(cx + R, cy + R)[0], P(cx + R, cy + R)[1]]
        d.ellipse(bb, outline="#1b2a31", width=5)
        d.ellipse([bb[0] + 12, bb[1] + 12, bb[2] - 12, bb[3] - 12], outline="#6a7a85", width=2)
        d.ellipse([P(cx, cy)[0] - 5, P(cx, cy)[1] - 5, P(cx, cy)[0] + 5, P(cx, cy)[1] + 5], fill="#111")

    # 链条公切线
    d_line = 158.0
    beta = math.asin((R1 - R2) / d_line)
    sb, cb = math.sin(beta), math.cos(beta)
    for sgn in (-1, 1):
        p1 = (c1[0] + R1 * sb, c1[1] + sgn * R1 * cb)
        p2 = (c2[0] + R2 * sb, c2[1] + sgn * R2 * cb)
        d.line([P(*p1), P(*p2)], fill="#111", width=6)
    # 前齿轮右侧包角
    front_arc = []
    for k in range(25):
        ang = math.radians(90) - math.pi * k / 24
        front_arc.append(P(c1[0] + R1 * math.cos(ang), c1[1] + R1 * math.sin(ang)))
    d.line(front_arc, fill="#111", width=6, joint="curve")
    # 后齿轮左侧包角
    rear_arc = []
    for k in range(25):
        ang = math.radians(90) + math.pi * k / 24
        rear_arc.append(P(c2[0] + R2 * math.cos(ang + math.pi), c2[1] + R2 * math.sin(ang + math.pi)))
    d.line(rear_arc, fill="#111", width=6, joint="curve")

    # 轴距标注
    a0 = P(c2[0], 468)
    a1 = P(c1[0], 468)
    d.line([a0, a1], fill="#8a4a1f", width=2)
    for pt in (a0, a1):
        d.line([(pt[0], pt[1] - 8), (pt[0], pt[1] + 8)], fill="#8a4a1f", width=2)
    d.text(((a0[0] + a1[0]) / 2 - 70, a0[1] + 10), "轴距 d=158", font=f, fill="#8a4a1f")

    # 标注（用 R1/R2 避免字体缺字）
    d.text((P(c1[0], c1[1] - R1)[0] - 30, P(c1[0], c1[1] - R1)[1] - 62), "牙盘 R1=29.5", font=f_b, fill="#12354a")
    d.text((P(c2[0], c2[1] - R2)[0] - 130, P(c2[0], c2[1] - R2)[1] - 55), "飞轮 R2=19.7", font=f_b, fill="#12354a")
    d.text((P(c1[0] + 48, c1[1])[0] + 6, P(c1[0] + 48, c1[1])[1] - 16), "", font=f, fill="#2b6f8e")
    d.text((P(350, 432)[0] - 30, P(350, 432)[1] + 34), "链条", font=f, fill="#111")

    # 右侧方程面板
    px0, py0, px1, py1 = 1090, 140, 1710, 730
    d.rounded_rectangle([px0, py0, px1, py1], radius=18, fill="#f4f8fa", outline="#2b6f8e", width=3)
    d.text((px0 + 30, py0 + 18), "速度闭环方程", font=font(26, bold=True), fill="#12354a")
    eqs = ["传动比 g = R1/R2 ≈ 1.50",
           "",
           "ω牙盘 = ω曲柄          （同轴）",
           "v链 = ω牙盘·R1 = ω飞轮·R2",
           "ω飞轮 = ω轮            （同轴）",
           "v地 = ω轮·R轮 = v背景",
           "",
           "24 帧短版：",
           "  ω曲柄 = 15°/帧 → 牙盘缘 7.72 px/帧",
           "  → 取 v链 = 7.6 px/帧（19 个链节周期）",
           "  → ω飞轮 = ω轮 = 22.5°/帧",
           "  → v地 ≈ 33.77 px/帧；v背景 = 33.33 px/帧",
           "",
           "60 s 版：",
           "  ω曲柄 = 11.25°/帧 → 牙盘缘 5.79 px/帧",
           "  → 取 v链 = 5.8 px/帧（58 个链节周期）",
           "  → ω飞轮 = ω轮 = 16.875°/帧",
           "  → v地 ≈ 25.33 px/帧；v背景 = 25.00 px/帧"]
    yy = py0 + 66
    for e in eqs:
        d.text((px0 + 34, yy), e, font=font(19), fill="#1f2a33")
        yy += 32
    im.save(FIG / "fig5_drivetrain_geometry.png")
    print("fig5 saved", im.size)


# ---------------- 腿部合成图 ----------------
def ensure_crops():
    """缺预览图时从静态 PNG 现算（干净 clone / 单独运行本脚本时可用）。"""
    static = WS / "pelican-on-bicycle-v7-seaside-final.png"
    if not static.exists():
        raise FileNotFoundError("缺少静态图：%s（请先运行 scripts/build_v7.py）" % static)
    im = Image.open(static).convert("RGB")
    PV.mkdir(parents=True, exist_ok=True)
    jobs = [
        ("static_wheels_2x.png", (180, 330, 700, 540), 2),
        ("static_drivetrain_3x.png", (240, 380, 500, 480), 3),
        ("near_layer_2x.png", (0, 530, 800, 600), 2),
        ("crop_legs_300pct.png", (300, 270, 530, 510), 3),
    ]
    for name, box, scale in jobs:
        out = PV / name
        if not out.exists():
            c = im.crop(box)
            c.resize((c.width * scale, c.height * scale), Image.LANCZOS).save(out)


def pick(name):
    """优先用工作预览，其次用随仓库提交的自审证据（干净 clone 可用）。"""
    for base in (PV, EV):
        p2 = base / name
        if p2.exists():
            return p2
    raise FileNotFoundError("缺少 %s：请先运行 build_v7.py / build_v7_anim.py / build_v7_60s.py" % name)


def fig_legs():
    left = Image.open(pick("crop_legs_300pct.png")).convert("RGB")
    right = Image.open(pick("anim_legs_8.png")).convert("RGB")
    h = 560
    lw = int(left.width * h / left.height)
    rw = int(right.width * h / right.height)
    left = left.resize((lw, h), Image.LANCZOS)
    right = right.resize((rw, h), Image.LANCZOS)
    gap = 26
    W = lw + rw + gap
    H = h + 84
    im = Image.new("RGB", (W, H), "#ffffff")
    im.paste(left, (0, 0))
    im.paste(right, (lw + gap, 0))
    d = ImageDraw.Draw(im)
    f = font(24)
    t1 = "a) 静态腿脚（300% 放大）"
    t2 = "b) 24 帧腿部姿态（每 3 帧抽样；两段腿 + 踝 + 蹼足）"
    w1 = d.textbbox((0, 0), t1, font=f)[2]
    w2 = d.textbbox((0, 0), t2, font=f)[2]
    d.text((lw / 2 - w1 / 2, h + 18), t1, font=f, fill="#1f2a33")
    d.text((lw + gap + rw / 2 - w2 / 2, h + 18), t2, font=f, fill="#1f2a33")
    im.save(FIG / "fig3_legs.png")
    print("fig3 saved", im.size)


# ---------------- 车轮细节标注 ----------------
def fig_wheels():
    base = Image.open(pick("static_wheels_2x.png")).convert("RGB")
    W, H = base.width + 20, base.height + 200
    im = Image.new("RGB", (W, H), "#ffffff")
    im.paste(base, (10, 110))
    d = ImageDraw.Draw(im)
    f = font(23)
    fb = font(24, bold=True)

    def arrow_label(text, text_xy, tip, color="#8a4a1f"):
        d.text(text_xy, text, font=f, fill=color)
        # 简单折线箭头
        tx, ty = text_xy[0] + 6, text_xy[1] + 30
        d.line([(tx, ty), (tx, tip[1] - 14), (tip[0], tip[1] - 14), tip], fill=color, width=3)
        d.ellipse([tip[0] - 6, tip[1] - 6, tip[0] + 6, tip[1] + 6], outline=color, width=3)

    # 后轮辐条-轮圈接触点：世界 (272,350) → 裁剪2x (184,40) → 画布 (194,150)
    arrow_label("辐条延长至轮圈内缘 R=82（与轮胎接触，不再悬空）",
                (20, 20), (194, 152))
    # 后轮对置标记（下）：世界 (272,508) → (184,356) → 画布 (194,466)
    arrow_label("车轮 180° 对置标记（气门/反光片）：转动可辨 + 图案 180° 对称",
                (20, H - 66), (194, H - 66 - 10))
    # 前轮接触点：世界 (578,350) → (796,40) → 画布 (806,150)
    d.ellipse([806 - 8, 150 - 8, 806 + 8, 150 + 8], outline="#2b6f8e", width=3)
    d.text((640, 78), "（前轮同理）", font=f, fill="#2b6f8e")
    im.save(FIG / "fig4_wheels.png")
    print("fig4 saved", im.size)


def copy_others():
    pairs = [("compare_v6_left_v7_right.png", "fig2_compare.png"),
             ("anim_drivetrain_4.png", "fig6_drivetrain_frames.png"),
             ("v7_60s_strip.png", "fig7_60s_strip.png")]
    for src_name, dst_name in pairs:
        shutil.copyfile(pick(src_name), FIG / dst_name)
    print("copied fig2/fig6/fig7")


# ---------------- 参考系与视差分层示意图 ----------------
def fig_parallax():
    W, H = 1720, 820
    im = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(im)
    f_t = font(30, bold=True)
    f = font(22)
    fb = font(24, bold=True)
    fs = font(20)

    d.text((40, 16), "参考系选择与视差分层（相机随单车固定）", font=f_t, fill="#12354a")

    # 相机参考系说明
    d.rounded_rectangle([40, 66, 1680, 132], radius=14, fill="#eef4f8", outline="#2b6f8e", width=3)
    d.text((60, 78), "相机参考系：相机与单车同速（v_camera = v_bike），单车+鹈鹕固定在画面中心；"
                     "世界坐标下各层相对运动为 v_screen = v_world − v_camera。", font=f, fill="#12354a")

    layers = [
        ("远景 L0", "云 / 海鸥（1/3× 视差；海鸥独立起伏 ±2.5px）", "≤ 1/3×", 0.30, "#dbe9f2", "#6f8fa3"),
        ("中景 L1", "海面 / 椰树 / 帆船（1× 地面速度；帆船随浪 ±1.2px）", "1×", 0.55, "#cfe6f2", "#2b6f8e"),
        ("主体 L2", "单车 + 鹈鹕（参考系，0×；腿 IK / 传动 / 轮在主体内运动）", "0×", 0.0, "#f6f1e6", "#8a4a1f"),
        ("近景 L3", "前景草叶 / 卵石（2× 地面速度，绘制在主体之前）", "2×", 1.0, "#e4efdd", "#1f6f4a"),
    ]
    x0, x1 = 60, 1660
    y = 160
    bh = 120
    for name, desc, ratio, speed, fill, outline in layers:
        d.rounded_rectangle([x0, y, x1, y + bh], radius=14, fill=fill, outline=outline, width=3)
        d.text((x0 + 26, y + 18), name, font=font(26, bold=True), fill="#12354a")
        d.text((x0 + 190, y + 24), desc, font=f, fill="#1f2a33")
        # 层内速度箭头
        ax0 = x0 + 190
        ax1 = ax0 + 60 + int(520 * speed)
        ay = y + 86
        if speed > 0:
            d.line([(ax0, ay), (ax1, ay)], fill=outline, width=8)
            d.polygon([(ax1, ay - 10), (ax1 + 20, ay), (ax1, ay + 10)], fill=outline)
        else:
            d.line([(ax0, ay), (ax0 + 120, ay)], fill=outline, width=8)
            d.text((ax0 + 132, ay - 14), "（静止：相机跟随）", font=fs, fill=outline)
        d.text((x1 - 250, y + 18), "相对速度 " + ratio, font=fb, fill=outline)
        y += bh + 16

    # 右侧/底部：z-order 与循环约束
    d.text((60, 730), "层序（由远到近，绘制顺序）：L0 → L1 → L2 → L3；近景层画在主体之上，产生“从镜头前掠过”的深度感。",
           font=f, fill="#1f2a33")
    d.text((60, 766), "循环约束：每层每循环位移必须是其图块周期的整数倍（800 / 2400px）→ 视差倍率被量化为 0、1/3、1、2×；"
                      "短循环（800px/圈）无法容纳 1/3×，故远景静止。", font=fs, fill="#4a5b66")
    im.save(FIG / "fig8_parallax.png")
    print("fig8 saved", im.size)


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    ensure_crops()
    fig_framework()
    fig_drivetrain_geometry()
    fig_legs()
    fig_wheels()
    fig_parallax()
    copy_others()


if __name__ == "__main__":
    main()
