"""
ocr.py  —  基于 Tesseract 的 OCR 识别
"""
from io import BytesIO
from PIL import Image
import pytesseract

# ⭐ 手动指定 tesseract.exe 路径（Windows 用户必须设置）
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

def ocr_image(file_bytes: bytes) -> str:
    img = Image.open(BytesIO(file_bytes))
    # 简单预处理：转灰度，提升识别率
    img = img.convert("L")
    text = pytesseract.image_to_string(img, lang="chi_sim+eng")
    return text.strip()