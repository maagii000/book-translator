"""
DOCX Rebuilder — орчуулгыг эх formatting-тай нь яг хэвээр буцааж оруулна.
Run-д run-аар оруулдаг тул bold/italic/color/font бүгд хадгалагдана.
"""
from docx import Document
from docx.shared import Pt, RGBColor, Inches, Mm
from docx.oxml.ns import qn
from docx.enum.text import WD_BREAK
from lxml import etree
import copy, re
import base64, tempfile, os


MN_FONT = "Noto Sans Mongolian"  # fallback: "Arial Unicode MS"


def build_docx(original_path: str, doc_data: dict, output_path: str):
    doc = Document(original_path)
    translated = doc_data.get("translated_segments", {})
    structure = doc_data.get("structure", [])

    # paragraph index → structure map
    para_map = {
        item["index"]: item
        for item in structure
        if item["type"] == "paragraph"
    }

    for i, para in enumerate(doc.paragraphs):
        if i not in para_map:
            continue
        struct = para_map[i]
        runs_info = struct.get("runs", [])

        # Харгалзах runs-ийг олох
        para_runs = [r for r in para.runs if r.text]
        run_ptr = 0

        for run_info in runs_info:
            seg_id = run_info.get("seg_id")
            if seg_id is None:
                run_ptr += 1
                continue

            if run_ptr < len(para_runs):
                run = para_runs[run_ptr]
                new_text = translated.get(seg_id, run.text)

                # Монгол фонт inject (хэрэв эхийн фонт монгол дэмждэггүй бол)
                run.text = new_text
                if not run.font.name or not supports_mongolian(run.font.name):
                    run.font.name = MN_FONT
                    # East Asia font-ыг ч тохируулна
                    rPr = run._r.get_or_add_rPr()
                    rFonts = rPr.find(qn("w:rFonts"))
                    if rFonts is None:
                        rFonts = etree.SubElement(rPr, qn("w:rFonts"))
                    rFonts.set(qn("w:eastAsia"), MN_FONT)

                run_ptr += 1

    # Tables
    table_structs = [item for item in structure if item["type"] == "table"]
    for tbl_struct in table_structs:
        tbl_idx = tbl_struct.get("tbl_index", 0)
        if tbl_idx >= len(doc.tables):
            continue
        table = doc.tables[tbl_idx]
        cells_data = tbl_struct.get("cells", [])

        for row_data in cells_data:
            for cell_data in row_data:
                row_idx = cell_data["row"]
                col_idx = cell_data["col"]
                seg_ids = cell_data.get("seg_ids", [])
                if not seg_ids:
                    continue
                try:
                    cell = table.rows[row_idx].cells[col_idx]
                    seg_id = seg_ids[0]
                    new_text = translated.get(seg_id, cell_data["text"])
                    # Нүдний бүх paragraph-ийг шинэчлэнэ
                    if cell.paragraphs:
                        p = cell.paragraphs[0]
                        for run in p.runs:
                            run.text = ""
                        if p.runs:
                            p.runs[0].text = new_text
                            if not supports_mongolian(p.runs[0].font.name or ""):
                                p.runs[0].font.name = MN_FONT
                        else:
                            run = p.add_run(new_text)
                            run.font.name = MN_FONT
                except (IndexError, Exception):
                    pass

    doc.save(output_path)


def supports_mongolian(font_name: str) -> bool:
    """Монгол текст дэмжих фонтуудын жагсаалт."""
    mn_fonts = {
        "noto sans mongolian", "mongolian baiti", "arial unicode ms",
        "microsoft himalaya", "times new roman", "arial", "calibri",
    }
    return font_name.lower() in mn_fonts


def build_from_ocr(doc_data: dict, output_path: str):
    doc = Document()
    
    section = doc.sections[0]
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    section.left_margin = Mm(25)
    section.right_margin = Mm(25)
    section.top_margin = Mm(25)
    section.bottom_margin = Mm(20)
    
    style_normal = doc.styles["Normal"]
    style_normal.font.name = "Georgia"
    style_normal.font.size = Pt(12)
    style_normal.paragraph_format.space_after = Pt(10)
    style_normal.paragraph_format.line_spacing = 1.15
    
    style_h1 = doc.styles["Heading 1"]
    style_h1.font.name = "Georgia"
    style_h1.font.size = Pt(18)
    style_h1.font.bold = True
    style_h1.paragraph_format.space_before = Pt(16)
    style_h1.paragraph_format.space_after = Pt(8)

    translated = doc_data.get("translated_segments", {})
    segments = doc_data.get("segments", [])
    
    last_page = 0
    for seg in segments:
        seg_id = seg.get("id")
        text = translated.get(seg_id, seg.get("text", "")).strip()
        if not text:
            continue
            
        page_num = seg.get("page_num", 0)
        if page_num > last_page:
            p = doc.add_paragraph()
            p.add_run().add_break(WD_BREAK.PAGE)
            last_page = page_num
            
        is_heading = seg.get("is_heading", False)
        word_count = len(text.split())
        font_name = seg.get("font_name", "Georgia")
        font_size = seg.get("font_size", 12)
        
        if is_heading and (word_count <= 5 or text.isupper()):
            p = doc.add_paragraph(style="Heading 1")
            run = p.add_run(text)
            run.bold = True
            run.font.name = font_name
            run.font.size = Pt(font_size * 1.5)
        elif is_heading:
            p = doc.add_paragraph(style="Heading 1")
            run = p.add_run(text)
            run.bold = True
            run.font.name = font_name
            run.font.size = Pt(font_size * 1.3)
        elif text.startswith("Author Note:") or text.startswith("Advanced Note:"):
            p = doc.add_paragraph(style="Normal")
            run = p.add_run(text)
            run.italic = True
            run.font.color.rgb = RGBColor(0, 107, 255)
            run.font.size = Pt(max(10, font_size - 1))
        elif len(text) >= 2 and text[0].isdigit() and text[1] in ").":
            p = doc.add_paragraph(style="Normal")
            p.paragraph_format.left_indent = Pt(18)
            run = p.add_run(text)
            run.font.name = font_name
            run.font.size = Pt(font_size)
        else:
            p = doc.add_paragraph(style="Normal")
            run = p.add_run(text)
            run.font.name = font_name
            run.font.size = Pt(font_size)

    pages = doc_data.get("pages", [])
    for page in pages:
        for img in page.get("images", []):
            if img.get("is_background"):
                continue
            b64_data = img.get("b64")
            if not b64_data:
                continue
            
            try:
                img_bytes = base64.b64decode(b64_data)
                fd, temp_path = tempfile.mkstemp(suffix=".png")
                with os.fdopen(fd, "wb") as f:
                    f.write(img_bytes)
                
                doc.add_picture(temp_path, width=Inches(5))
                doc.add_paragraph()
                os.remove(temp_path)
            except Exception as e:
                print(f"Error adding image: {e}")
                
    doc.save(output_path)

