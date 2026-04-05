# Монгол Номын Орчуулагч

DOCX болон PDF ном, баримт бичгийг **font, format, зураг, хүснэгт бүгдийг хадгалж** монгол хэл рүү орчуулдаг Next.js + Python FastAPI аппликейшн.

---

## Архитектур

```
Next.js (Vercel)           Python FastAPI (Railway)
─────────────────          ─────────────────────────
UI / File upload    ──→    /translate   (файл хүлээн авах)
Progress polling    ──→    /status/:id  (явц шалгах)
Download            ──→    /download/:id (орчуулсан файл)

                           ↓
                    Parser (docx_parser / pdf_parser)
                           ↓
                    Claude API (орчуулга)
                           ↓
                    Rebuilder (docx_builder / pdf_builder)
```

---

## Суулгах

### Шаардлага
- Node.js 18+
- Python 3.10+
- Anthropic API key

### 1. Repository клонлох

```bash
git clone https://github.com/yourname/book-translator
cd book-translator
```

### 2. Орон нутагт ажиллуулах

```bash
# .env.local үүсгэх
echo "ANTHROPIC_API_KEY=sk-ant-your-key-here" > .env.local

# Нэг командаар бүгдийг эхлүүлэх
chmod +x startup.sh
./startup.sh
```

→ http://localhost:3000 дээр нээгдэнэ

---

## Deploy (Vercel + Railway)

### Python сервис → Railway

1. [railway.app](https://railway.app) дээр шинэ project үүсгэх
2. GitHub repo холбох
3. **Root directory:** `python`  
4. **Start command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
5. Environment variables:
   ```
   ANTHROPIC_API_KEY = sk-ant-...
   ```
6. Deploy дарах → URL авах (жишээ: `https://book-translator.railway.app`)

### Next.js → Vercel

1. [vercel.com](https://vercel.com) дээр шинэ project
2. GitHub repo холбох
3. Environment variables:
   ```
   NEXT_PUBLIC_PYTHON_API = https://book-translator.railway.app
   ```
4. Deploy

---

## Хэрхэн ажилладаг вэ

### DOCX орчуулга

| Алхам | Юу хийдэг |
|-------|-----------|
| Parse | `python-docx`-оор paragraph, run, font нэр/хэмжээ/bold/italic/өнгө, table, spacing бүгдийг JSON болгоно |
| Translate | Claude API — ном шиг монгол хэл, литератур найруулга, өнгө аяс хадгална |
| Rebuild | Орчуулгыг яг тэр Run объект руу буцаан оруулна, Noto Sans Mongolian фонт inject |

### PDF орчуулга

| Алхам | Юу хийдэг |
|-------|-----------|
| Parse | PyMuPDF — блок бүрийн координат, фонт, өнгө, зураг (base64) задална |
| Translate | Claude API — сегмент болгон chunk орчуулна |
| Rebuild | reportlab — яг тэр координатад монгол текст байрлуулна, зураг хуучин байрандаа |

### Claude System Prompt

Тусгай нөхцөлтэй орчуулагч:
- Монгол хэл, цэгцтэй бичгийн хэл
- Утга, өнгө аяс, хатуу ширүүн илэрхийллийг алдагдуулахгүй
- Литератур, цогцолбортой найруулга
- Bullet, emoji, summary, тайлбар хориглоно
- Анхны зохиогчийн дуу хоолойг хадгална

---

## Файлын бүтэц

```
book-translator/
├── app/
│   ├── page.tsx          ← UI
│   ├── page.module.css   ← Стиль
│   ├── layout.tsx
│   └── globals.css
├── python/
│   ├── main.py           ← FastAPI app
│   ├── parser/
│   │   ├── docx_parser.py   ← DOCX задлах
│   │   └── pdf_parser.py    ← PDF задлах
│   ├── translator/
│   │   └── claude_translate.py  ← Claude API
│   ├── rebuilder/
│   │   ├── docx_builder.py  ← DOCX сэргээх
│   │   └── pdf_builder.py   ← PDF сэргээх
│   ├── fonts/               ← NotoSansMongolian (auto-download)
│   ├── download_font.py
│   └── requirements.txt
├── startup.sh            ← Нэг командаар ажиллуулах
├── package.json
├── next.config.js
├── vercel.json
└── railway.json
```

---

## Хязгаарлалт

- **DOCX**: format 100% хадгалагдана
- **PDF**: Complex layout (multi-column, watermark) дутагдалтай байж болно
- Файлын дээд хэмжээ: 50MB
- Маш том файлд (`max-pages-per-part` тохируулах шаардлагатай)
- Зургийн тайлбар текст (alt text) орчуулагдана, зураг өөрөө хадгалагдана

---

## Нэмэх боломжтой функц

- [ ] EPUB, HTML дэмжих
- [ ] Хоёр хэлт (билингваль) гаралт
- [ ] Орчуулгын урьдчилан харах (preview)
- [ ] Хуудасны тоогоор явцын мэдрэмж
- [ ] Supabase-д job хадгалах (history)
