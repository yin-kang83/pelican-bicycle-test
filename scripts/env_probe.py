# -*- coding: utf-8 -*-
"""v7 开工环境探针（一次跑完）。

内容：Python/Pillow/numpy、磁盘、崩溃转储、Edge、ffmpeg、v6 交付件清单、
GIF/MP4 元数据、v6 SVG 基线渲染与已存 PNG 的像素比对、旧 GIF 抽帧。
结果写入同目录 _env_probe_report.txt（UTF-8）；控制台只输出 ASCII 状态。
"""
import hashlib
import shutil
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
REPORT = SCRIPT_DIR / "_env_probe_report.txt"
FRAMES_DIR = SCRIPT_DIR / "_probe_gif_frames"
lines = []


def log(*args):
    lines.append(" ".join(str(a) for a in args))


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def find_ffmpeg():
    hits = []
    w = shutil.which("ffmpeg")
    if w:
        hits.append(w)
    cands = [
        r"D:\tools\ffmpeg\bin\ffmpeg.exe",
        r"C:\ffmpeg\bin\ffmpeg.exe",
        r"C:\ProgramData\chocolatey\bin\ffmpeg.exe",
        r"C:\Users\Administrator\scoop\shims\ffmpeg.exe",
        r"C:\Users\Administrator\AppData\Local\Microsoft\WinGet\Links\ffmpeg.exe",
        r"D:\Documents\deepseek-harness\default-workspace\tools\ffmpeg.exe",
    ]
    hits += [c for c in cands if Path(c).exists()]
    for root in (Path(r"C:\Users\Administrator\.dsh\dsh-runtimes"),
                 Path(r"D:\Documents\deepseek-harness\default-workspace")):
        try:
            for p in root.rglob("ffmpeg.exe"):
                if str(p) not in hits:
                    hits.append(str(p))
        except Exception as exc:
            log("rglob", root, "ERR", exc)
    return hits


def main():
    log("== python ==")
    log(sys.version.replace("\n", " "))
    log("exe:", sys.executable)
    from PIL import Image, ImageChops
    import numpy as np
    log("Pillow:", Image.__version__, "| numpy:", np.__version__)

    log("")
    log("== disk ==")
    for d in ("C:/", "D:/", "E:/"):
        try:
            u = shutil.disk_usage(d)
            log(d, "free %.1f GB / total %.1f GB" % (u.free / 2**30, u.total / 2**30))
        except Exception as exc:
            log(d, "ERR", exc)

    log("")
    log("== minidump ==")
    try:
        dumps = sorted(Path(r"C:\Windows\Minidump").glob("*.dmp"),
                       key=lambda p: p.stat().st_mtime, reverse=True)[:3]
        for f in dumps:
            log(f.name, "mtime", int(f.stat().st_mtime))
        if not dumps:
            log("(none)")
    except Exception as exc:
        log("ERR", exc)

    log("")
    log("== edge ==")
    edge = None
    for c in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"):
        if Path(c).exists():
            edge = c
            break
    log("edge:", edge)
    if edge:
        try:
            r = subprocess.run([edge, "--version"], capture_output=True, text=True, timeout=30)
            log("edge --version:", (r.stdout or r.stderr).strip())
        except Exception as exc:
            log("edge version ERR:", exc)

    log("")
    log("== ffmpeg ==")
    ffs = find_ffmpeg()
    log("ffmpeg hits:", ffs if ffs else "(not found)")
    ffmpeg = ffs[0] if ffs else None

    log("")
    log("== root files ==")
    for p in sorted(WS.iterdir()):
        if p.is_file():
            log("%-52s %12d B  sha256[:16]=%s" % (p.name, p.stat().st_size, sha256(p)[:16]))

    log("")
    log("== gif ==")
    for name in ("pelican-riding-sea.gif", "pelican-riding-sea-small.gif", "pelican-riding.gif"):
        p = WS / name
        if not p.exists():
            log(name, "(missing)")
            continue
        try:
            im = Image.open(p)
            log(name, "size", im.size, "frames", im.n_frames,
                "duration", im.info.get("duration"), "loop", im.info.get("loop"))
        except Exception as exc:
            log(name, "ERR", exc)

    log("")
    log("== mp4 ==")
    ffprobe = None
    if ffmpeg:
        cand = Path(ffmpeg).with_name("ffprobe.exe")
        if cand.exists():
            ffprobe = str(cand)
        else:
            ffprobe = shutil.which("ffprobe")
    log("ffprobe:", ffprobe)
    for name in ("pelican-riding-sea.mp4", "pelican-riding-sea-60s.mp4"):
        p = WS / name
        if not p.exists():
            log(name, "(missing)")
            continue
        if not ffprobe:
            log(name, "size", p.stat().st_size, "| ffprobe unavailable")
            continue
        try:
            r = subprocess.run(
                [ffprobe, "-v", "error", "-select_streams", "v:0",
                 "-show_entries", "stream=width,height,r_frame_rate,nb_frames,codec_name",
                 "-show_entries", "format=duration",
                 "-of", "default=noprint_wrappers=1", str(p)],
                capture_output=True, text=True, timeout=60)
            log(name, "|", " ".join(r.stdout.split()))
        except Exception as exc:
            log(name, "ffprobe ERR:", exc)

    log("")
    log("== baseline render (v6 svg -> png vs saved png) ==")
    if not edge:
        log("no edge; skip")
    else:
        tmp = Path(tempfile.gettempdir())
        src = WS / "pelican-on-bicycle-v6-seaside-final.svg"
        tsvg = tmp / "pelican-v6-probe.svg"
        tpng = tmp / "pelican-v6-probe.png"
        profile = tmp / "pelican-edge-profile"
        shutil.copyfile(src, tsvg)
        if tpng.exists():
            tpng.unlink()
        cmd = [edge, "--headless=new", "--disable-gpu", "--hide-scrollbars",
               "--no-first-run", "--no-default-browser-check",
               "--user-data-dir=" + str(profile),
               "--window-size=800,600", "--screenshot=" + str(tpng), tsvg.as_uri()]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
            log("edge rc:", r.returncode)
            if r.stderr.strip():
                log("edge stderr tail:", r.stderr.strip().splitlines()[-3:])
        except Exception as exc:
            log("edge ERR:", exc)
        orig = WS / "pelican-on-bicycle-v6-seaside-final.png"
        if tpng.exists() and orig.exists():
            a = Image.open(orig).convert("RGB")
            b = Image.open(tpng).convert("RGB")
            log("orig:", a.size, orig.stat().st_size, "B | rendered:", b.size, tpng.stat().st_size, "B")
            if a.size == b.size:
                diff = np.asarray(ImageChops.difference(a, b))
                changed = int((diff.sum(axis=2) > 30).sum())
                log("pixel diff: max=%d mean=%.4f changed(>10/chan)=%d px"
                    % (int(diff.max()), float(diff.mean()), changed))
            else:
                log("size mismatch: cannot diff")
        else:
            log("render failed; png exists:", tpng.exists())

    log("")
    log("== gif frame samples ==")
    try:
        FRAMES_DIR.mkdir(exist_ok=True)
        src = WS / "pelican-riding-sea.gif"
        if src.exists():
            im = Image.open(src)
            for i in (0, 6, 12, 18):
                if i < im.n_frames:
                    im.seek(i)
                    im.convert("RGB").save(FRAMES_DIR / ("f%02d.png" % i))
            log("saved:", FRAMES_DIR)
        else:
            log("(no gif)")
    except Exception as exc:
        log("gif frames ERR:", exc)

    log("")
    log("== done ==")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        import traceback
        log("FATAL:", exc)
        log(traceback.format_exc())
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print("PROBE_DONE report=" + str(REPORT))
