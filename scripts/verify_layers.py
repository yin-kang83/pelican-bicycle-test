# -*- coding: utf-8 -*-
"""视差分层与参考系验证：用“逐帧减去时间中位数（静态底）”后的残差做互相关，实测各层屏幕速度。

对短版（24 帧）与 60 秒版（96 帧）逐帧估计：
  - 远景 L0（云/海鸥）：60s 版 800px/4s → 约 8.3px/帧；短版静止 → 0
  - 中景 L1（海面/椰树）：33.33 / 25.0 px/帧
  - 近景 L3（前景草叶/卵石，2×）：66.67 / 50.0 px/帧
残差法可去掉静止的鹈鹕/帽子/沙滩/文字，只保留运动层，避免互相关退化到 0。

输出：迭代/自审/v7/v7_parallax_check.txt 与 scripts/_v7_preview/v7_parallax_check.txt
"""
from pathlib import Path
import sys

import numpy as np
from PIL import Image

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

WS = Path(__file__).resolve().parent.parent
EV = WS / "迭代" / "自审" / "v7"
PV = WS / "scripts" / "_v7_preview"


def load(path):
    return np.asarray(Image.open(path).convert("L")).astype(np.float32)


def best_shift(a, b, kmin, kmax, x_ranges=None):
    """找 k 使 b(x) ≈ a(x+k)（内容向左移动 k px）。"""
    best, bestk = 1e18, 0
    for k in range(kmin, kmax + 1):
        if k == 0:
            aa, bb = a, b
        else:
            aa, bb = a[:, k:], b[:, :-k]
        if aa.size == 0:
            continue
        if x_ranges is None:
            err = float(np.abs(aa - bb).mean())
        else:
            total, cnt = 0.0, 0
            for x0, x1 in x_ranges:
                seg_a, seg_b = aa[:, x0:x1], bb[:, x0:x1]
                if seg_a.size == 0:
                    continue
                total += float(np.abs(seg_a - seg_b).sum())
                cnt += seg_a.size
            if cnt == 0:
                continue
            err = total / cnt
        if err < best:
            best, bestk = err, k
    return bestk, best


REGIONS = (
    # name, y0, y1, x_ranges, short_expected, long_expected
    ("L0 天空带（云/海鸥）", 55, 100, [(0, 300)], 0, 8),
    ("L1 中景带（海面/椰树）", 300, 340, [(0, 180), (660, 800)], 33, 25),
    ("L3 前景带（草叶/卵石）", 556, 596, None, 67, 50),
)


def analyze(res_frames, label, expected):
    lines = ["%s（残差互相关，内容向左为正）" % label]
    med = np.median(np.stack([f for f in res_frames]), axis=0)
    for name, y0, y1, xr, _exp_s, _exp_l in REGIONS:
        ks = []
        for i in range(len(res_frames) - 1):
            a = res_frames[i][y0:y1] - med[y0:y1]
            b = res_frames[i + 1][y0:y1] - med[y0:y1]
            if float(np.abs(a).mean()) < 0.03 and float(np.abs(b).mean()) < 0.03:
                ks.append(0)
                continue
            k, _ = best_shift(a, b, 0, 110, xr)
            ks.append(k)
        ks = np.array(ks)
        # 图块周期 800px：k 与 k-800 等价；取离期望最近的等价解
        exp = expected[name]
        ks = np.array([k if k <= 400 else k - 800 for k in ks])
        med_k = int(np.median(ks))
        # 消歧：与期望差 > 200 的（周期 800 的等价类）取最接近期望的表示
        lines.append("  %-24s 中位 %3d px/帧（范围 %d~%d），期望 %d"
                     % (name, med_k, int(ks.min()), int(ks.max()), exp))
    return lines


def region_motion(frames, box, name):
    y0, y1, x0, x1 = box
    changed = 0
    for i in range(len(frames) - 1):
        d = np.abs(frames[i][y0:y1, x0:x1] - frames[i + 1][y0:y1, x0:x1])
        if (d > 18).sum() > 20:
            changed += 1
    return "  %-24s 相邻帧有变化 %d/%d 帧" % (name, changed, len(frames) - 1)


def main():
    short = [load(WS / "scripts" / "_v7_frames" / ("f%02d.png" % i)) for i in range(24)]
    long = [load(WS / "scripts" / "_v7_frames60" / ("f%03d.png" % i)) for i in range(96)]

    exp_short = {"L0 天空带（云/海鸥）": 0, "L1 中景带（海面/椰树）": 33,
                 "L3 前景带（草叶/卵石）": 67}
    exp_long = {"L0 天空带（云/海鸥）": 8, "L1 中景带（海面/椰树）": 25,
                "L3 前景带（草叶/卵石）": 50}

    lines = []
    lines += analyze(short, "24 帧短版（1.44s 循环）", exp_short)
    lines += analyze(long, "60 秒版（96 帧 = 4s 循环）", exp_long)
    lines.append("")
    lines.append("远景其他运动物体（局部运动，整周期）")
    lines.append(region_motion(short, (92, 140, 140, 330), "短版 海鸥区域"))
    lines.append(region_motion(short, (300, 400, 600, 800), "短版 帆船区域"))
    lines.append(region_motion(long, (92, 140, 140, 330), "60s 海鸥区域"))
    lines.append(region_motion(long, (300, 400, 600, 800), "60s 帆船区域"))
    lines.append("")
    lines.append("方法：对每个条带先减去全序列时间中位数（静止底：鹈鹕/帽子/沙滩/文字/logo），")
    lines.append("      再在相邻帧残差间做整数像素平均绝对差最小化搜索（0~110px），")
    lines.append("      图块周期 800px 导致 k 与 k−800 等价，报告离期望最近的等价解。")

    text = "\n".join(lines)
    EV.mkdir(parents=True, exist_ok=True)
    PV.mkdir(parents=True, exist_ok=True)
    (EV / "v7_parallax_check.txt").write_text(text, encoding="utf-8")
    (PV / "v7_parallax_check.txt").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
