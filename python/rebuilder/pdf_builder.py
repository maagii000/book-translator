"""
PDF Rebuilder v3 — OCR + overlay арга.
- Scan PDF: эх зургийг background болгож, монгол текстийг дээр нь overlay хийнэ
- Text PDF: эх хуудсыг зураг болгож текстийг солино
"""
import fitz
import os
import base64
from pathlib import Path

FONTS_DIR = Path(__file__).parent.parent / "fonts"
MN_FONT_PATH = FONTS_DIR / "NotoSansMongolian-Regular.ttf"
FALLBACK_FONTS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "C:/Windows/Fonts/calibri.ttf",
]

def get_font_path():
    if MN_FONT_PATH.exists():
        return str(MN_FONT_PATH)
    for p in FALLBACK_FONTS:
        if os.path.exists(p):
            return p
    return None

def build_pdf(doc_data: dict, output_path: str, original_path: str = None):
    translated = doc_data.get("translated_segments", {})
    pages_data = doc_data.get("pages", [])
    font_path = get_font_path()
    out = fitz.open()

    # Эх PDF байвал ашиглана
    src = None
    if original_path and os.path.exists(original_path):
        src = fitz.open(original_path)

    for page_idx, page_data in enumerate(pages_data):
        pw = page_data.get("width", 595)
        ph = page_data.get("height", 842)
        is_ocr = page_data.get("is_ocr", False)
        new_page = out.new_page(width=pw, height=ph)

        if is_ocr:
            # OCR хуудас: эх зургийг background болгоно, дараа нь цагаан overlay + монгол текст
            bg_images = [img for img in page_data.get("images", []) if img.get("is_background")]
            if bg_images:
                img_bytes = base64.b64decode(bg_images[0]["b64"])
                new_page.insert_image(fitz.Rect(0, 0, pw, ph), stream=img_bytes)

            # Цагаан хагас-тунгалаг давхарга — эх текстийг бүдгэрүүлнэ
            # (зураг дэвсгэр хэвээр харагдаж, орчуулга уншигдана)
            shape = new_page.new_shape()
            shape.draw_rect(fitz.Rect(0, 0, pw, ph))
            shape.finish(color=None, fill=(1, 1, 1), fill_opacity=0.82)
            shape.commit()

        else:
            # Текст PDF: эх хуудсыг зураг болгоно
            if src and page_idx < len(src):
                src_page = src[page_idx]
                pix = src_page.get_pixmap(matrix=fitz.Matrix(2.0, 2.0), alpha=False)
                new_page.insert_image(fitz.Rect(0, 0, pw, ph), stream=pix.tobytes("png"))

        # Монгол текст оруулна
        _insert_translated_text(new_page, page_data, translated, font_path, ph, is_ocr)

    if src:
        src.close()

    out.save(output_path, garbage=4, deflate=True)
    out.close()


def _insert_translated_text(page, page_data, translated, font_path, ph, is_ocr):
    for block in page_data.get("blocks", []):
        if block["type"] != "text":
            continue
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                seg_id = span.get("seg_id")
                if seg_id is None:
                    continue
                text = translated.get(seg_id, "")
                if not text or not text.strip():
                    continue

                fmt = span.get("format", {})
                font_size = fmt.get("size", 12)
                bbox = span.get("bbox", [50, 100, 500, 114])
                x0, y0, x1, y1 = bbox
                bold = fmt.get("bold", False)

                if not is_ocr:
                    # Text PDF: эх текстийг цагаан box-оор нуух
                    page.draw_rect(fitz.Rect(x0-1, y0-1, x1+1, y1+1),
                                   color=(1,1,1), fill=(1,1,1))

                # Өнгө
                ci = fmt.get("color", 0)
                if is_ocr:
                    tc = (0.05, 0.05, 0.05)  # OCR: харанхуй хар
                else:
                    tc = (((ci>>16)&0xFF)/255, ((ci>>8)&0xFF)/255, (ci&0xFF)/255)
                    if tc == (1.0, 1.0, 1.0):
                        tc = (0.1, 0.1, 0.1)

                insert_pt = fitz.Point(x0, y1 - 1)
                adjusted_size = font_size * (0.88 if is_ocr else 0.90)

                try:
                    if font_path:
                        page.insert_text(insert_pt, text,
                                         fontsize=adjusted_size,
                                         fontfile=font_path,
                                         fontname="mn",
                                         color=tc)
                    else:
                        page.insert_text(insert_pt, text,
                                         fontsize=adjusted_size,
                                         color=tc)
                except Exception:
                    try:
                        page.insert_text(insert_pt, text,
                                         fontsize=adjusted_size,
                                         color=tc)
                    except Exception:
                        pass
