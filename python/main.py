import sys, os

# .env.local файлыг уншиж os.environ-д тохируулах (python-dotenv суулгахгүйгээр)
env_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env.local")
if os.path.exists(env_path):
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                if k not in os.environ:
                    os.environ[k] = v

sys.path.append(os.path.dirname(__file__))

from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import tempfile, os, uuid, shutil, asyncio
from parser.docx_parser import parse_docx
from parser.pdf_parser import parse_pdf
from rebuilder.docx_builder import build_docx, build_from_ocr
from rebuilder.pdf_builder import build_pdf
from translator.claude_translate import translate_segments

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

jobs: dict = {}

@app.post("/translate")
async def translate_file(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    job_id = str(uuid.uuid4())
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in [".docx", ".pdf"]:
        raise HTTPException(400, "Зөвхөн .docx болон .pdf файл дэмжинэ")

    tmp_dir = tempfile.mkdtemp()
    input_path = os.path.join(tmp_dir, f"input{ext}")
    with open(input_path, "wb") as f:
        f.write(await file.read())

    jobs[job_id] = {
        "status": "queued",
        "progress": 0,
        "message": "Файл хүлээн авлаа",
        "output_path": None,
        "original_name": file.filename,
        "ext": ext,
        "tmp_dir": tmp_dir,
    }

    background_tasks.add_task(process_job, job_id, input_path, ext, tmp_dir)
    return {"job_id": job_id}


async def process_job(job_id: str, input_path: str, ext: str, tmp_dir: str):
    job = jobs[job_id]
    try:
        # Step 1: Parse
        job["status"] = "parsing"
        job["progress"] = 10
        job["message"] = "Файлын бүтцийг шинжилж байна..."
        print(f"\n🚀 [Шинэ Орчуулга] Файл: {job['original_name']}", flush=True)
        print("🔍 [Алхам 1] Файлын бүтцийг шинжилж эхэллээ...", flush=True)
        await asyncio.sleep(0.1)

        if ext == ".docx":
            doc_data = await asyncio.to_thread(parse_docx, input_path)
        else:
            doc_data = await asyncio.to_thread(
                parse_pdf, 
                input_path, 
                lambda d, t, m: update_parse_progress(job_id, d, t, m)
            )

        # Step 2: Translate
        job["status"] = "translating"
        job["progress"] = 30
        job_msg = f"Орчуулж байна... (0/{len(doc_data['segments'])} хэсэг)"
        job["message"] = job_msg
        print(f"✍️ [Алхам 2] Орчуулга эхэллээ... (Нийт {len(doc_data['segments'])} хэсэг)", flush=True)

        import time
        job["started_at"] = time.time()
        job["message"] = f"Нийт {len(doc_data['segments'])} хэсэг — зэрэгцүүлэн орчуулж байна..."

        translated = await translate_segments(
            doc_data["segments"],
            lambda done, total, msg: update_progress(job_id, done, total, msg)
        )

        elapsed = time.time() - job.get("started_at", time.time())
        job["message"] = f"Орчуулга дууслаа — {len(doc_data['segments'])} хэсэг, {elapsed:.0f}с"

        doc_data["translated_segments"] = translated

        # Step 3: Rebuild
        job["status"] = "rebuilding"
        job["progress"] = 85
        job["message"] = "Файл сэргээж байна..."
        print("🏗️ [Алхам 3] Орчуулсан тестийг файлд буцааж угсарч байна...", flush=True)

        out_name = os.path.splitext(job["original_name"])[0] + "_MN" + ext
        output_path = os.path.join(tmp_dir, out_name)

        if ext == ".docx":
            await asyncio.to_thread(build_docx, input_path, doc_data, output_path)
            job["output_path"] = output_path
            job["output_name"] = out_name
            job["preview_path"] = None
        else:
            # DOCX (Татах зориулалттай)
            out_name_docx = os.path.splitext(job["original_name"])[0] + "_MN.docx"
            output_path_docx = os.path.join(tmp_dir, out_name_docx)
            await asyncio.to_thread(build_from_ocr, doc_data, output_path_docx)

            # PDF (Зэрэгцүүлэн харах Preview) - background дээр текст явуулахын тулд is_ocr асаах
            for p in doc_data.get("pages", []): p["is_ocr"] = True
            out_name_pdf = os.path.splitext(job["original_name"])[0] + "_MN.pdf"
            output_path_pdf = os.path.join(tmp_dir, out_name_pdf)
            await asyncio.to_thread(build_pdf, doc_data, output_path_pdf, original_path=input_path)

            job["output_name"] = out_name_docx
            job["output_path"] = output_path_docx
            job["preview_path"] = output_path_pdf

        job["status"] = "done"
        job["progress"] = 100
        job["message"] = "Орчуулга дууслаа"
        job["output_path"] = output_path
        job["output_name"] = out_name
        print(f"✅ [Дууслаа] Амжилттай орчуулагдаж дууслаа: {out_name}\n", flush=True)

    except Exception as e:
        job["status"] = "error"
        job["message"] = f"Алдаа: {str(e)}"


def update_progress(job_id, done, total, msg):
    job = jobs.get(job_id)
    if job:
        pct = 30 + int((done / max(total, 1)) * 55)
        job["progress"] = pct
        job["message"] = msg


def update_parse_progress(job_id, done, total, msg):
    job = jobs.get(job_id)
    if job:
        pct = 10 + int((done / max(total, 1)) * 20)
        job["progress"] = pct
        job["message"] = msg


@app.get("/status/{job_id}")
def get_status(job_id: str):
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(404, "Job олдсонгүй")
    return {
        "status": job["status"],
        "progress": job["progress"],
        "message": job["message"],
    }


@app.get("/download/{job_id}")
def download(job_id: str):
    job = jobs.get(job_id)
    if not job or job["status"] != "done":
        raise HTTPException(404, "Файл бэлэн болоогүй байна")
    return FileResponse(
        job["output_path"],
        filename=job["output_name"],
        media_type="application/octet-stream"
    )

@app.get("/download_preview/{job_id}")
def download_preview(job_id: str):
    job = jobs.get(job_id)
    if not job or job["status"] != "done" or not job.get("preview_path"):
        raise HTTPException(404, "Preview файл бэлэн болоогүй байна")
    
    out_name_pdf = os.path.splitext(job["original_name"])[0] + "_MN.pdf"
    return FileResponse(
        job["preview_path"],
        filename=out_name_pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f"inline; filename=\"{out_name_pdf}\""}
    )
