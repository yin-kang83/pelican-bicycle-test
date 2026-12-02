# -*- coding: utf-8 -*-
"""v7 SMIL 动画 SVG 生成：以 v7 静态 SVG 为源，加 SMIL 动画。

动画内容（与 24 帧 GIF 的相位一致）：
  * scroll-a / scroll-p / scroll-b：背景横向滚动 -800px / 1.44s（无缝）
  * 前后轮：旋转 540°（1.5 圈）/ 1.44s（180° 对置标记 → 无缝；与短版 GIF 同步）
  * 蓝鱼：绕前轮 -140° → 220° / 1.44s（品牌彩蛋，1 圈/循环）
  * 身体：起伏 2 次 / 1.44s（幅度 2.2px，与帧动画同相位）
  * 腿脚/曲柄/牙盘/飞轮/链条：静态（SMIL 版不含 IK，与 v6 SMIL 限制一致；完整踩踏看 GIF）
用法：python build_v7_smil.py
"""
import re
import sys
from pathlib import Path

import build_v7 as B
from build_v7_anim import tiled_static_text

OUT = B.WS / "pelican-on-bicycle-sea-animated-v7.svg"
STATIC = B.WS / "pelican-on-bicycle-v7-seaside-final.svg"
PREVIEW = B.PREVIEW


def build():
    # 背景用 800px 同块拼接版本：SMIL 每循环滚动 800px，循环处无跳变
    t = tiled_static_text(STATIC.read_text(encoding="utf-8"))
    # 清掉逐帧替换标记（SMIL 不需要）
    t = re.sub(r"<!--V7[A-Z]+_(START|END)-->\s*", "", t)

    # 1) 背景滚动
    for gid in ("scroll-a", "scroll-p", "scroll-b"):
        t = t.replace(
            '<g id="%s">' % gid,
            '<g id="%s"><animateTransform attributeName="transform" type="translate" '
            'from="0 0" to="-800 0" dur="1.44s" repeatCount="indefinite"/>' % gid)

    # 1.5) 近景层：2× 地面速度（1600px/1.44s，800px 图块周期 → 无缝）
    t = t.replace(
        '<g id="scroll-fg">',
        '<g id="scroll-fg"><animateTransform attributeName="transform" type="translate" '
        'from="0 0" to="-1600 0" dur="1.44s" repeatCount="indefinite"/>')

    # 2) 前后轮旋转：与 24 帧短版一致 1.5 圈/1.44s（车轮有 180° 对置标记，半圈整数倍无缝）
    t = t.replace(
        '<g id="wheel-rear" transform="rotate(0.0 272 432)">',
        '<g id="wheel-rear" transform="rotate(0 272 432)">'
        '<animateTransform attributeName="transform" type="rotate" '
        'from="0 272 432" to="540 272 432" dur="1.44s" repeatCount="indefinite"/>')
    t = t.replace(
        '<g id="wheel-front" transform="rotate(37.0 578 432)">',
        '<g id="wheel-front" transform="rotate(37 578 432)">'
        '<animateTransform attributeName="transform" type="rotate" '
        'from="37 578 432" to="577 578 432" dur="1.44s" repeatCount="indefinite"/>')

    # 3) 蓝鱼绕前轮同步转圈
    t = t.replace(
        '<g id="wheel-fish" transform="rotate(-140.00 578 432)">',
        '<g id="wheel-fish" transform="rotate(-140 578 432)">'
        '<animateTransform attributeName="transform" type="rotate" '
        'from="-140 578 432" to="220 578 432" dur="1.44s" repeatCount="indefinite"/>')

    # 4) 身体起伏（2 次/循环，与 24 帧同相位：帧 3/9/15/21 为波峰波谷）
    t = t.replace(
        '<g id="pelican-body" transform="translate(0 0.00)">',
        '<g id="pelican-body" transform="translate(0 0)">'
        '<animateTransform attributeName="transform" type="translate" '
        'values="0 0; 0 2.2; 0 0; 0 -2.2; 0 0; 0 2.2; 0 0; 0 -2.2; 0 0" '
        'dur="1.44s" repeatCount="indefinite"/>')

    # 5) 传动（牙盘/飞轮/链条）保持静态：SMIL 版无逐帧 IK，曲柄与腿为静态，
    #    若单独转齿轮会与静止曲柄矛盾；完整踩踏请看 GIF/MP4。

    # 6) 远景其他运动物体：海鸥起伏（远层独立运动）
    gull_anim = ('<animateTransform attributeName="transform" type="translate" '
                 'values="0 0; 0 2.5; 0 0; 0 -2.5; 0 0" dur="1.44s" repeatCount="indefinite"/>')

    def gull_repl(m):
        return m.group(0)[:-1] + ">" + gull_anim
    t = re.sub(r'<g[^>]*stroke="#6f8fa3"[^>]*>', gull_repl, t)

    OUT.write_text(t, encoding="utf-8")
    return t


def main():
    build()
    # XML 校验
    import xml.etree.ElementTree as ET
    ET.parse(OUT)
    # 渲染首屏验证
    shot = PREVIEW / "smil_check.png"
    B.render(OUT, shot)
    from PIL import Image
    im = Image.open(shot)
    print("SMIL OK:", OUT, OUT.stat().st_size, "B; first-screen render:", im.size, shot)


if __name__ == "__main__":
    main()
