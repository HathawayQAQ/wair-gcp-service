"""Gemini 2.5 Pro garment ranking — mirrors WAIR's Backend/ai/gemini_client.py logic."""

from __future__ import annotations

import base64
import os
from typing import List, Optional, Sequence

from google import genai
from google.genai import types

GEMINI_MODEL_PRO = "gemini-2.5-pro"


def _get_client() -> genai.Client:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY environment variable is not set.")
    return genai.Client(api_key=api_key)


def build_garment_ranking_prompt(user_context: Optional[str] = None) -> str:
    context = user_context.strip() if user_context else ""
    context_block = f"User context: {context}\n" if context else ""
    return (
        "You are a fashion product specialist at WAIR. Review all provided images and "
        "identify every distinct garment that appears. Respond with a JSON array of up to 4 "
        "entries ranked from most to least likely to be the garment the user intends to digitize.\n"
        "Each entry must contain:\n"
        "- label: short name (<=5 words)\n"
        "- description: concise sentence (<=160 chars) describing key design details\n"
        "- confidence: number between 0 and 1\n"
        "- rationale: brief visual clue you relied on (placement, color, silhouette, etc.).\n"
        "Consider all garments visible across shots, even secondary pieces, and ensure each JSON "
        "entry refers to a different garment. Respond with JSON only, no additional prose.\n"
        f"{context_block}"
    )


def build_image_parts(image_payloads: Sequence[dict]) -> List[types.Part]:
    """Convert uploaded payloads ({'data': base64, 'mime_type': str}) to Gemini parts."""
    parts: List[types.Part] = []
    for item in image_payloads:
        data_field = item.get("data")
        if not data_field:
            continue
        mime = item.get("mime_type") or "image/png"
        payload = data_field.strip()
        if payload.startswith("data:"):
            try:
                header, encoded = payload.split(",", 1)
                mime = header.split(";")[0].split(":")[1] or mime
                payload = encoded
            except ValueError:
                continue
        decoded = base64.b64decode(payload)
        parts.append(types.Part.from_bytes(data=decoded, mime_type=mime))
    if not parts:
        raise RuntimeError("No valid images provided for garment ranking")
    return parts


def rank_garment_candidates(
    images: List[types.Part],
    *,
    prompt: Optional[str] = None,
) -> List[dict]:
    """Call Gemini 2.5 Pro to rank garment candidates from images."""
    import json

    client = _get_client()
    contents = [
        types.Content(
            role="user",
            parts=[types.Part(text=prompt or build_garment_ranking_prompt())] + images,
        )
    ]

    response = client.models.generate_content(
        model=GEMINI_MODEL_PRO,
        contents=contents,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            thinking_config=types.ThinkingConfig(thinking_budget=-1),
        ),
    )

    text = getattr(response, "text", None)
    if not text:
        candidates = getattr(response, "candidates", []) or []
        if candidates and getattr(candidates[0], "content", None):
            text = candidates[0].content.parts[0].text

    if not text:
        raise RuntimeError("Gemini did not return textual JSON output.")

    parsed = json.loads(text)
    if isinstance(parsed, list):
        return parsed[:4]
    raise ValueError("Response was not a list")
