# WAIR GCP Microservice

Companion service for [WAIR](https://wair.style) — an AI fashion assistant built for the **Google Gemini Live Agent Challenge** hackathon.

## Google Cloud Services Used

| Service | Usage |
|---------|-------|
| **Gemini 2.5 Pro** (google-genai SDK) | Multimodal garment ranking from user photos |
| **Cloud Firestore** | Persistent storage for ranking history |

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/rank` | Rank garments from up to 3 images via Gemini, persist to Firestore |
| `GET` | `/history/{user_id}` | Retrieve ranking history from Firestore |
| `GET` | `/health` | Health check |

## Setup

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Place your GCP service account key
mkdir -p keys
cp /path/to/your-service-account.json keys/firestore-sa.json

# 3. Configure environment
cp .env.example .env
# Edit .env with your GEMINI_API_KEY and key path

# 4. Run
python main.py
# → http://localhost:8001/docs
```

## Example: Rank Garments

```bash
curl -X POST http://localhost:8001/rank \
  -H "Content-Type: application/json" \
  -d '{
    "images": [{"data": "<base64>", "mime_type": "image/jpeg"}],
    "user_id": "user_123",
    "context": "Looking for the main dress"
  }'
```

## Example: Get History

```bash
curl http://localhost:8001/history/user_123
```
