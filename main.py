"""WAIR GCP Microservice — Gemini garment ranking + Firestore persistence.

A standalone companion service for the WAIR fashion assistant that satisfies
the Google Cloud requirement for the Gemini Live Agent Challenge hackathon.

Stack:
  - Gemini 2.5 Pro (google-genai SDK) for garment ranking
  - Google Cloud Firestore for ranking history persistence
  - FastAPI for the API layer
"""

import os
from typing import List, Optional

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from gemini_ranking import (
    build_garment_ranking_prompt,
    build_image_parts,
    rank_garment_candidates,
)
from firestore_service import save_ranking, get_ranking_history

app = FastAPI(
    title="WAIR GCP Service",
    description="Gemini garment ranking with Firestore persistence",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:3001",
        "https://wair.style",
        "https://api.wair.style",
    ],
    allow_origin_regex=r"https://([a-zA-Z0-9-]+\.)?wair\.style$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Models ────────────────────────────────────────────────────────────────────


class GarmentImage(BaseModel):
    data: str = Field(..., description="Base64 image data (optionally data URL)")
    mime_type: Optional[str] = Field(None, description="Image MIME type")


class RankRequest(BaseModel):
    images: List[GarmentImage] = Field(
        ..., min_length=1, max_length=3, description="One to three garment images"
    )
    context: Optional[str] = Field(None, description="Optional user note about the item")
    user_id: Optional[str] = Field(None, description="User ID for history tracking")


class GarmentOption(BaseModel):
    label: str
    description: str
    confidence: float
    rationale: Optional[str] = None


class RankResponse(BaseModel):
    success: bool
    options: List[GarmentOption] = []
    firestore_doc_id: Optional[str] = None
    error: Optional[str] = None


# ── Endpoints ─────────────────────────────────────────────────────────────────


@app.get("/")
async def root():
    return {
        "service": "WAIR GCP Microservice",
        "version": "1.0.0",
        "endpoints": {
            "rank": "POST /rank",
            "history": "GET /history/{user_id}",
            "health": "GET /health",
        },
    }


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "wair-gcp-service"}


@app.post("/rank", response_model=RankResponse)
async def rank_garments(payload: RankRequest):
    """Rank garments via Gemini 2.5 Pro and persist results to Firestore."""
    try:
        parts = build_image_parts([img.dict() for img in payload.images])
        prompt = build_garment_ranking_prompt(payload.context)
        raw = rank_garment_candidates(parts, prompt=prompt)

        options = []
        for item in raw:
            options.append(
                GarmentOption(
                    label=item.get("label", "Unknown"),
                    description=item.get("description", ""),
                    confidence=item.get("confidence", 0),
                    rationale=item.get("rationale"),
                )
            )

        if not options:
            return RankResponse(success=False, error="Gemini returned no candidates")

        # Persist to Firestore
        doc_id = None
        try:
            doc_id = save_ranking(
                user_id=payload.user_id or "anonymous",
                ranked_options=[o.dict() for o in options],
                context=payload.context,
            )
        except Exception as fs_exc:
            print(f"⚠️ Firestore write failed (non-blocking): {fs_exc}")

        return RankResponse(success=True, options=options, firestore_doc_id=doc_id)

    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    except Exception as exc:
        print(f"❌ Ranking error: {exc}")
        raise HTTPException(status_code=500, detail="Failed to rank garments")


@app.get("/history/{user_id}")
async def ranking_history(user_id: str, limit: int = 20):
    """Fetch ranking history for a user from Firestore."""
    try:
        records = get_ranking_history(user_id, limit=min(limit, 50))
        return {"success": True, "user_id": user_id, "history": records}
    except Exception as exc:
        print(f"⚠️ History fetch error: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))


# ── Runner ────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn

    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", 8001))
    print(f"🚀 WAIR GCP Service on http://{host}:{port}")
    print(f"📚 Docs: http://{host}:{port}/docs")
    uvicorn.run("main:app", host=host, port=port, reload=True)
