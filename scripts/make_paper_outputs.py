# -*- coding: utf-8 -*-
"""论文输出：Markdown → DOCX（Word）与 HTML → PDF（Edge headless print-to-pdf）。

用法：python make_paper_outputs.py
输入：论文/如何更好地开展鹈鹕测试实验-论文-20261202.md
输出：论文/如何更好地开展鹈鹕测试实验-论文-20261202.docx / .pdf / .html
"""
import html as html_mod
import os
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image  # noqa: F401  (保证 Pillow 可用)
import docx
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_SECTION
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

WS = Path(__file__).resolve().parent.parent
PAPER_DIR = WS / "论文"
MD = PAPER_DIR / "如何更好地开展鹈鹕测试实验-论文-20261202.md"
DOCX = MD.with_suffix(".docx")
PDF = MD.with_suffix(".pdf")
HTML = MD.with_suffix(".html")

EDGE_CANDIDATES = [
    os.environ.get("EDGE_PATH", ""),
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]


def find_edge():
    for p in EDGE_CANDIDATES:
        if p and Path(p).exists():
            return p
    raise RuntimeError("msedge not found; set EDGE_PATH or install Edge")

CN_BODY = "宋体"
CN_HEAD = "黑体"
EN_BODY = "Times New Roman"
EN_CODE = "Consolas"


# ---------------- Markdown 解析 ----------------
def parse_md(text):
    lines = text.splitlines()
    blocks = []
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.strip() == "":
            i += 1
            continue
        if ln.startswith("```"):
            i += 1
            code = []
            while i < len(lines) and not lines[i].startswith("```"):
                code.append(lines[i])
                i += 1
            i += 1
            blocks.append(("code", "\n".join(code)))
            continue
        if ln.strip() == "$$":
            i += 1
            f = []
            while i < len(lines) and lines[i].strip() != "$$":
                f.append(lines[i])
                i += 1
            i += 1
            blocks.append(("formula", " ".join(x.strip() for x in f)))
            continue
        if ln.lstrip().startswith("|"):
            rows = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                raw = lines[i].strip()
                if not re.match(r"^\|[\s:|-]+\|$", raw):
                    cells = [c.strip() for c in raw.strip("|").split("|")]
                    rows.append(cells)
                i += 1
            if rows:
                blocks.append(("table", rows))
            continue
        m = re.match(r"^!\[(.*?)\]\((.*?)\)\s*$", ln)
        if m:
            blocks.append(("image", m.group(1), m.group(2)))
            i += 1
            continue
        m = re.match(r"^\*图\s*(\d+.*?)\*$", ln)
        if m:
            blocks.append(("caption", "图 " + m.group(1)))
            i += 1
            continue
        m = re.match(r"^(#{1,4})\s+(.*)$", ln)
        if m:
            blocks.append(("h%d" % len(m.group(1)), m.group(2).strip()))
            i += 1
            continue
        if ln.strip() == "---":
            i += 1
            continue
        if ln.startswith(">"):
            blocks.append(("quote", ln.lstrip("> ").strip()))
            i += 1
            continue
        m = re.match(r"^-\s+(.*)$", ln)
        if m:
            blocks.append(("bullet", m.group(1)))
            i += 1
            continue
        m = re.match(r"^\d+\.\s+(.*)$", ln)
        if m:
            blocks.append(("number", m.group(1)))
            i += 1
            continue
        # 普通段落
        blocks.append(("para", ln.strip()))
        i += 1
    return blocks


def split_inline(text):
    """把 **粗体** 与 `代码` 拆成 (text, bold, code) 片段。"""
    parts = []
    pattern = re.compile(r"(\*\*.+?\*\*|`[^`]+`)")
    pos = 0
    for m in pattern.finditer(text):
        if m.start() > pos:
            parts.append((text[pos:m.start()], False, False))
        tok = m.group(0)
        if tok.startswith("**"):
            parts.append((tok[2:-2], True, False))
        else:
            parts.append((tok[1:-1], False, True))
        pos = m.end()
    if pos < len(text):
        parts.append((text[pos:], False, False))
    return parts


# ---------------- DOCX ----------------
def set_run_font(run, cn=CN_BODY, en=EN_BODY, size=None, bold=None, color=None):
    run.font.name = en
    run._element.rPr.rFonts.set(qn("w:eastAsia"), cn)
    if size:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if color:
        run.font.color.rgb = RGBColor(*color)


def set_style_font(style, cn, en, size, bold=False, color=None):
    style.font.name = en
    style.font.size = Pt(size)
    style.font.bold = bold
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:eastAsia"), cn)
    if color:
        style.font.color.rgb = RGBColor(*color)


def shade(paragraph, fill="F2F4F5"):
    pPr = paragraph._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), fill)
    pPr.append(shd)


def add_page_number(footer_par):
    footer_par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = footer_par.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_end)
    set_run_font(run, size=9, color=(0x66, 0x66, 0x66))


def build_docx(blocks):
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.5)
    sec.top_margin = Cm(2.4)
    sec.bottom_margin = Cm(2.2)
    add_page_number(sec.footer.paragraphs[0])

    styles = doc.styles
    set_style_font(styles["Normal"], CN_BODY, EN_BODY, 12)
    styles["Normal"].paragraph_format.line_spacing = 1.5
    set_style_font(styles["Title"], CN_HEAD, EN_BODY, 22, bold=True)
    for name, size in (("Heading 1", 15), ("Heading 2", 13.5), ("Heading 3", 12.5)):
        set_style_font(styles[name], CN_HEAD, EN_BODY, size, bold=True,
                       color=(0x12, 0x35, 0x4A))

    n_img = 0
    first_h1 = True
    pending_caption = None
    for b in blocks:
        kind = b[0]
        if kind == "h1":
            if first_h1:
                p = doc.add_paragraph(style="Title")
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                add_inline_runs(p, b[1], size=22, cn=CN_HEAD, bold=True)
                first_h1 = False
            else:
                p = doc.add_paragraph(style="Heading 1")
                add_inline_runs(p, b[1], size=15, cn=CN_HEAD, bold=True, color=(0x12, 0x35, 0x4A))
        elif kind == "h2":
            if b[1].startswith("——"):
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                run = p.add_run(b[1])
                set_run_font(run, CN_HEAD, EN_BODY, 15, bold=True)
            else:
                p = doc.add_paragraph(style="Heading 1")
                add_inline_runs(p, b[1], size=15, cn=CN_HEAD, bold=True, color=(0x12, 0x35, 0x4A))
        elif kind == "h3":
            p = doc.add_paragraph(style="Heading 2")
            add_inline_runs(p, b[1], size=13.5, cn=CN_HEAD, bold=True, color=(0x12, 0x35, 0x4A))
        elif kind == "h4":
            p = doc.add_paragraph(style="Heading 3")
            add_inline_runs(p, b[1], size=12.5, cn=CN_HEAD, bold=True, color=(0x12, 0x35, 0x4A))
        elif kind == "para":
            p = doc.add_paragraph()
            p.paragraph_format.first_line_indent = Pt(24)
            add_inline_runs(p, b[1], size=12)
        elif kind == "quote":
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(1)
            add_inline_runs(p, b[1], size=10.5, color=(0x4A, 0x5B, 0x66))
        elif kind == "bullet":
            p = doc.add_paragraph(style="List Bullet")
            add_inline_runs(p, b[1], size=12)
        elif kind == "number":
            p = doc.add_paragraph(style="List Number")
            add_inline_runs(p, b[1], size=12)
        elif kind == "image":
            path = (PAPER_DIR / b[2]).resolve()
            if path.exists():
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                run = p.add_run()
                run.add_picture(str(path), width=Cm(14.5))
                n_img += 1
            pending_caption = b[1]
        elif kind == "caption":
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(b[1])
            set_run_font(run, CN_BODY, EN_BODY, 9, color=(0x55, 0x55, 0x55))
        elif kind == "table":
            rows = b[1]
            ncol = max(len(r) for r in rows)
            t = doc.add_table(rows=len(rows), cols=ncol)
            t.style = "Table Grid"
            for ri, row in enumerate(rows):
                for ci in range(ncol):
                    cell = t.cell(ri, ci)
                    cell.text = ""
                    p = cell.paragraphs[0]
                    val = row[ci] if ci < len(row) else ""
                    add_inline_runs(p, val, size=9, bold=(ri == 0))
            # 表后空行
            doc.add_paragraph()
        elif kind == "code":
            for line in b[1].splitlines():
                p = doc.add_paragraph()
                p.paragraph_format.line_spacing = 1.0
                p.paragraph_format.space_after = Pt(0)
                shade(p)
                run = p.add_run(line if line else " ")
                set_run_font(run, EN_CODE, EN_CODE, 9)
            doc.add_paragraph()
        elif kind == "formula":
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(b[1])
            set_run_font(run, CN_BODY, "Cambria Math", 11)
    doc.core_properties.title = "如何更好地开展“鹈鹕测试”实验"
    doc.core_properties.author = "蓝色大肥鱼"
    doc.save(DOCX)
    return n_img


def add_inline_runs(p, text, size=12, cn=CN_BODY, bold=False, color=None):
    for seg, is_bold, is_code in split_inline(text):
        run = p.add_run(seg)
        if is_code:
            set_run_font(run, EN_CODE, EN_CODE, max(size - 1.5, 7.5), bold=bold, color=color)
        else:
            set_run_font(run, cn, EN_BODY, size, bold=(bold or is_bold), color=color)


# ---------------- HTML / PDF ----------------
def esc(s):
    return html_mod.escape(s)


def inline_html(text):
    out = []
    for seg, is_bold, is_code in split_inline(text):
        if is_code:
            out.append("<code>%s</code>" % esc(seg))
        elif is_bold:
            out.append("<strong>%s</strong>" % esc(seg))
        else:
            out.append(esc(seg))
    return "".join(out)


def build_html(blocks):
    parts = []
    parts.append("""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>如何更好地开展“鹈鹕测试”实验</title>
<style>
@page { size: A4; margin: 22mm 20mm; }
body { font-family: "宋体", "SimSun", serif; font-size: 11pt; line-height: 1.65; color: #1a1a1a; }
h1.title { font-family: "黑体", sans-serif; font-size: 21pt; text-align: center; margin: 10pt 0 4pt; }
p.subtitle { text-align: center; font-family: "黑体", sans-serif; font-size: 14pt; margin: 0 0 14pt; }
p.meta { text-align: center; font-size: 10.5pt; margin: 2pt 0; }
h2 { font-family: "黑体", sans-serif; font-size: 15pt; color: #12354a; margin: 18pt 0 6pt; border-bottom: 1.5pt solid #c9d6de; padding-bottom: 2pt; page-break-after: avoid; }
h3 { font-family: "黑体", sans-serif; font-size: 13pt; color: #12354a; margin: 13pt 0 4pt; page-break-after: avoid; }
h4 { font-family: "黑体", sans-serif; font-size: 11.5pt; margin: 10pt 0 3pt; }
p { margin: 4pt 0; text-indent: 2em; text-align: justify; }
p.noindent, p.caption, p.formula { text-indent: 0; }
figure { margin: 10pt auto; text-align: center; page-break-inside: avoid; }
figure img { max-width: 100%; max-height: 118mm; }
p.caption { text-align: center; font-size: 9pt; color: #555; margin: 2pt 0 10pt; }
table { border-collapse: collapse; width: 100%; margin: 8pt 0 12pt; font-size: 9pt; page-break-inside: avoid; }
th, td { border: 0.6pt solid #7a8b95; padding: 3pt 4pt; vertical-align: top; }
th { background: #eef4f8; font-weight: bold; }
pre { background: #f4f6f7; border: 0.6pt solid #d0d8dd; padding: 6pt 8pt; font-family: Consolas, monospace; font-size: 8.5pt; white-space: pre-wrap; page-break-inside: avoid; }
code { font-family: Consolas, monospace; font-size: 9.5pt; background: #f2f4f5; padding: 0 1pt; }
p.formula { text-align: center; font-family: "Cambria Math", "宋体", serif; font-style: italic; }
ul, ol { margin: 4pt 0 4pt 1.6em; }
li { margin: 2pt 0; }
hr { display: none; }
</style></head><body>""")

    first_h1 = True
    for b in blocks:
        kind = b[0]
        if kind == "h1":
            if first_h1:
                parts.append('<h1 class="title">%s</h1>' % inline_html(b[1]))
                first_h1 = False
            else:
                parts.append("<h2>%s</h2>" % inline_html(b[1]))
        elif kind == "h2":
            if b[1].startswith("——"):
                parts.append('<p class="subtitle">%s</p>' % inline_html(b[1]))
            else:
                parts.append("<h2>%s</h2>" % inline_html(b[1]))
        elif kind == "h3":
            parts.append("<h3>%s</h3>" % inline_html(b[1]))
        elif kind == "h4":
            parts.append("<h4>%s</h4>" % inline_html(b[1]))
        elif kind == "para":
            txt = b[1]
            if txt.startswith("**作者**") or txt.startswith("**日期**") or txt.startswith("**实验对象**"):
                parts.append('<p class="meta noindent">%s</p>' % inline_html(txt))
            else:
                parts.append("<p>%s</p>" % inline_html(txt))
        elif kind == "quote":
            parts.append("<p><em>%s</em></p>" % inline_html(b[1]))
        elif kind == "bullet":
            parts.append("<ul><li>%s</li></ul>" % inline_html(b[1]))
        elif kind == "number":
            parts.append("<ol><li>%s</li></ol>" % inline_html(b[1]))
        elif kind == "image":
            path = (PAPER_DIR / b[2]).resolve()
            if path.exists():
                parts.append('<figure><img src="%s" alt="%s"></figure>'
                             % (b[2], esc(b[1])))
        elif kind == "caption":
            parts.append('<p class="caption noindent">%s</p>' % inline_html(b[1]))
        elif kind == "table":
            rows = b[1]
            parts.append("<table>")
            for ri, row in enumerate(rows):
                tag = "th" if ri == 0 else "td"
                parts.append("<tr>" + "".join("<%s>%s</%s>" % (tag, inline_html(c), tag)
                                               for c in row) + "</tr>")
            parts.append("</table>")
        elif kind == "code":
            parts.append("<pre>%s</pre>" % esc(b[1]))
        elif kind == "formula":
            parts.append('<p class="formula noindent">%s</p>' % esc(b[1]))
    parts.append("</body></html>")
    HTML.write_text("".join(parts), encoding="utf-8")


def build_pdf():
    if PDF.exists():
        PDF.unlink()
    cmd = [find_edge(), "--headless=new", "--disable-gpu", "--no-first-run",
           "--virtual-time-budget=15000",
           "--no-default-browser-check", "--no-pdf-header-footer",
           "--print-to-pdf=" + str(PDF), "--window-size=1200,1600",
           HTML.as_uri()]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    if not PDF.exists():
        # 兼容旧参数
        cmd[6] = "--print-to-pdf-no-header"
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    return PDF.exists(), (r.stderr or "")[-400:]


def verify_pdf():
    try:
        import pypdf
        reader = pypdf.PdfReader(str(PDF))
        n = len(reader.pages)
        text = reader.pages[0].extract_text() or ""
        return n, text[:80].replace("\n", " ")
    except Exception as e:
        return None, "pypdf unavailable: %s" % e


def main():
    md_text = MD.read_text(encoding="utf-8")
    blocks = parse_md(md_text)
    n_img = build_docx(blocks)
    build_html(blocks)
    ok, err = build_pdf()
    print("blocks:", len(blocks))
    print("docx:", DOCX.name, DOCX.stat().st_size, "B, images:", n_img)
    print("html:", HTML.name, HTML.stat().st_size, "B")
    if ok:
        pages, first = verify_pdf()
        print("pdf:", PDF.name, PDF.stat().st_size, "B, pages:", pages)
        print("pdf first page text head:", first)
    else:
        print("PDF build failed:", err)


if __name__ == "__main__":
    main()
