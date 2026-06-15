from fastapi import FastAPI, File, UploadFile, Form
from fastapi.responses import JSONResponse
from typing import Optional
import uvicorn
import easyocr
import numpy as np
import cv2
from ultralytics import YOLO
import re
import os

app = FastAPI(title="Plate Recognition Service")

# Load model và OCR một lần khi khởi động
MODEL_PATH = os.getenv("MODEL_PATH", "./best.pt")
model = YOLO(MODEL_PATH)
reader = easyocr.Reader(['en'], gpu=False)


def clean_plate_text(text: str) -> str:
    """Chuẩn hóa chuỗi biển số: chỉ giữ chữ, số, dấu gạch ngang"""
    text = text.upper().strip()
    text = re.sub(r'[^A-Z0-9\-]', '', text)
    return text


def crop_and_read(image_bytes: bytes) -> dict:
    """
    Nhận ảnh dạng bytes, detect biển số bằng YOLO,
    crop vùng biển số, đọc text bằng EasyOCR.
    Trả về plateNumber, confidence, provider.
    """
    # Decode ảnh từ bytes
    nparr = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    if img is None:
        return {"plateNumber": "UNKNOWN", "confidence": 0.0, "provider": "YOLO_EASYOCR"}

    # Bước 1: YOLO detect vùng biển số
    results = model(img, verbose=False)
    boxes = results[0].boxes

    if boxes is None or len(boxes) == 0:
        return {"plateNumber": "UNKNOWN", "confidence": 0.0, "provider": "YOLO_EASYOCR"}

    # Lấy detection có confidence cao nhất
    best_idx = int(boxes.conf.argmax())
    best_conf = float(boxes.conf[best_idx])
    x1, y1, x2, y2 = map(int, boxes.xyxy[best_idx])

    # Bước 2: Crop vùng biển số
    cropped = img[y1:y2, x1:x2]
    if cropped.size == 0:
        return {"plateNumber": "UNKNOWN", "confidence": 0.0, "provider": "YOLO_EASYOCR"}

    # Tiền xử lý ảnh crop để OCR tốt hơn
    gray = cv2.cvtColor(cropped, cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    # Bước 3: EasyOCR đọc chữ
    ocr_results = reader.readtext(thresh, detail=1, paragraph=False)

    if not ocr_results:
        return {"plateNumber": "UNKNOWN", "confidence": best_conf, "provider": "YOLO_EASYOCR"}

    # Ghép tất cả text đọc được, lấy confidence trung bình
    texts = []
    ocr_confs = []
    for (_, text, conf) in ocr_results:
        cleaned = clean_plate_text(text)
        if cleaned:
            texts.append(cleaned)
            ocr_confs.append(conf)

    if not texts:
        return {"plateNumber": "UNKNOWN", "confidence": best_conf, "provider": "YOLO_EASYOCR"}

    plate_number = "-".join(texts) if len(texts) > 1 else texts[0]
    avg_conf = float(np.mean(ocr_confs)) * best_conf  # kết hợp confidence YOLO và OCR

    return {
        "plateNumber": plate_number,
        "confidence": round(avg_conf, 4),
        "provider": "YOLO_EASYOCR"
    }


@app.post("/recognize")
async def recognize(
    plateImage: Optional[UploadFile] = File(None),
    fallbackPlateNumber: Optional[str] = Form(None)
):
    """
    Endpoint chính — nhận đúng format Java gửi lên:
    - plateImage: file ảnh (multipart)
    - fallbackPlateNumber: biển số dự phòng nếu không có ảnh

    Trả về: { plateNumber, confidence, provider }
    """
    # Không có ảnh → dùng fallback
    if plateImage is None:
        plate = fallbackPlateNumber.strip().upper() if fallbackPlateNumber else "UNKNOWN"
        return JSONResponse(content={
            "plateNumber": plate,
            "confidence": 0.0,
            "provider": "YOLO_EASYOCR"
        })

    image_bytes = await plateImage.read()

    # Ảnh rỗng → dùng fallback
    if not image_bytes:
        plate = fallbackPlateNumber.strip().upper() if fallbackPlateNumber else "UNKNOWN"
        return JSONResponse(content={
            "plateNumber": plate,
            "confidence": 0.0,
            "provider": "YOLO_EASYOCR"
        })

    result = crop_and_read(image_bytes)

    # Nếu không detect được → fallback
    if result["plateNumber"] == "UNKNOWN" and fallbackPlateNumber:
        result["plateNumber"] = fallbackPlateNumber.strip().upper()

    return JSONResponse(content=result)


@app.get("/health")
def health():
    return {"status": "ok", "model": MODEL_PATH}


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=False)
