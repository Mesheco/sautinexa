"""Writes the sermon document as a PDF.

The font is Gentium Plus, which has the letters of African languages, such as the ũ in Ngũgĩ. It is
stored inside each PDF, so the file looks the same on every computer.
"""

from functools import cache
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate

from app.sermons.document import SermonDocument

FONTS = Path(__file__).with_name("fonts")
PLAIN, BOLD = "GentiumPlus", "GentiumPlus-Bold"
INK, QUIET = HexColor("#1d2522"), HexColor("#5b6862")
MARGIN = 2.3 * cm


@cache
def styles() -> dict[str, ParagraphStyle]:
    for name, file in ((PLAIN, "GentiumPlus-Regular.ttf"), (BOLD, "GentiumPlus-Bold.ttf")):
        pdfmetrics.registerFont(TTFont(name, FONTS / file))

    def style(name: str, size: float, before: float, after: float, **more) -> ParagraphStyle:
        look = {
            "fontName": PLAIN,
            "bulletFontName": PLAIN,
            "textColor": INK,
            "leading": size * 1.4,
            **more,
        }
        return ParagraphStyle(name, fontSize=size, spaceBefore=before, spaceAfter=after, **look)

    return {
        "title": style("title", 24, 0, 8, fontName=BOLD, leading=29),
        "details": style("details", 11.5, 0, 1),
        "heading": style("heading", 15, 18, 6, fontName=BOLD, keepWithNext=True),
        "passage": style("passage", 12, 9, 3, fontName=BOLD, keepWithNext=True),
        "note": style("note", 9.5, 2, 6, textColor=QUIET, keepWithNext=True),
        "text": style("text", 11.5, 0, 6),
        "point": style("point", 11.5, 0, 4, leftIndent=14, bulletIndent=2),
        "verse": style("verse", 11.5, 0, 3, leftIndent=14),
        "line": style("line", 11.5, 0, 5, leftIndent=40, bulletIndent=0),
    }


def write_pdf(sermon: SermonDocument) -> bytes:
    looks = styles()

    def paragraph(block) -> Paragraph:
        text = escape(block.text)
        bullet = {"point": "•", "line": block.lead}.get(block.kind)
        if block.kind == "verse":
            text = f'<font size="8.5" color="{QUIET.hexval()}">{block.lead}</font> {text}'
        return Paragraph(text, looks[block.kind], bulletText=bullet)

    def footer(canvas, _document) -> None:
        canvas.setFont(PLAIN, 9)
        canvas.setFillColor(QUIET)
        words = f"{sermon.church}, page {canvas.getPageNumber()}"
        canvas.drawCentredString(A4[0] / 2, 1.2 * cm, words)

    file = BytesIO()
    SimpleDocTemplate(
        file,
        pagesize=A4,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=MARGIN,
        bottomMargin=MARGIN,
        title=sermon.title,
        author=sermon.author,
    ).build([paragraph(block) for block in sermon.blocks], onFirstPage=footer, onLaterPages=footer)
    return file.getvalue()
