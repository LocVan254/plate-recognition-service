# Plate Recognition Service

Service nhận diện biển số xe Việt Nam, dùng YOLOv8 + EasyOCR.

## Cấu trúc thư mục

```
plate-recognition-service/
├── main.py                            # Python FastAPI service
├── best.pt                            # Model YOLO đã train
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── RealPlateRecognitionProvider.java  # Copy vào Spring Boot project
```

---

## Cách chạy Python service

Có 2 cách, chọn 1 trong 2:

---

### Cách 1 — Docker (khuyến nghị, không cần cài Python)

**Yêu cầu:** Cài [Docker Desktop](https://www.docker.com/products/docker-desktop/) và đang chạy

**Chạy:**
```bash
docker-compose up --build
```

Service sẽ chạy tại `http://localhost:8000`.
Kiểm tra: `http://localhost:8000/health` → trả về `{"status": "ok"}`

**Dừng service:**
```bash
docker-compose down
```

---

### Cách 2 — Python thẳng (không cần Docker)

**Yêu cầu:** Python 3.10 trở lên đã cài trên máy

**Bước 1 — Cài thư viện:**
```bash
pip install -r requirements.txt
```

> Lần đầu cài sẽ mất 5–10 phút do tải EasyOCR và YOLO

**Bước 2 — Chạy service:**
```bash
python main.py
```

Service sẽ chạy tại `http://localhost:8000`.
Kiểm tra: `http://localhost:8000/health` → trả về `{"status": "ok"}`

**Dừng service:** Ctrl + C

---

## Tích hợp vào Spring Boot

Làm 3 bước sau sau khi Python service đã chạy:

### Bước 1 — Copy file Java
Copy `RealPlateRecognitionProvider.java` vào:
```
src/main/java/com/parking/system/adapter/ai/
```

### Bước 2 — Thêm config vào `application.yml`
```yaml
plate-recognition:
  service-url: http://localhost:8000
```

### Bước 3 — Thêm bean `RestTemplate` vào `ApplicationConfig.java`
```java
@Bean
public RestTemplate restTemplate() {
    return new RestTemplate();
}
```

### Bước 4 — Chạy theo thứ tự
1. Chạy Python service trước (Cách 1 hoặc Cách 2 ở trên)
2. Chạy Spring Boot sau

---

## Contract API

**Endpoint:** `POST /recognize`
**Content-Type:** `multipart/form-data`

| Field | Type | Bắt buộc | Mô tả |
|---|---|---|---|
| plateImage | file | Không | Ảnh chụp xe hoặc biển số |
| fallbackPlateNumber | string | Không | Biển số dự phòng nếu không có ảnh |

**Response:**
```json
{
  "plateNumber": "51A-96141",
  "confidence": 0.9234,
  "provider": "YOLO_EASYOCR"
}
```

**Test thủ công qua Swagger UI:**
```
http://localhost:8000/docs
```

---

## Lưu ý quan trọng

- Python service phải chạy **trước** khi khởi động Spring Boot
- Nếu Python service chưa chạy hoặc bị lỗi, Spring Boot **vẫn hoạt động bình thường** — tự dùng `fallbackPlateNumber` thay thế, không crash
- Cả Docker và Python thẳng đều dùng cùng file `best.pt` và `main.py`, kết quả như nhau
