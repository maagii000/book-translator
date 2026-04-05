"""
PDF Parser v2 — OCR дэмжих хувилбар.
Хэрэв PDF нь зураг байвал (scan) Claude Vision API ашиглан текст гаргана.
"""
import fitz
import base64
import os
import time
from openai import OpenAI
from concurrent.futures import ThreadPoolExecutor

client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

def _fetch_ocr_for_image(img_b64: str, page_num: int) -> str:
    for attempt in range(3):
        try:
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                max_tokens=4000,
                messages=[{
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{img_b64}",
                                "detail": "high"
                            }
                        },
                        {
                            "type": "text",
                            "text": "Extract all text from this book page exactly as written. Mark chapter titles or headings with ### prefix. Separate paragraphs with a blank line. Return only the extracted text, nothing else."
                        }
                    ]
                }]
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            if attempt == 2:
                print(f"OCR алдаа P{page_num+1}: {e}", flush=True)
                return ""
            time.sleep(2)


def parse_pdf(path: str, progress_cb=None) -> dict:
    doc = fitz.open(path)
    segments = []
    pages_data = []
    seg_id = 0
    total_pages = len(doc)

    print(f"📄 [PDF Parser] Нийт {total_pages} хуудсыг зэрэгцүүлж задалж байна...", flush=True)
    images = []
    page_dimensions = []
    for page_num, page in enumerate(doc):
        if progress_cb and page_num % 2 == 0:
            progress_cb(page_num, total_pages * 2, f"Хуудас бэлтгэж байна... ({page_num}/{total_pages})")
            
        pix = page.get_pixmap(matrix=fitz.Matrix(200/72, 200/72))
        img_bytes = pix.tobytes("png")
        img_b64 = base64.standard_b64encode(img_bytes).decode()
        images.append(img_b64)
        page_dimensions.append((page.rect.width, page.rect.height))
    doc.close()

    extracted_texts = [""] * total_pages
    completed_pages = 0

    def _process_wrapper(i, img_b64):
        nonlocal completed_pages
        res = _fetch_ocr_for_image(img_b64, i)
        completed_pages += 1
        msg = f"Хуудаснаас текст уншиж байна... ({completed_pages}/{total_pages})"
        if progress_cb:
            progress_cb(total_pages + completed_pages, total_pages * 2, msg)
        print(f"📄 [PDF Parser] {msg} [Зэрэгцүүлсэн]", flush=True)
        return i, res

    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = [executor.submit(_process_wrapper, i, img_b64) for i, img_b64 in enumerate(images)]
        for future in futures:
            i, res = future.result()
            extracted_texts[i] = res

    for page_num, extracted_text in enumerate(extracted_texts):
        # өндөр нарийвчлалтай scan analyzr хийж фонт, size-г авах
        default_font = "Georgia"
        default_size = 12
        try:
            fonts = {}
            sizes = {}
            blocks = doc[page_num].get_text("dict").get("blocks", [])
            for b in blocks:
                if b["type"] == 0:
                    for l in b.get("lines", []):
                        for s in l.get("spans", []):
                            f = s.get("font", "Georgia")
                            sz = s.get("size", 12)
                            txt_len = len(s.get("text", ""))
                            fonts[f] = fonts.get(f, 0) + txt_len
                            sizes[sz] = sizes.get(sz, 0) + txt_len
            if fonts:
                best_font = max(fonts.items(), key=lambda x: x[1])[0]
                if "Arial" in best_font or "Helvetica" in best_font: default_font = "Arial"
                elif "Times" in best_font: default_font = "Times New Roman"
                elif "Calibri" in best_font: default_font = "Calibri"
                elif "Courier" in best_font: default_font = "Courier New"
                elif "Minion" in best_font: default_font = "Minion Pro"
                elif "Garamond" in best_font: default_font = "Garamond"
                elif "Cambria" in best_font: default_font = "Cambria"
            if sizes:
                default_size = max(sizes.items(), key=lambda x: x[1])[0]
        except Exception:
            pass

        paragraphs = [p.strip() for p in extracted_text.split("\n\n") if p.strip()]
        page_seg_ids = []
        for i, paragraph in enumerate(paragraphs):
            seg = {
                "id": seg_id,
                "text": paragraph.lstrip("#").strip(),
                "is_heading": paragraph.startswith("###"),
                "page_num": page_num,
                "para_index": i,
                "font_name": default_font,
                "font_size": default_size
            }
            segments.append(seg)
            page_seg_ids.append(seg_id)
            seg_id += 1

        w, h = page_dimensions[page_num]
        pages_data.append({
            "page_num": page_num,
            "width": w,
            "height": h,
            "seg_ids": page_seg_ids,
        })

    return {"segments": segments, "pages": pages_data, "source_type": "pdf_ocr"}


def _parse_text_page(page, page_data, segments, seg_id):
    blocks = page.get_text("rawdict", flags=fitz.TEXT_PRESERVE_WHITESPACE)["blocks"]
    for block in blocks:
        if block["type"] == 0:
            lines_data = []
            for line in block.get("lines", []):
                spans = line.get("spans", [])
                if not spans:
                    continue
                line_text = " ".join(span.get("text", "") for span in spans).strip()
                if not line_text:
                    continue
                
                first_span = spans[0]
                is_heading = first_span.get("size", 12) > 15 or "Bold" in first_span.get("font", "")
                
                segments.append({
                    "id": seg_id,
                    "text": line_text,
                    "context": line_text[:200],
                    "is_heading": is_heading,
                    "style_name": "PDF_span",
                })
                
                spans_data = [{
                    "text": line_text,
                    "format": _span_fmt(first_span),
                    "seg_id": seg_id,
                    "bbox": list(line.get("bbox", [])),
                }]
                
                seg_id += 1
                lines_data.append({"spans": spans_data, "bbox": list(line.get("bbox", []))})
            page_data["blocks"].append({"type": "text", "bbox": list(block["bbox"]), "lines": lines_data})
        elif block["type"] == 1:
            page_data["blocks"].append({"type": "image", "bbox": list(block["bbox"])})
    return seg_id


def _parse_image_page(page, page_num, page_data, segments, seg_id, pw, ph):
    """
    Хуудсыг зураг болгож Claude Vision-оор OCR хийж текстийг задлана.
    Текстийг нэг том блок болгон хадгална — layout-ийг хадгалах боломжтой хэмжээнд.
    """
    # Хуудсыг 200 DPI-тай зураг болгоно
    pix = page.get_pixmap(matrix=fitz.Matrix(200/72, 200/72), alpha=False)
    img_bytes = pix.tobytes("png")
    img_b64 = base64.standard_b64encode(img_bytes).decode()

    try:
        # OpenAI Vision API дуудна
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            max_tokens=4000,
            messages=[{
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/png;base64,{img_b64}",
                            "detail": "high"
                        }
                    },
                    {
                        "type": "text",
                        "text": """This is a page from a book. Extract ALL text exactly as written, preserving:
- Paragraph breaks (use double newline between paragraphs)
- Chapter titles and headings (mark with ### prefix)
- The reading order (top to bottom, left to right)

Return ONLY the extracted text, nothing else. No explanations, no comments."""
                    }
                ]
            }]
        )

        extracted_text = response.choices[0].message.content.strip()

        if extracted_text:
            # Параграф болгон хуваана
            paragraphs = [p.strip() for p in extracted_text.split("\n\n") if p.strip()]

            # Хуудасны дээрээс доош жигд байрлуулах
            y_step = ph / max(len(paragraphs) + 1, 2)

            for i, para in enumerate(paragraphs):
                is_heading = para.startswith("###")
                clean_text = para.lstrip("#").strip()
                if not clean_text:
                    continue

                y_pos = y_step * (i + 1)
                font_size = 16 if is_heading else 12

                segments.append({
                    "id": seg_id,
                    "text": clean_text,
                    "context": clean_text[:200],
                    "is_heading": is_heading,
                    "style_name": "OCR_heading" if is_heading else "OCR_para",
                })

                # Bbox: хуудасны зүүн талаас эхлэн бүтэн өргөн
                margin = pw * 0.1
                bbox = [margin, y_pos - font_size, pw - margin, y_pos + 4]

                page_data["blocks"].append({
                    "type": "text",
                    "bbox": bbox,
                    "lines": [{
                        "spans": [{
                            "text": clean_text,
                            "format": {
                                "font": "default",
                                "size": font_size,
                                "bold": is_heading,
                                "italic": False,
                                "color": 0,
                                "origin": [margin, y_pos],
                                "bbox": bbox,
                            },
                            "seg_id": seg_id,
                            "bbox": bbox,
                        }],
                        "bbox": bbox,
                    }],
                })
                seg_id += 1

    except Exception as e:
        print(f"OCR алдаа P{page_num+1}: {e}")
        # Fallback: хоосон хуудас
        page_data["blocks"].append({
            "type": "text",
            "bbox": [50, 50, pw - 50, ph - 50],
            "lines": [],
        })

    # Эх зургийг background болгон хадгална
    page_data["images"].append({
        "bbox": [0, 0, pw, ph],
        "b64": img_b64,
        "ext": "png",
        "is_background": True,
    })

    return seg_id


def _span_fmt(span: dict) -> dict:
    flags = span.get("flags", 0)
    return {
        "font": span.get("font", ""),
        "size": span.get("size", 12),
        "color": span.get("color", 0),
        "bold": bool(flags & 2**4),
        "italic": bool(flags & 2**1),
        "origin": list(span.get("origin", [0, 0])),
        "bbox": list(span.get("bbox", [0, 0, 0, 0])),
    }
