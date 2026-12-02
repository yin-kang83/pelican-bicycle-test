# -*- coding: utf-8 -*-
"""v7 静态版构建：以 v6-final SVG 为模板，重绘鹈鹕全身形态 + 两段腿/踝/四趾蹼足。

用法：
    python build_v7.py

产物：
    鹈鹕测试/pelican-on-bicycle-v7-seaside-final.svg    v7 静态源
    鹈鹕测试/pelican-on-bicycle-v7-seaside-final.png    800x600 渲染图
    scripts/_v7_preview/                                局部放大图 + v6/v7 对比 + diff 报告

仿生修正点：
  * 保留 v6 的体形/帽子/握把（用户认可的部分），做“形态校正”而非重画：
  * 喙缩短到约体长 50%（v6 为 70%），保留喉囊与喙尖钩；
  * 折叠翼增加白鹈鹕特征的黑色初级飞羽；
  * 腿后置：股骨藏在体内（不可见）、膝盖前伸、可见腿=胫跗骨+跗跖骨；
    腿为锥形带描边，腿根有羽毛领口；踝关节向后弯；
  * 四趾全蹼足：3 前趾 + 1 后趾 + 连片蹼，脚掌压在踏板上、脚趾扣前沿。
  * 受车架/曲柄尺寸约束，可见腿仍偏长（交接文档已注明），记录为构图妥协；
    腿总长逐帧固定，不做拉伸。
"""
import math
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

SCRIPT_DIR = Path(__file__).resolve().parent
WS = SCRIPT_DIR.parent
TEMPLATE = WS / "pelican-on-bicycle-v6-seaside-final.svg"
V6_PNG = WS / "pelican-on-bicycle-v6-seaside-final.png"
OUT_SVG = WS / "pelican-on-bicycle-v7-seaside-final.svg"
OUT_PNG = WS / "pelican-on-bicycle-v7-seaside-final.png"
PREVIEW = SCRIPT_DIR / "_v7_preview"

EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]

# ---- 自行车关键几何（与 v6 完全一致，不改） ----
BB = (430.0, 432.0)
CRANK_R = 52.0
STATIC_CRANK_DEG = 40.0          # 近侧脚踏在前下方（+40°），远侧在后上方
PEDAL_W, PEDAL_H = 38.0, 10.0

# ---- 传动几何（运动学自洽用） ----
# 链线半径：牙盘 R1=29.5、飞轮 R2=19.7 → 传动比 1.5。
# 自洽关系（两套动画统一）：
#   牙盘随曲柄 1:1；链条线速度 = 牙盘缘速度 = 飞轮缘速度；
#   飞轮与车轮同轴同速；车轮滚动线速度 = 背景滚动速度。
CHAINRING_R = 29.5
FLYWHEEL_R = 19.7

# ---- 鹈鹕腿参数（腿后置：股骨头在身体后部，股骨前伸藏在体内） ----
FEMUR_L = 46.0
TIBIA_L = 120.0
TARSUS_L = 70.0
HIP_NEAR = (348.0, 284.0)
HIP_FAR = (360.0, 282.0)
KNEE_DEFAULT_NEAR = (392.0, 302.0)
KNEE_DEFAULT_FAR = (400.0, 300.0)

# ---- 身体轮廓（v6 的椭圆体形；同时作为膝部隐藏区域判定多边形） ----
BODY_CX, BODY_CY, BODY_RX, BODY_RY, BODY_ROT = 372.0, 248.0, 84.0, 62.0, -10.0


def _ellipse_poly(n=72):
    a = math.radians(BODY_ROT)
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x, y = BODY_RX * math.cos(t), BODY_RY * math.sin(t)
        pts.append((BODY_CX + x * math.cos(a) - y * math.sin(a),
                    BODY_CY + x * math.sin(a) + y * math.cos(a)))
    return pts


BODY_POLY = _ellipse_poly()


def point_in_poly(p, poly):
    x, y = p
    inside = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi) + xi):
            inside = not inside
        j = i
    return inside


def pedal_center(angle_deg):
    a = math.radians(angle_deg)
    return (BB[0] + CRANK_R * math.cos(a), BB[1] + CRANK_R * math.sin(a))


def chain_path_d():
    """闭合链条路径：牙盘（R1）与飞轮（R2）的上下公切线 + 两段包角圆弧。"""
    c1 = (430.0, 432.0)
    c2 = (272.0, 432.0)
    r1, r2 = CHAINRING_R, FLYWHEEL_R
    d = c1[0] - c2[0]
    beta = math.asin((r1 - r2) / d)
    sb, cb = math.sin(beta), math.cos(beta)
    front_top = (c1[0] + r1 * sb, c1[1] - r1 * cb)
    rear_top = (c2[0] + r2 * sb, c2[1] - r2 * cb)
    front_bot = (c1[0] + r1 * sb, c1[1] + r1 * cb)
    rear_bot = (c2[0] + r2 * sb, c2[1] + r2 * cb)
    return ("M %.2f %.2f L %.2f %.2f A %.2f %.2f 0 0 1 %.2f %.2f "
            "L %.2f %.2f A %.2f %.2f 0 0 1 %.2f %.2f"
            % (rear_top[0], rear_top[1], front_top[0], front_top[1],
               r1, r1, front_bot[0], front_bot[1],
               rear_bot[0], rear_bot[1], r2, r2, rear_top[0], rear_top[1]))


def foot_joint(pedal):
    return (pedal[0] - 8.0, pedal[1] - 7.5)


def ik2(K, F, L1, L2, bend):
    dx, dy = F[0] - K[0], F[1] - K[1]
    d = math.hypot(dx, dy)
    d = max(min(d, L1 + L2 - 1e-6), abs(L1 - L2) + 1e-6)
    a = (d * d + L1 * L1 - L2 * L2) / (2.0 * d)
    h = math.sqrt(max(0.0, L1 * L1 - a * a))
    ux, uy = dx / d, dy / d
    px, py = -uy, ux
    base = (K[0] + a * ux, K[1] + a * uy)
    s = 1.0 if bend == "back" else -1.0
    return (base[0] + s * h * px, base[1] + s * h * py)


def solve_leg(H, F, knee_default, prev=None):
    best = None
    best_cost = 1e9
    for deg in range(-40, 111, 2):
        th = math.radians(deg)
        K = (H[0] + FEMUR_L * math.cos(th), H[1] + FEMUR_L * math.sin(th))
        if not point_in_poly(K, BODY_POLY):
            continue
        d = math.hypot(F[0] - K[0], F[1] - K[1])
        if d > TIBIA_L + TARSUS_L - 0.5 or d < abs(TIBIA_L - TARSUS_L) + 0.5:
            continue
        ext = d / (TIBIA_L + TARSUS_L)
        for bend in ("back", "front"):
            A = ik2(K, F, TIBIA_L, TARSUS_L, bend)
            cost = 0.0
            above = F[1] - A[1]
            if above < 8:
                cost += (8 - above) * (0.3 + 2.4 * ext)
            else:
                cost += max(0.0, above - 60) * 0.25
            if A[0] > F[0] - 2:
                cost += (A[0] - (F[0] - 2)) * 1.2
            cost += 0.035 * math.hypot(K[0] - knee_default[0], K[1] - knee_default[1])
            ua = math.degrees(math.atan2(A[1] - K[1], A[0] - K[0]))
            if ua < 55:
                cost += (55 - ua) * 0.55
            if ua > 110:
                cost += (ua - 110) * 0.55
            la = math.degrees(math.atan2(F[1] - A[1], F[0] - A[0]))
            if la < -30:
                cost += (-30 - la) * 0.5
            if la > 55:
                cost += (la - 55) * 0.5
            if point_in_poly(A, BODY_POLY):
                cost += 60.0
            if A[0] < H[0] - 100:
                cost += (H[0] - 100 - A[0]) * 0.5
            if A[0] > F[0] + 45:
                cost += (A[0] - F[0] - 45) * 0.5
            if prev is not None:
                Kp, Ap = prev
                cost += 0.06 * math.hypot(K[0] - Kp[0], K[1] - Kp[1])
                cost += 0.06 * math.hypot(A[0] - Ap[0], A[1] - Ap[1])
            if cost < best_cost:
                best_cost = cost
                best = (K, A, deg, bend, cost)
    if best is None:
        raise RuntimeError("leg IK infeasible H=%s F=%s" % (H, F))
    return best


def seg_poly_exit(P, Q, poly):
    """线段 P->Q 与多边形边界的交点（取离 P 最近的一个），返回 (点, 边方向角度)。"""
    best = None
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        r = (Q[0] - P[0], Q[1] - P[1])
        s = (b[0] - a[0], b[1] - a[1])
        den = r[0] * s[1] - r[1] * s[0]
        if abs(den) < 1e-9:
            continue
        t = ((a[0] - P[0]) * s[1] - (a[1] - P[1]) * s[0]) / den
        u = ((a[0] - P[0]) * r[1] - (a[1] - P[1]) * r[0]) / den
        if 0 <= t <= 1 and 0 <= u <= 1:
            if best is None or t < best[0]:
                p = (P[0] + t * r[0], P[1] + t * r[1])
                ang = math.degrees(math.atan2(s[1], s[0]))
                best = (p, ang)
    return best


# ---------------- SVG 片段生成 ----------------
def tapered_limb(P, Q, wP, wQ, fill, stroke, sw=1.6):
    dx, dy = Q[0] - P[0], Q[1] - P[1]
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    px, py = -uy, ux
    pts = [(P[0] + px * wP, P[1] + py * wP), (Q[0] + px * wQ, Q[1] + py * wQ),
           (Q[0] - px * wQ, Q[1] - py * wQ), (P[0] - px * wP, P[1] - py * wP)]
    d = "M " + " L ".join("%.2f %.2f" % pt for pt in pts) + " Z"
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round"/>'


def foot_svg(F, near=True):
    if near:
        c_fill, c_stroke, c_web, c_toe = "#e0a24a", "#a06f24", "#eebf72", "#d89a44"
    else:
        c_fill, c_stroke, c_web, c_toe = "#c08a45", "#7c5520", "#cfa055", "#b47f40"
    x, y = F
    web = (f'<path d="M 2 2 L 19 -12 L 32 -3 L 24 10 L 2 6 Z" fill="{c_web}" '
           f'fill-opacity="0.92" stroke="{c_stroke}" stroke-width="1.3" stroke-linejoin="round"/>')
    hallux = (f'<path d="M -1 3 L -12 7" stroke="{c_stroke}" stroke-width="5.6" stroke-linecap="round" fill="none"/>'
              f'<path d="M -1 3 L -12 7" stroke="{c_fill}" stroke-width="3.8" stroke-linecap="round" fill="none"/>')
    # 三根前趾：短粗、末端圆，略超出蹼缘（读作蹼足而不是手指）
    toes = []
    for tip in ((20, -11), (31, -3), (23, 9)):
        toes.append(f'<path d="M 2 1 L {tip[0]} {tip[1]}" stroke="{c_toe}" stroke-width="5.4" '
                    f'stroke-linecap="round" fill="none"/>')
        toes.append(f'<circle cx="{tip[0]}" cy="{tip[1]}" r="2.7" fill="{c_toe}"/>')
    return (f'<g id="foot-{"near" if near else "far"}" transform="translate({x:.2f} {y:.2f}) rotate(-6)" '
            f'opacity="{0.98 if near else 0.9}">{web}{hallux}{"".join(toes)}'
            f'<ellipse cx="1" cy="1" rx="8" ry="5.8" fill="{c_fill}" stroke="{c_stroke}" stroke-width="1.5"/>'
            f'</g>')


def ankle_svg(A, near=True):
    fill = "#b77f2a" if near else "#8f6122"
    r = 6.6 if near else 5.4
    return (f'<circle cx="{A[0]:.1f}" cy="{A[1]:.1f}" r="{r}" fill="{fill}"/>'
            f'<circle cx="{A[0] - 1.6:.1f}" cy="{A[1] - 1.8:.1f}" r="{r * 0.32:.1f}" '
            f'fill="#e8b15f" opacity="0.7"/>')


def cuff_svg(E, edge_angle, near=True):
    """腿根羽毛领口：盖住身体轮廓与腿的交线，读作羽毛过渡。"""
    fill = "#fbfbf6"
    return (f'<g transform="translate({E[0]:.1f} {E[1]:.1f}) rotate({edge_angle:.1f})">'
            f'<ellipse cx="0" cy="0" rx="11" ry="6.5" fill="{fill}" stroke="#c9c8bd" stroke-width="1.4"/>'
            f'<path d="M -8 2 q 3 5 8 4 q 5 1 8 -4" stroke="#cfcec3" stroke-width="1.2" fill="none" opacity="0.9"/>'
            f'</g>')


def pelican_body_svg(cuffs_svg=""):
    return f'''<g id="pelican-body" transform="translate(0 0.00)">
    <!-- 尾：短圆（白鹈鹕） -->
    <path d="M292 254 q -34 -2 -46 16 q 26 12 50 -2 z" fill="#f4f3ec" stroke="#c9c8bd" stroke-width="2.5"/>
    <!-- 身体（v6 体型） -->
    <ellipse cx="372" cy="248" rx="84" ry="62" fill="url(#body3)" stroke="#c9c8bd" stroke-width="3" transform="rotate(-10 372 248)"/>
    <!-- 折叠翼（v6 基础 + 白鹈鹕黑色初级飞羽：从翼尖向后扇形铺到尾部） -->
    <path d="M338 218 q 66 -10 104 30 q -26 34 -70 30 q -40 -6 -34 -60 z"
          fill="#e8e7de" stroke="#bdbcb0" stroke-width="2.2"/>
    <path d="M344 254 q 34 -20 70 0 q -20 34 -56 30 q -16 -6 -14 -30 z"
          fill="#dbdacf" stroke="#bdbcb0" stroke-width="1.6"/>
    <g stroke="#b9b8ab" stroke-width="1.6" fill="none">
      <path d="M352 236 q 30 8 56 22"/>
      <path d="M356 254 q 26 8 48 20"/>
      <path d="M362 272 q 22 6 40 16"/>
    </g>
    <g opacity="0.96">
      <!-- 黑色初级飞羽：一片带 3 个羽尖的楔形，从翼尖铺向尾部 -->
      <path d="M 366 258
               C 354 260 342 266 330 273
               L 320 277 L 328 281 L 318 287 L 330 291 L 324 297
               C 338 293 350 286 358 278
               C 364 272 368 264 366 258 Z"
            fill="#3a4145" stroke="#262c30" stroke-width="1"/>
      <path d="M 352 264 C 342 269 334 274 328 279" stroke="#4a5358" stroke-width="1.1" fill="none" opacity="0.8"/>
      <path d="M 354 272 C 344 277 336 282 330 287" stroke="#4a5358" stroke-width="1.1" fill="none" opacity="0.8"/>
    </g>
    <!-- 颈（v6 S 形粗颈） -->
    <path d="M420 212 q 10 -52 46 -72 q 26 -14 42 2 q -30 12 -36 44 q -6 34 -22 46 q -18 10 -30 -20 z"
          fill="#fbfbf6" stroke="#c9c8bd" stroke-width="2.6"/>
    <!-- 头 -->
    <circle cx="492" cy="132" r="30" fill="#fbfbf6" stroke="#c9c8bd" stroke-width="2.6"/>
    <!-- 喙：缩短到约体长 50%，保留喉囊与喙尖钩 -->
    <path d="M516 128 C 548 128 580 134 600 141 C 605 142 605 148 600 149 C 576 145 546 143 517 146 Z"
          fill="#f5a623" stroke="#c07c0f" stroke-width="2"/>
    <path d="M596 140 C 604 141 607 147 602 150 C 600 146 597 144 594 143 Z"
          fill="#c07c0f" stroke="#c07c0f" stroke-width="0.5"/>
    <path d="M534 134 C 552 136 572 139 588 143" stroke="#e9a03a" stroke-width="1.2" fill="none" opacity="0.8"/>
    <path d="M516 146 C 518 168 540 186 568 186 C 586 186 598 178 599 164 C 600 155 594 150 588 150 C 562 154 534 152 516 146 Z"
          fill="#f7b955" stroke="#c07c0f" stroke-width="2"/>
    <path d="M530 158 C 542 176 564 180 582 173" stroke="#efd9a8" stroke-width="3" fill="none" opacity="0.85"/>
    <path d="M517 146 C 548 148 576 146 594 143" stroke="#c07c0f" stroke-width="1.3" fill="none" opacity="0.6"/>
    <!-- 眼 -->
    <circle cx="505" cy="126" r="6.2" fill="#f4c542" stroke="#2b2b2b" stroke-width="2"/>
    <circle cx="506" cy="126" r="2.7" fill="#2b2b2b"/>
    <!-- 骑行帽（v6 造型） -->
    <g id="cycling-cap">
      <path d="M460 124 q 2 -36 34 -40 q 34 -4 36 32 q -36 -10 -70 8 z"
            fill="#b3452f" stroke="#8a2f20" stroke-width="2.5"/>
      <path d="M476 110 q 16 -14 38 -11" stroke="#f4f1e8" stroke-width="3" fill="none" opacity="0.9"/>
      <path d="M470 119 q 18 -13 40 -10" stroke="#f4f1e8" stroke-width="3" fill="none" opacity="0.65"/>
      <path d="M518 118 q 28 -2 42 7 q 2 7 -7 9 q -19 2 -37 -5 z"
            fill="#7f2a1c" stroke="#64200f" stroke-width="2"/>
      <path d="M502 126 q 4 18 16 24" stroke="#64200f" stroke-width="2.6" fill="none"/>
    </g>
    {cuffs_svg}
  </g>'''


def static_legs():
    near_pedal = pedal_center(STATIC_CRANK_DEG)
    far_pedal = pedal_center(STATIC_CRANK_DEG + 180.0)
    F_near = foot_joint(near_pedal)
    F_far = foot_joint(far_pedal)

    Kn, An, degn, bendn, costn = solve_leg(HIP_NEAR, F_near, KNEE_DEFAULT_NEAR)
    Kf, Af, degf, bendf, costf = solve_leg(HIP_FAR, F_far, KNEE_DEFAULT_FAR)

    out_near = seg_poly_exit(Kn, An, BODY_POLY)
    out_far = seg_poly_exit(Kf, Af, BODY_POLY)
    cuffs = ""
    # 近侧腿根被坐垫盖住，不需要领口；远侧加小羽领
    if out_far:
        cuffs += cuff_svg(out_far[0], out_far[1], near=False)

    far_tibia = ('<!--V7FAR_START-->\n  <g id="leg-far">'
                 f'{tapered_limb(Kf, Af, 6.0, 4.6, "#c08a45", "#7c5520", 1.4)}</g>\n  <!--V7FAR_END-->')
    far_lower = (f'<!--V7FARLOW_START-->\n  <g id="leg-far-lower">{ankle_svg(Af, near=False)}'
                 f'{tapered_limb(Af, F_far, 4.6, 3.8, "#b47f40", "#7c5520", 1.3)}'
                 f'{foot_svg(F_far, near=False)}</g>\n  <!--V7FARLOW_END-->')
    near_leg = ('<!--V7NEAR_START-->\n  <g id="leg-near">' + ankle_svg(An, near=True) +
                tapered_limb(Kn, An, 7.4, 5.6, "#e0a24a", "#a06f24", 1.7) +
                tapered_limb(An, F_near, 5.6, 4.8, "#d89a44", "#a06f24", 1.6) +
                foot_svg(F_near, near=True) + '</g>\n  <!--V7NEAR_END-->')

    geo = {"near_pedal": near_pedal, "far_pedal": far_pedal, "F_near": F_near, "F_far": F_far,
           "Kn": Kn, "An": An, "Kf": Kf, "Af": Af, "out_near": out_near, "out_far": out_far,
           "diagnostics": {"near": (degn, bendn, round(costn, 2)),
                           "far": (degf, bendf, round(costf, 2))}}
    return far_tibia, far_lower, near_leg, cuffs, geo


def wheel_fish_svg(angle_deg=-140.0):
    """蓝色大肥鱼（品牌吉祥物）绕前轮做圆周滚动。

    #wheel-fish 组绕轮心 rotate(β)；子组 translate(轮心+70,0) rotate(90)
    使鱼头沿顺时针切线方向（车轮向前滚动方向）。动画帧里 β = -140 + 轮子转角。
    """
    return f'''<g id="wheel-fish" transform="rotate({angle_deg:.2f} 578 432)">
    <g transform="translate(648 432) rotate(90)">
      <g stroke="#3d9bd4" stroke-width="2.4" fill="none" opacity="0.5" stroke-linecap="round">
        <path d="M -30 -7 A 23 23 0 0 1 -30 7"/>
        <path d="M -37 -11 A 32 32 0 0 1 -37 11" opacity="0.55"/>
      </g>
      <path d="M -14 0 L -27 -10 L -27 10 Z" fill="#3d9bd4" stroke="#2a7fb5" stroke-width="1.5" stroke-linejoin="round"/>
      <ellipse cx="0" cy="0" rx="16" ry="9.6" fill="#3d9bd4" stroke="#2a7fb5" stroke-width="1.5"/>
      <path d="M -2 -9 L 2 -15.5 L 8 -8 Z" fill="#2a7fb5" stroke="#2a7fb5" stroke-width="1"/>
      <circle cx="8.4" cy="-2.8" r="2.9" fill="#ffffff"/>
      <circle cx="9.2" cy="-2.8" r="1.35" fill="#173a4d"/>
      <path d="M 15 2.4 q -2.8 3.6 -6.6 2.7" stroke="#173a4d" stroke-width="1.4" fill="none" stroke-linecap="round"/>
      <path d="M 2 -5 q 2 4.8 0 9.4" stroke="#2a7fb5" stroke-width="1.2" fill="none" opacity="0.8"/>
    </g>
  </g>'''


def foreground_layer_svg():
    """近景层（视差 2×，画在单车/鹈鹕之前）：前景草叶 + 卵石，图块 800px 周期。

    近景层在动画里以地面 2 倍速度掠过（-1600px/短循环、-4800px/60s 循环），
    图块 800px 周期保证循环无缝。
    """
    tile = '''    <g stroke="#4f8f63" stroke-width="4" stroke-linecap="round" fill="none">
      <path d="M24 600 q 6 -22 16 -30"/>
      <path d="M38 600 q 8 -18 22 -24"/>
      <path d="M196 600 q 5 -20 14 -27"/>
      <path d="M210 600 q 7 -16 20 -22"/>
      <path d="M392 600 q 6 -24 18 -32"/>
      <path d="M408 600 q 9 -20 24 -26"/>
      <path d="M612 600 q 5 -18 14 -24"/>
      <path d="M626 600 q 8 -14 20 -20"/>
      <path d="M742 600 q 6 -20 16 -27"/>
    </g>
    <g fill="#cbb68c" stroke="#b09a6f" stroke-width="1.5">
      <ellipse cx="96" cy="591" rx="9" ry="4.5"/>
      <ellipse cx="118" cy="596" rx="6" ry="3"/>
      <ellipse cx="300" cy="594" rx="7" ry="3.5"/>
      <ellipse cx="520" cy="590" rx="10" ry="5"/>
      <ellipse cx="546" cy="596" rx="5" ry="2.6"/>
      <ellipse cx="688" cy="592" rx="8" ry="4"/>
    </g>'''
    copies = []
    for k in range(4):
        copies.append('  <g transform="translate(%d 0)">\n%s\n  </g>' % (k * 800, tile))
    return '  <g id="scroll-fg">\n' + "\n".join(copies) + '\n  </g>'


def crank_svg(theta_deg=STATIC_CRANK_DEG):
    near = pedal_center(theta_deg)
    far = pedal_center(theta_deg + 180.0)
    s = ['    <!--V7CRANK_START-->', '    <g id="crank-set">']
    for p in (far, near):
        s.append('      <line x1="%d" y1="%d" x2="%.2f" y2="%.2f" stroke="#111" stroke-width="8" '
                 'stroke-linecap="round"/>' % (BB[0], BB[1], p[0], p[1]))
    for p in (far, near):
        s.append('      <rect x="%.2f" y="%.2f" width="%.1f" height="%.1f" rx="4" fill="#111"/>'
                 % (p[0] - PEDAL_W / 2, p[1] - PEDAL_H / 2, PEDAL_W, PEDAL_H))
    s.append('    </g>')
    s.append('    <!--V7CRANK_END-->')
    return "\n".join(s)


def build_svg():
    src = TEMPLATE.read_text(encoding="utf-8")
    far_tibia, far_lower, near_leg, cuffs, geo = static_legs()

    old_crank = '''    <!-- 曲柄臂 -->
    <line x1="430" y1="432" x2="469.8" y2="465.4" stroke="#111" stroke-width="8" stroke-linecap="round"/>
    <line x1="430" y1="432" x2="390.2" y2="398.6" stroke="#111" stroke-width="8" stroke-linecap="round"/>
    <!-- 脚踏 -->
    <rect x="450.8" y="460.4" width="38" height="10" rx="4" fill="#111"/>
    <rect x="371.2" y="393.6" width="38" height="10" rx="4" fill="#111"/>'''
    if old_crank not in src:
        raise RuntimeError("v6 crank block not found")
    src = src.replace(old_crank, crank_svg())

    old_spokes = '<g stroke="#93a7b1" stroke-width="1.6">'
    if old_spokes not in src:
        raise RuntimeError("spoke block not found")
    src = src.replace(old_spokes, '<g stroke="#1b2a31" stroke-width="2.2">')

    # 1.52) 轮辐延长到轮胎内缘（R=82，轮圈外径 86 / 内缘 81 → 重叠 1px 接触）
    spoke_fix = [
        ('<line x1="272" y1="360" x2="272" y2="504"/>', '<line x1="272" y1="350" x2="272" y2="514"/>'),
        ('<line x1="200" y1="432" x2="344" y2="432"/>', '<line x1="190" y1="432" x2="354" y2="432"/>'),
        ('<line x1="221" y1="381" x2="323" y2="483"/>', '<line x1="214" y1="374" x2="330" y2="490"/>'),
        ('<line x1="323" y1="381" x2="221" y2="483"/>', '<line x1="330" y1="374" x2="214" y2="490"/>'),
        ('<line x1="578" y1="360" x2="578" y2="504"/>', '<line x1="578" y1="350" x2="578" y2="514"/>'),
        ('<line x1="506" y1="432" x2="650" y2="432"/>', '<line x1="496" y1="432" x2="660" y2="432"/>'),
        ('<line x1="527" y1="381" x2="629" y2="483"/>', '<line x1="520" y1="374" x2="636" y2="490"/>'),
        ('<line x1="629" y1="381" x2="527" y2="483"/>', '<line x1="636" y1="374" x2="520" y2="490"/>'),
    ]
    for old, new in spoke_fix:
        if old not in src:
            raise RuntimeError("spoke line not found: " + old)
        src = src.replace(old, new)

    # 1.55) 轮组、链条加 id（动画逐帧替换用）
    if '<g transform="rotate(0.0 272 432)">' not in src or '<g transform="rotate(37.0 578 432)">' not in src:
        raise RuntimeError("wheel group markup not found")
    src = src.replace('<g transform="rotate(0.0 272 432)">',
                      '<g id="wheel-rear" transform="rotate(0.0 272 432)">')
    src = src.replace('<g transform="rotate(37.0 578 432)">',
                      '<g id="wheel-front" transform="rotate(37.0 578 432)">')

    # 1.56) 轮圈上加两个对置标记（气门嘴/反光片）：
    #   1) 让“车轮在转”肉眼可辨；2) 车轮图案变成 180° 对称，半圈整数倍循环无缝。
    rear_rim = '    <circle cx="272" cy="432" r="72" fill="none" stroke="#93a7b1" stroke-width="2"/>'
    front_rim = '    <circle cx="578" cy="432" r="72" fill="none" stroke="#93a7b1" stroke-width="2"/>'
    if rear_rim not in src or front_rim not in src:
        raise RuntimeError("wheel rim markup not found")
    rear_dots = ('\n    <circle cx="272" cy="356" r="2.8" fill="#1b2a31"/>'
                 '\n    <circle cx="272" cy="508" r="2.8" fill="#1b2a31"/>')
    front_dots = ('\n    <circle cx="578" cy="356" r="2.8" fill="#1b2a31"/>'
                  '\n    <circle cx="578" cy="508" r="2.8" fill="#1b2a31"/>')
    src = src.replace(rear_rim, rear_rim + rear_dots)
    src = src.replace(front_rim, front_rim + front_dots)
    if '<path d="M272 418' not in src:
        raise RuntimeError("chain path not found")
    old_chain = '''    <path d="M272 418 L430 402.5 A29.5 29.5 0 0 1 430 461.5 L272 446 A14 14 0 0 1 272 418"
          fill="none" stroke="#111" stroke-width="4.6" stroke-dasharray="6 3.6"
          stroke-linejoin="round" stroke-linecap="round"/>'''
    if old_chain not in src:
        raise RuntimeError("chain path block not found")
    new_chain = ('    <path id="chain" d="%s"\n'
                 '          fill="none" stroke="#111" stroke-width="4.6" stroke-dasharray="6 3.6"\n'
                 '          stroke-linejoin="round" stroke-linecap="round"/>' % chain_path_d())
    src = src.replace(old_chain, new_chain)

    # 1.6) 前后齿轮拆成独立组（动画里分别随曲柄/传动比旋转）
    # 传动比 = 牙盘 R29.5 / 飞轮 R19.7 ≈ 1.5；飞轮虚线齿取 20 个整周期（180° 对称，配合半圈循环）
    fw_teeth_period = 2 * math.pi * FLYWHEEL_R / 20.0
    fw_dash = fw_teeth_period * 0.556
    fw_gap = fw_teeth_period - fw_dash
    old_fw = '''    <!-- 后飞轮（小） -->
    <circle cx="272" cy="432" r="11" fill="none" stroke="#111" stroke-width="3"/>
    <circle cx="272" cy="432" r="14" fill="none" stroke="#111" stroke-width="1.6" stroke-dasharray="3 2.4"/>
    <circle cx="272" cy="432" r="4" fill="#111"/>'''
    new_fw = ('    <!-- 后飞轮（动画随传动比转；R=19.7，牙盘/飞轮 ≈ 1.5） -->\n'
              '    <g id="freewheel">\n'
              '      <circle cx="272" cy="432" r="15.5" fill="none" stroke="#111" stroke-width="3"/>\n'
              '      <circle cx="272" cy="432" r="%.1f" fill="none" stroke="#111" stroke-width="1.6" '
              'stroke-dasharray="%.2f %.2f"/>\n'
              '      <circle cx="272" cy="432" r="4" fill="#111"/>\n'
              '      <circle cx="%.1f" cy="432" r="2.2" fill="#111"/>\n'
              '      <circle cx="%.1f" cy="432" r="2.2" fill="#111"/>\n'
              '    </g>' % (FLYWHEEL_R, fw_dash, fw_gap,
                          272 + 0.64 * FLYWHEEL_R, 272 - 0.64 * FLYWHEEL_R))
    old_cr = '''    <!-- 牙盘（大，前） -->
    <circle cx="430" cy="432" r="26" fill="none" stroke="#111" stroke-width="4.5"/>
    <circle cx="430" cy="432" r="29.5" fill="none" stroke="#111" stroke-width="1.8" stroke-dasharray="4 3"/>
    <circle cx="430" cy="432" r="7" fill="#111"/>'''
    # 牙盘 4 根辐条：给“齿轮在转”一个明确的视觉标记（真实牙盘同样有辐条/螺栓）
    cr_lines = []
    for k in range(4):
        ang = math.radians(45 + 90 * k)
        x1 = 430 + 8 * math.cos(ang)
        y1 = 432 + 8 * math.sin(ang)
        x2 = 430 + 24 * math.cos(ang)
        y2 = 432 + 24 * math.sin(ang)
        cr_lines.append('        <line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f"/>' % (x1, y1, x2, y2))
    new_cr = ('    <!-- 牙盘（大，前，动画随曲柄转） -->\n'
              '    <g id="chainring">\n'
              '      <circle cx="430" cy="432" r="26" fill="none" stroke="#111" stroke-width="4.5"/>\n'
              '      <circle cx="430" cy="432" r="29.5" fill="none" stroke="#111" stroke-width="1.8" stroke-dasharray="4 3"/>\n'
              '      <g stroke="#111" stroke-width="2.4" stroke-linecap="round">\n'
              + "\n".join(cr_lines) + '\n'
              '      </g>\n'
              '      <circle cx="430" cy="432" r="7" fill="#111"/>\n'
              '    </g>')
    if old_fw not in src or old_cr not in src:
        raise RuntimeError("drivetrain block not found")
    src = src.replace(old_fw, new_fw)
    src = src.replace(old_cr, new_cr)

    front_wheel_anchor = ('    <circle cx="578" cy="432" r="8" fill="#20323a"/>\n'
                          '  </g>')
    if front_wheel_anchor not in src:
        raise RuntimeError("front wheel anchor not found")
    src = src.replace(front_wheel_anchor,
                      front_wheel_anchor + "\n\n  <!-- 前进标志：蓝色大肥鱼绕前轮滚动 -->\n  "
                      + wheel_fish_svg(), 1)

    # 1.7) 底部标题文字：v6 → v7（仿生版）
    old_caption = "鹈鹕测试 · 海边骑车 · 握把版（v6）"
    if old_caption not in src:
        raise RuntimeError("caption text not found")
    src = src.replace(old_caption, "鹈鹕测试 · 海边骑车 · 仿生版（v7）")

    # 1.75) 近景层：前景草叶/卵石（画在单车之前，动画中以 2× 地面速度掠过）
    text_anchor = '  <text x="400" y="584"'
    if text_anchor not in src:
        raise RuntimeError("footer text anchor not found")
    src = src.replace(text_anchor, foreground_layer_svg() + "\n" + text_anchor, 1)

    anchor = "  <!-- 自行车：后轮 -->"
    if anchor not in src:
        raise RuntimeError("wheel anchor not found")
    # 前进标志 2：后轮扬尘（暗示向右前进）
    dust = '''  <!-- 前进标志：后轮扬尘 -->
  <g id="motion-dust" opacity="0.9" fill="#d9c08c">
    <circle cx="205" cy="514" r="9" opacity="0.75"/>
    <circle cx="186" cy="506" r="6.5" opacity="0.65"/>
    <circle cx="168" cy="516" r="5" opacity="0.55"/>
    <circle cx="153" cy="509" r="3.8" opacity="0.45"/>
  </g>

'''
    src = src.replace(anchor, "  <!-- 远侧腿（车架后，胫跗骨） -->\n  " + far_tibia + "\n\n" + dust + anchor, 1)

    anchor2 = "  <!-- 座垫（露出前端） -->"
    if anchor2 not in src:
        raise RuntimeError("saddle anchor not found")
    src = src.replace(anchor2, "  <!-- 远侧踝/跗跖骨/蹼足 -->\n  " + far_lower + "\n\n" + anchor2, 1)

    old_pelican_start = "  <!-- ===== 鹈鹕（整体上移，坐在鞍座上） ===== -->"
    old_pelican_end = "  <!-- 骑手手臂（第一层：翅膀伸向车把） -->"
    i0 = src.find(old_pelican_start)
    i1 = src.find(old_pelican_end)
    if i0 < 0 or i1 < 0 or i1 <= i0:
        raise RuntimeError("pelican block not found")
    new_pelican = ("  <!-- ===== 鹈鹕（v7 仿生形态 + 两段腿/蹼足） ===== -->\n"
                   "  " + near_leg + "\n"
                   "  " + pelican_body_svg(cuffs) + "\n\n")
    src = src[:i0] + new_pelican + src[i1:]

    OUT_SVG.write_text(src, encoding="utf-8")
    return geo


def find_edge():
    for p in EDGE_CANDIDATES:
        if Path(p).exists():
            return p
    raise RuntimeError("msedge not found")


def render(svg_path, png_path):
    edge = find_edge()
    profile = Path(tempfile.gettempdir()) / "pelican-v7-edge-profile"
    png_path = Path(png_path)
    if png_path.exists():
        png_path.unlink()
    cmd = [edge, "--headless=new", "--disable-gpu", "--hide-scrollbars",
           "--no-first-run", "--no-default-browser-check",
           "--user-data-dir=" + str(profile),
           "--window-size=800,600", "--screenshot=" + str(png_path),
           svg_path.as_uri()]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180,
                       encoding="utf-8", errors="replace")
    if not png_path.exists():
        raise RuntimeError("render failed rc=%s stderr=%s" % (r.returncode, r.stderr[-800:]))


def crop_and_save(png_path, box, scale, out_name):
    from PIL import Image
    im = Image.open(png_path).convert("RGB")
    x0, y0, x1, y1 = box
    c = im.crop((x0, y0, x1, y1))
    c = c.resize((int(c.width * scale), int(c.height * scale)), Image.LANCZOS)
    c.save(PREVIEW / out_name)


def diff_report():
    from PIL import Image
    import numpy as np
    a = Image.open(V6_PNG).convert("RGB")
    b = Image.open(OUT_PNG).convert("RGB")
    if a.size != b.size:
        raise RuntimeError("size mismatch")
    da = np.asarray(a).astype(np.int16)
    db = np.asarray(b).astype(np.int16)
    d = np.abs(da - db).sum(axis=2)
    changed = d > 30
    ys, xs = np.nonzero(changed)
    lines = []
    if len(xs):
        lines.append("changed px: %d (%.2f%%)  bbox=(%d,%d)-(%d,%d)"
                     % (int(changed.sum()), 100.0 * changed.sum() / changed.size,
                        xs.min(), ys.min(), xs.max(), ys.max()))
    else:
        lines.append("changed px: 0")
    # 允许变化：整辆单车 + 鹈鹕区域(x130-700,y60-545) + 近景层新元素(y>=540)；
    # 底部标题文字由 v6 改为 v7（预期变化，单独排除）
    x0, y0, x1, y1 = 130, 60, 700, 545
    outside = changed.copy()
    outside[y0:y1 + 1, x0:x1 + 1] = False
    outside[540:600, 0:800] = False           # 近景层（前景草叶/卵石）为新增元素
    cap = changed.copy()
    cap[:] = False
    cap[540:600, 0:800] = changed[540:600, 0:800]
    caption_px = int(cap.sum())
    lines.append("changed outside allowed region (x 130-%d, y %d-%d 及近景带 y>=540): %d px"
                 % (x1, y0, y1, int(outside.sum())))
    lines.append("near-layer strip (y>=540) changed px: %d  [expected new layer]" % caption_px)
    if outside.sum():
        ys2, xs2 = np.nonzero(outside)
        for k in range(min(12, len(xs2))):
            px, py = int(xs2[k]), int(ys2[k])
            lines.append("  outside px (%d,%d) v6=%s v7=%s"
                         % (px, py, da[py, px].tolist(), db[py, px].tolist()))
    (PREVIEW / "diff_report.txt").write_text("\n".join(lines), encoding="utf-8")
    return lines


def side_by_side():
    from PIL import Image
    a = Image.open(V6_PNG).convert("RGB")
    b = Image.open(OUT_PNG).convert("RGB")
    out = Image.new("RGB", (a.width + b.width + 12, max(a.height, b.height)), (250, 250, 250))
    out.paste(a, (0, 0))
    out.paste(b, (a.width + 12, 0))
    out.save(PREVIEW / "compare_v6_left_v7_right.png")


def main():
    PREVIEW.mkdir(exist_ok=True)
    geo = build_svg()
    render(OUT_SVG, OUT_PNG)
    crop_and_save(OUT_PNG, (300, 270, 530, 510), 3.0, "crop_legs_300pct.png")
    crop_and_save(OUT_PNG, (400, 70, 690, 250), 3.0, "crop_head_300pct.png")
    crop_and_save(OUT_PNG, (240, 60, 700, 540), 1.6, "crop_bird_160pct.png")
    crop_and_save(OUT_PNG, (420, 430, 510, 485), 6.0, "crop_foot_near_600pct.png")
    crop_and_save(OUT_PNG, (330, 350, 420, 415), 6.0, "crop_foot_far_600pct.png")
    crop_and_save(OUT_PNG, (470, 330, 620, 440), 3.0, "crop_fish_300pct.png")
    side_by_side()
    diff_lines = diff_report()

    print("BUILD OK")
    for tag, K, A, F, out, diag in (
            ("near", geo["Kn"], geo["An"], geo["F_near"], geo["out_near"], geo["diagnostics"]["near"]),
            ("far", geo["Kf"], geo["Af"], geo["F_far"], geo["out_far"], geo["diagnostics"]["far"])):
        print("%s leg: K=(%.1f,%.1f) A=(%.1f,%.1f) F=(%.1f,%.1f) tibia=%.1f tarsus=%.1f exit=%s %s"
              % (tag, *K, *A, *F,
                 math.hypot(A[0] - K[0], A[1] - K[1]),
                 math.hypot(F[0] - A[0], F[1] - A[1]),
                 ("(%.1f,%.1f)" % out[0]) if out else None, diag))
    for ln in diff_lines:
        print("diff:", ln)


if __name__ == "__main__":
    main()
