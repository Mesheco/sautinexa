"""Writes the sermon document as a Word file."""

from io import BytesIO

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from app.sermons.document import SermonDocument

INK, QUIET = RGBColor(0x1D, 0x25, 0x22), RGBColor(0x5B, 0x68, 0x62)
STYLES = {
    "title": "Title",
    "heading": "Heading 1",
    "passage": "Heading 2",
    "point": "List Bullet",
}
# Word checks the spelling of each paragraph in its own language.
LANGUAGES = {"en": "en-GB", "sw": "sw-KE"}


def set_style(document, name: str, size: float, before: float, after: float, bold: bool) -> None:
    style = document.styles[name]
    style.font.name, style.font.size, style.font.bold = "Calibri", Pt(size), bold
    style.font.color.rgb = INK
    fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
    for part in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        fonts.attrib.pop(qn(f"w:{part}"), None)  # these would win over the name above
    style.paragraph_format.space_before = Pt(before)
    style.paragraph_format.space_after = Pt(after)


def add_page_number(paragraph) -> None:
    for kind, text in (("begin", None), (None, "PAGE"), ("end", None)):
        element = OxmlElement("w:fldChar" if kind else "w:instrText")
        if kind:
            element.set(qn("w:fldCharType"), kind)
        else:
            element.text = text
        paragraph.add_run()._r.append(element)


def write_word(sermon: SermonDocument) -> bytes:
    document = Document()
    document.core_properties.title = sermon.title
    document.core_properties.author = sermon.author
    document.core_properties.comments = ""
    page = document.sections[0]
    page.page_width, page.page_height = Cm(21), Cm(29.7)
    page.left_margin = page.right_margin = page.top_margin = page.bottom_margin = Cm(2.3)
    set_style(document, "Normal", 11, 0, 6, False)
    set_style(document, "Title", 24, 0, 6, True)
    set_style(document, "Heading 1", 15, 18, 6, True)
    set_style(document, "Heading 2", 12, 10, 3, True)
    set_style(document, "List Bullet", 11, 0, 4, False)
    for border in document.styles["Title"].element.iter(qn("w:pBdr")):
        border.getparent().remove(border)
        break

    for block in sermon.blocks:
        paragraph = document.add_paragraph(style=STYLES.get(block.kind, "Normal"))
        if block.lead:
            lead = paragraph.add_run(block.lead + ("\t" if block.kind == "line" else " "))
            lead.font.size, lead.font.color.rgb = Pt(9), QUIET
        run = paragraph.add_run(block.text)
        language = OxmlElement("w:lang")
        language.set(qn("w:val"), LANGUAGES[block.language])
        run._r.get_or_add_rPr().append(language)
        layout = paragraph.paragraph_format
        if block.kind == "details":
            layout.space_after = Pt(1)
        elif block.kind == "note":
            run.font.size, run.font.color.rgb = Pt(9), QUIET
            layout.keep_with_next = True
        elif block.kind == "line":
            layout.left_indent, layout.first_line_indent = Cm(1.4), Cm(-1.4)
            layout.tab_stops.add_tab_stop(Cm(1.4))
        elif block.kind == "verse":
            layout.left_indent, layout.space_after = Cm(0.6), Pt(3)

    footer = page.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer.add_run(f"{sermon.church}, page ")
    add_page_number(footer)
    for run in footer.runs:
        run.font.size, run.font.color.rgb = Pt(9), QUIET
    file = BytesIO()
    document.save(file)
    return file.getvalue()
