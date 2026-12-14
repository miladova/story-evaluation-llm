#!/usr/bin/env python3
"""Build Everything-She-Buried.pdf from novel/chapter-*.md.

A5 book design: cover, blurb + content warning, TOC with page numbers,
running heads, folios, PDF outline bookmarks. Synthesizes italic variants
of DejaVu (the system ships no italic files).
"""
import glob, math, os, re, sys

from fontTools.misc.transform import Transform
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A5
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont as RLFont
from reportlab.platypus import (BaseDocTemplate, Frame, HRFlowable,
                                NextPageTemplate, PageBreak, PageTemplate,
                                Paragraph, Spacer)
from reportlab.platypus.tableofcontents import TableOfContents

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "Everything-She-Buried.pdf")
FONT_SRC = "/usr/share/fonts/truetype/dejavu"
FONT_GEN = "/tmp/novel-pdf-fonts"

# ---------------------------------------------------------------- fonts ----
def synthesize_italic(src_name, dst_path, slant_deg=11.0):
    """Shear a TrueType font to make a matching oblique."""
    font = TTFont(os.path.join(FONT_SRC, src_name))
    glyf = font["glyf"]
    try:
        glyf.ensureDecompiled()
    except Exception:
        pass
    glyph_set = font.getGlyphSet()
    shear = math.tan(math.radians(slant_deg))
    xform = Transform(1, 0, shear, 1, 0, 0)
    for name in font.getGlyphOrder():
        pen = TTGlyphPen(glyph_set)
        glyph_set[name].draw(TransformPen(pen, xform))
        new_glyph = pen.glyph()
        try:
            glyf.glyphs[name] = new_glyph
        except AttributeError:
            glyf[name] = new_glyph
    font["head"].macStyle |= 0x02
    if "OS/2" in font:
        os2 = font["OS/2"]
        os2.fsSelection = (os2.fsSelection & ~0x40) | 0x01
    if "post" in font:
        font["post"].italicAngle = -slant_deg
    font.save(dst_path)


def register_fonts():
    os.makedirs(FONT_GEN, exist_ok=True)
    pdfmetrics.registerFont(RLFont("Serif", os.path.join(FONT_SRC, "DejaVuSerif.ttf")))
    pdfmetrics.registerFont(RLFont("Serif-Bold", os.path.join(FONT_SRC, "DejaVuSerif-Bold.ttf")))
    pdfmetrics.registerFont(RLFont("Sans", os.path.join(FONT_SRC, "DejaVuSans.ttf")))
    pdfmetrics.registerFont(RLFont("Sans-Bold", os.path.join(FONT_SRC, "DejaVuSans-Bold.ttf")))
    italic_ok = True
    for src, gen in (("DejaVuSerif.ttf", "DejaVuSerif-Italic.ttf"),
                     ("DejaVuSerif-Bold.ttf", "DejaVuSerif-BoldItalic.ttf")):
        dst = os.path.join(FONT_GEN, gen)
        if not os.path.exists(dst):
            try:
                synthesize_italic(src, dst)
            except Exception as exc:  # pragma: no cover
                print("italic synthesis failed:", exc, file=sys.stderr)
                italic_ok = False
                break
        if not os.path.exists(dst):
            italic_ok = False
            break
    if italic_ok:
        pdfmetrics.registerFont(RLFont("Serif-Oblique", os.path.join(FONT_GEN, "DejaVuSerif-Italic.ttf")))
        pdfmetrics.registerFont(RLFont("Serif-BoldOblique", os.path.join(FONT_GEN, "DejaVuSerif-BoldItalic.ttf")))
        pdfmetrics.registerFontFamily(
            "Serif", normal="Serif", bold="Serif-Bold",
            italic="Serif-Oblique", boldItalic="Serif-BoldOblique")
    else:
        pdfmetrics.registerFontFamily(
            "Serif", normal="Serif", bold="Serif-Bold",
            italic="Serif", boldItalic="Serif-Bold")
    pdfmetrics.registerFontFamily(
        "Sans", normal="Sans", bold="Sans-Bold", italic="Sans", boldItalic="Sans-Bold")
    return italic_ok

# ------------------------------------------------------------- parsing ----
def md_inline(text):
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = re.sub(r"\*\*\*(.+?)\*\*\*", r"<b><i>\1</i></b>", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"<i>\1</i>", text)
    return text


def parse_chapter(path):
    with open(path, encoding="utf-8") as fh:
        lines = fh.read().split("\n")
    head = lines[0].lstrip("# ").strip()          # CHAPTER ONE
    title = lines[1].lstrip("# ").strip()         # The Streets Are Sealed
    body = "\n".join(lines[2:])
    blocks, cur = [], []
    for line in body.split("\n"):
        if line.strip() == "":
            if cur:
                blocks.append(cur)
                cur = []
        else:
            cur.append(line)
    if cur:
        blocks.append(cur)
    return head, title, blocks

# -------------------------------------------------------------- styles ----
def make_styles():
    body = ParagraphStyle(
        "Body", fontName="Serif", fontSize=10.5, leading=15.4,
        alignment=TA_JUSTIFY, firstLineIndent=13, spaceAfter=0,
        textColor=colors.black, splitLongWords=1)
    body_first = ParagraphStyle("BodyFirst", parent=body, firstLineIndent=0)
    quote = ParagraphStyle(
        "Quote", parent=body, fontName="Serif-Oblique", firstLineIndent=0,
        leftIndent=16, rightIndent=16, spaceBefore=5, spaceAfter=5,
        alignment=TA_JUSTIFY)
    scene = ParagraphStyle(
        "Scene", parent=body, firstLineIndent=0, alignment=TA_CENTER,
        spaceBefore=10, spaceAfter=10, fontSize=10.5, textColor=colors.HexColor("#444444"))
    chapter_num = ParagraphStyle(
        "ChapterNum", fontName="Sans", fontSize=10, leading=14,
        alignment=TA_LEFT, textColor=colors.HexColor("#555555"),
        spaceBefore=0, spaceAfter=0)
    chapter_title = ParagraphStyle(
        "ChapterTitle", fontName="Sans-Bold", fontSize=19, leading=24,
        alignment=TA_LEFT, spaceBefore=4, spaceAfter=2)
    h1 = ParagraphStyle(
        "H1", fontName="Sans-Bold", fontSize=17, leading=22,
        alignment=TA_LEFT, spaceBefore=0, spaceAfter=14)
    cover_title = ParagraphStyle(
        "CoverTitle", fontName="Sans-Bold", fontSize=38, leading=46,
        alignment=TA_CENTER, textColor=colors.black)
    cover_sub = ParagraphStyle(
        "CoverSub", fontName="Serif-Oblique", fontSize=13, leading=18,
        alignment=TA_CENTER, textColor=colors.HexColor("#333333"))
    cover_meta = ParagraphStyle(
        "CoverMeta", fontName="Sans", fontSize=9, leading=14,
        alignment=TA_CENTER, textColor=colors.HexColor("#555555"))
    blurb = ParagraphStyle(
        "Blurb", fontName="Serif", fontSize=11, leading=17,
        alignment=TA_JUSTIFY, firstLineIndent=0, spaceAfter=10)
    blurb_quote = ParagraphStyle(
        "BlurbQuote", parent=blurb, fontName="Serif-Oblique",
        leftIndent=18, rightIndent=18, spaceBefore=6, spaceAfter=14)
    warn = ParagraphStyle(
        "Warn", fontName="Serif", fontSize=9.5, leading=15,
        alignment=TA_JUSTIFY, firstLineIndent=0, spaceAfter=8,
        textColor=colors.HexColor("#333333"))
    toc_l0 = ParagraphStyle(
        "TOC0", fontName="Sans", fontSize=10, leading=17,
        firstLineIndent=0, spaceBefore=2, textColor=colors.black)
    return dict(body=body, body_first=body_first, quote=quote, scene=scene,
                chapter_num=chapter_num, chapter_title=chapter_title, h1=h1,
                cover_title=cover_title, cover_sub=cover_sub, cover_meta=cover_meta,
                blurb=blurb, blurb_quote=blurb_quote, warn=warn, toc_l0=toc_l0)

# --------------------------------------------------------------- doc ------
class NovelDoc(BaseDocTemplate):
    current_header = None

    def afterFlowable(self, flowable):
        toc_text = getattr(flowable, "toc_text", None)
        if toc_text:
            self.notify("TOCEntry", (0, toc_text, self.page))
            self.current_header = getattr(flowable, "chapter_header", None)
            key = getattr(flowable, "bookmark_key", None)
            if key:
                self.canv.bookmarkPage(key)
                self.canv.addOutlineEntry(toc_text, key, 0, 0)


def decorate_body(canvas, doc):
    canvas.saveState()
    page = canvas.getPageNumber()
    header = getattr(doc, "current_header", None)
    if header:
        canvas.setFont("Sans", 7.5)
        canvas.setFillColor(colors.HexColor("#555555"))
        if page % 2 == 0:
            canvas.drawCentredString(A5[0] / 2, A5[1] - 11 * mm, "EVERYTHING SHE BURIED")
        else:
            canvas.drawCentredString(A5[0] / 2, A5[1] - 11 * mm, header[:70])
    canvas.setFont("Sans", 8.5)
    canvas.setFillColor(colors.HexColor("#333333"))
    canvas.drawCentredString(A5[0] / 2, 10 * mm, str(page))
    canvas.restoreState()


# --------------------------------------------------------------- build ----
BLURB = ("Warsaw, 1943. During a German roundup, a woman's nine-year-old "
         "daughter is seized — and the officer in charge is the woman's former "
         "fiancé from Munich, a man who never knew she carried his child. To "
         "save her daughter, she must enter his world as a governess, living "
         "ten metres from the man she abandoned and the wife she displaced, "
         "carrying a secret that could free them or destroy them all.")
WARNING = ("This novel contains unfiltered period dialogue (including "
           "period-typical slurs in characters' mouths), graphic and unflinching "
           "violence, dark psychological themes, and explicit open-door romance "
           "between adults.")


def build():
    italic_ok = register_fonts()
    st = make_styles()

    frame = Frame(17 * mm, 18 * mm, A5[0] - 34 * mm, A5[1] - 38 * mm,
                  id="body", leftPadding=0, rightPadding=0,
                  topPadding=0, bottomPadding=0)
    doc = NovelDoc(
        OUT, pagesize=A5,
        title="Everything She Buried",
        author="a novel",
        subject="Adult Historical Fiction — Warsaw, 1943–1945",
        leftMargin=17 * mm, rightMargin=17 * mm,
        topMargin=18 * mm, bottomMargin=18 * mm)
    front_frame = Frame(20 * mm, 20 * mm, A5[0] - 40 * mm, A5[1] - 40 * mm,
                        id="front", leftPadding=0, rightPadding=0,
                        topPadding=0, bottomPadding=0)
    doc.addPageTemplates([
        PageTemplate(id="front", frames=[front_frame]),
        PageTemplate(id="body", frames=[frame], onPageEnd=decorate_body),
    ])

    story = []

    # --- cover ---
    story += [
        Spacer(1, 52 * mm),
        Paragraph("EVERYTHING", st["cover_title"]),
        Paragraph("SHE BURIED", st["cover_title"]),
        Spacer(1, 8 * mm),
        HRFlowable(width="40%", thickness=0.7, color=colors.HexColor("#666666"),
                   spaceBefore=0, spaceAfter=8 * mm, hAlign="CENTER"),
        Paragraph("A novel of Warsaw, 1943–1945", st["cover_sub"]),
        Spacer(1, 4 * mm),
        Paragraph("Adult Historical Fiction &nbsp;·&nbsp; 18+/Mature", st["cover_meta"]),
        Spacer(1, 90 * mm),
        Paragraph("Twenty chapters", st["cover_meta"]),
        PageBreak(),
    ]

    # --- blurb + warning ---
    story += [
        Paragraph("THE STORY", st["h1"]),
        Paragraph(BLURB, st["blurb"]),
        Spacer(1, 6 * mm),
        Paragraph("CONTENT WARNING", st["h1"]),
        Paragraph(WARNING, st["warn"]),
        PageBreak(),
    ]

    # --- contents ---
    toc = TableOfContents()
    toc.levelStyles = [st["toc_l0"]]
    toc.dotsMinLevel = 0
    story += [Paragraph("CONTENTS", st["h1"]), toc,
              NextPageTemplate("body"), PageBreak()]

    # --- chapters ---
    chapter_files = sorted(glob.glob(os.path.join(HERE, "chapter-*.md")))
    for idx, path in enumerate(chapter_files):
        if idx > 0:
            story.append(PageBreak())
        head, title, blocks = parse_chapter(path)
        num = f"{idx + 1}. {title}"
        story.append(Paragraph(head.upper(), st["chapter_num"]))
        title_p = Paragraph(md_inline(title), st["chapter_title"])
        title_p.toc_text = num
        title_p.chapter_header = title
        title_p.bookmark_key = "chapter-%02d" % (idx + 1)
        story += [
            title_p,
            HRFlowable(width="30%", thickness=0.6,
                       color=colors.HexColor("#888888"),
                       spaceBefore=5, spaceAfter=11, hAlign="LEFT"),
        ]
        first = True
        for block in blocks:
            text = "\n".join(block).strip()
            if text == "---":
                story.append(Paragraph("• • •", st["scene"]))
                first = True
                continue
            if text.startswith(">"):
                quoted = " ".join(l.lstrip(">").strip() for l in block if l.strip())
                story.append(Paragraph(md_inline(quoted), st["quote"]))
                continue
            para = " ".join(l.strip() for l in block if l.strip())
            if para.startswith("- "):
                para = "• " + para[2:]
            style = st["body_first"] if first else st["body"]
            story.append(Paragraph(md_inline(para), style))
            first = False

    doc.multiBuild(story)
    size = os.path.getsize(OUT)
    print(f"OK {OUT}  ({size/1024/1024:.2f} MB)  italics={'synthesized' if italic_ok else 'FALLBACK'}")
    return 0


if __name__ == "__main__":
    sys.exit(build())
