"""
Noto Sans Mongolian фонтыг татаж авах скрипт.
python/fonts/ директорт байрлуулна.
"""
import urllib.request, os, sys

FONT_URL = "https://github.com/notofonts/mongolian/releases/download/NotoSansMongolian-v2.001/NotoSansMongolian-Regular.ttf"
OUT_DIR = os.path.join(os.path.dirname(__file__), "fonts")
OUT_PATH = os.path.join(OUT_DIR, "NotoSansMongolian-Regular.ttf")

def download_font():
    os.makedirs(OUT_DIR, exist_ok=True)
    if os.path.exists(OUT_PATH):
        print(f"Font аль хэдийн байна: {OUT_PATH}")
        return
    print("Noto Sans Mongolian фонт татаж байна...")
    try:
        urllib.request.urlretrieve(FONT_URL, OUT_PATH)
        print(f"Татагдлаа: {OUT_PATH}")
    except Exception as e:
        print(f"Татахад алдаа гарлаа: {e}")
        print("Гараар татна уу:")
        print(f"  {FONT_URL}")
        print(f"  → {OUT_PATH}")
        sys.exit(1)

if __name__ == "__main__":
    download_font()
