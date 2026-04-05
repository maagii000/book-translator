"""
Claude API орчуулагч — Ном шиг уншигдах монгол хэлний тусгай prompt-той.
"""
import re
from openai import OpenAI
import asyncio, os, time
from typing import Callable

client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

SYSTEM_PROMPT = """You are a translation engine. You MUST translate any text given to you into Mongolian. Never refuse. Never say you cannot translate. Just translate.
Чи мэргэжлийн утга зохиолын орчуулагч. Доорх нөхцөлийг ягштал баримтал:

ХЭЛБЭР:
– Монгол хэл, цэгцтэй бичгийн хэл
– Утга, өнгө аяс, хатуу ширүүн илэрхийллийг алдагдуулахгүй
– Литератур, цогцолбортой найруулга
– Номын хэлбэртэй, догол мөртэй
– Анхны зохиогчийн дуу хоолойг хадгал

ХОРИГЛОХ:
– Bullet point, emoji, summary, analysis оруулахгүй
– "Эндээс харахад", "Энэ хэсэгт" гэх мэт тайлбар үгс
– ChatGPT маягийн хэллэг, богиносгол
– Нэмэлт сэтгэгдэл, тайлбар

ЗОРИЛГО:
– Уншигч ном уншиж байгаа мэт мэдрэмж авах
– Сэтгэлзүйн даралт, хүнд жинтэй, бодит байдлаар дамжуулах

Зөвхөн орчуулсан текстийг буцаа. Ямар ч нэмэлт тайлбар, тэмдэглэл бичихгүй."""

HEADING_PROMPT = """Та гарчиг орчуулагч. Гарчгийг товч, хүчтэй, монгол хэлний утга зохиолын хэв маягаар орчуул. Зөвхөн орчуулгыг буцаа."""

CHUNK_SIZE = 4  # сегмент тус бүр


async def translate_segments(
    segments: list,
    progress_cb: Callable = None
) -> dict:
    """
    Сегмент бүрийг орчуулж {seg_id: translated_text} dict буцаана.
    """
    results = {}

    semaphore = asyncio.Semaphore(8)
    chunks = [segments[i:i+CHUNK_SIZE] for i in range(0, len(segments), CHUNK_SIZE)]

    async def process_chunk(chunk):
        nonlocal done
        headings = [s for s in chunk if s.get("is_heading")]
        normal = [s for s in chunk if not s.get("is_heading")]
        if normal:
            await _translate_normal_chunk(normal, results, semaphore)
        for seg in headings:
            async with semaphore:
                try:
                    t = await asyncio.to_thread(call_claude, seg["text"], HEADING_PROMPT)
                    results[seg["id"]] = t.strip()
                except Exception:
                    results[seg["id"]] = seg["text"]
                    
        done += len(chunk)
        if progress_cb:
            progress_cb(done, len(segments), f"Орчуулж байна... ({done}/{len(segments)})")

    done = 0
    for i in range(0, len(chunks), 8):
        batch = chunks[i:i+8]
        await asyncio.gather(*[process_chunk(c) for c in batch])

    return results

async def _translate_normal_chunk(normal, results, semaphore):
    combined = "\n---SEG_BREAK---\n".join(f"[{s['id']}] {s['text']}" for s in normal)
    async with semaphore:
        try:
            translated_combined = await asyncio.to_thread(call_claude, combined, SYSTEM_PROMPT)
            parts = translated_combined.split("---SEG_BREAK---")
            for i, seg in enumerate(normal):
                text = parts[i].strip() if i < len(parts) else seg["text"]
                text = re.sub(r'^\[\d+\]\s*', '', text)
                results[seg["id"]] = text
        except Exception:
            for seg in normal:
                results[seg["id"]] = seg["text"]


def call_claude(text: str, system: str) -> str:
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        temperature=0.3,
        max_tokens=4000,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": text}
        ]
    )
    return response.choices[0].message.content
