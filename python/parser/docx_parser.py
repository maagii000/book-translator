"""
DOCX Parser — paragraph, run, font, table, image, spacing бүгдийг задална.
"""
from docx import Document
from docx.shared import Pt, RGBColor
from docx.oxml.ns import qn
import base64, io, copy
from lxml import etree


def parse_docx(path: str) -> dict:
    doc = Document(path)
    segments = []  # {id, text, context} — орчуулах текстүүд
    structure = []  # бүтэн бүтэц — rebuild-д ашиглана

    seg_id = 0

    for i, para in enumerate(doc.paragraphs):
        full_text = para.text.strip()
        if not full_text:
            structure.append({"type": "empty_para", "index": i})
            continue

        # Paragraph-ийн formatting
        para_fmt = extract_para_format(para)
        runs_info = []

        for run in para.runs:
            if not run.text:
                continue
            run_fmt = extract_run_format(run)
            runs_info.append({
                "text": run.text,
                "format": run_fmt,
                "seg_id": seg_id if run.text.strip() else None,
            })
            if run.text.strip():
                segments.append({
                    "id": seg_id,
                    "text": run.text,
                    "context": full_text[:200],
                    "is_heading": para.style.name.startswith("Heading"),
                    "style_name": para.style.name,
                })
                seg_id += 1

        structure.append({
            "type": "paragraph",
            "index": i,
            "para_format": para_fmt,
            "runs": runs_info,
            "style_name": para.style.name,
            "full_text": full_text,
        })

    # Tables
    for tbl_idx, table in enumerate(doc.tables):
        tbl_segments = []
        tbl_cells = []
        for row_idx, row in enumerate(table.rows):
            row_cells = []
            for cell_idx, cell in enumerate(row.cells):
                cell_text = cell.text.strip()
                cell_segs = []
                if cell_text:
                    segments.append({
                        "id": seg_id,
                        "text": cell_text,
                        "context": f"Table cell [{row_idx},{cell_idx}]",
                        "is_heading": False,
                        "style_name": "Table",
                    })
                    cell_segs.append(seg_id)
                    seg_id += 1
                row_cells.append({
                    "text": cell_text,
                    "seg_ids": cell_segs,
                    "row": row_idx,
                    "col": cell_idx,
                })
            tbl_cells.append(row_cells)

        structure.append({
            "type": "table",
            "tbl_index": tbl_idx,
            "cells": tbl_cells,
        })

    return {"segments": segments, "structure": structure}


def extract_para_format(para) -> dict:
    fmt = {}
    pf = para.paragraph_format
    try:
        fmt["alignment"] = str(para.alignment) if para.alignment else None
        fmt["space_before"] = pf.space_before.pt if pf.space_before else None
        fmt["space_after"] = pf.space_after.pt if pf.space_after else None
        fmt["line_spacing"] = float(pf.line_spacing) if pf.line_spacing else None
        fmt["left_indent"] = pf.left_indent.pt if pf.left_indent else None
        fmt["right_indent"] = pf.right_indent.pt if pf.right_indent else None
        fmt["first_line_indent"] = pf.first_line_indent.pt if pf.first_line_indent else None
        fmt["keep_together"] = pf.keep_together
        fmt["keep_with_next"] = pf.keep_with_next
    except Exception:
        pass
    return fmt


def extract_run_format(run) -> dict:
    fmt = {}
    try:
        fmt["bold"] = run.bold
        fmt["italic"] = run.italic
        fmt["underline"] = run.underline
        fmt["strike"] = run.font.strike
        fmt["font_name"] = run.font.name
        fmt["font_size"] = run.font.size.pt if run.font.size else None
        fmt["color"] = run.font.color.rgb.__str__() if run.font.color and run.font.color.type else None
        fmt["highlight_color"] = str(run.font.highlight_color) if run.font.highlight_color else None
        fmt["all_caps"] = run.font.all_caps
        fmt["small_caps"] = run.font.small_caps
        fmt["superscript"] = run.font.superscript
        fmt["subscript"] = run.font.subscript
    except Exception:
        pass
    return fmt
