# 🛡️ Spam Filter POC

Hệ thống AI tự động lọc spam và gán tag cho submissions, sử dụng Rule-based Filter + Gemini Flash LLM.

## ⚡ Quick Start

```bash
# 1. Kích hoạt virtual environment
source venv/bin/activate

# 2. Cài thư viện
pip install -r requirements.txt

# 3. Cấu hình môi trường
cp .env.example .env
# Điền GEMINI_API_KEY vào file .env

# 4. Chạy API server
python run.py --mode api

# 5. Truy cập API docs
open http://localhost:8000/docs
```

## 🗂️ Cấu Trúc Project

```
spam-filter-poc/
├── src/
│   ├── api/           # FastAPI server (routes, schemas)
│   ├── filters/       # Rule filter + LLM filter + pipeline
│   ├── ingestion/     # Kéo dữ liệu từ external API
│   ├── preprocessing/ # Làm sạch, chuẩn hóa text
│   ├── tagging/       # Auto-tag bằng LLM
│   └── utils/         # Logger, config, metrics
├── config/            # settings.yaml, tags.yaml, keywords
├── data/              # raw/, processed/, labeled/, logs/
├── tests/             # Unit tests
└── run.py             # Entry point
```

## 🔌 API Endpoints

| Method | Endpoint | Mô tả |
|--------|----------|-------|
| GET | `/health` | Kiểm tra trạng thái server |
| POST | `/api/v1/filter` | Phân loại spam/valid/uncertain |
| POST | `/api/v1/tag` | Gán tag tự động |
| POST | `/api/v1/process` | Filter + Tag trong 1 request |

### Ví dụ

```bash
# Phân loại spam
curl -X POST "http://localhost:8000/api/v1/filter" \
  -H "Content-Type: application/json" \
  -d '{"text": "Click vào đây nhận iPhone miễn phí!!!"}'

# Xử lý đầy đủ (filter + tag + ghi API)
curl -X POST "http://localhost:8000/api/v1/process" \
  -H "Content-Type: application/json" \
  -d '{"text": "App lỗi khi thanh toán", "write_tags": true}'
```

## ⚙️ Cấu Hình

Sao chép `.env.example` → `.env` và điền thông tin:

```bash
GEMINI_API_KEY=your_key        # Bắt buộc
SOURCE_API_BASE_URL=...        # API nguồn (batch mode)
TAG_API_BASE_URL=...           # API ghi tag
```

Điều chỉnh ngưỡng spam trong `config/settings.yaml`.

## 🚀 Các Mode Chạy

```bash
python run.py --mode api       # Chỉ API server
python run.py --mode batch     # Chỉ batch processor
python run.py --mode all       # API + Batch cùng lúc
```

## 🧪 Tests

```bash
pip install pytest
python -m pytest tests/ -v
```

## 📊 Kiến Trúc

```
External API → Ingestion → Preprocessing → Rule Filter
                                               ↓ (uncertain)
                                           LLM Filter (Gemini)
                                               ↓ (valid)
                                           LLM Tagger → Tag API
```
