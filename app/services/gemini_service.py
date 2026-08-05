"""
Gemini service – thin wrapper around the Google Generative AI SDK.

Exposes a single async function `generate_text` that handles:
- model initialization (lazy, singleton)
- timeout / error handling
- returning an empty string on failure (callers decide how to react)

When the API quota is exhausted (429), it returns "" immediately so
callers can fall back to rule-based logic without retrying.
"""

import google.generativeai as genai

from app.config import settings
from app.services.logger import log_error, log_warning

# Set to True when a 429 is detected — avoids hammering the API
_quota_exhausted: bool = False

_model = None  # lazily initialised


def _get_model():
    global _model
    if _model is None:
        if not settings.gemini_api_key:
            log_warning("gemini_api_key_missing", detail="GEMINI_API_KEY not set; Gemini calls will fail")
            return None
        genai.configure(api_key=settings.gemini_api_key)
        _model = genai.GenerativeModel(settings.gemini_model)
    return _model


async def generate_text(prompt: str) -> str:
    """
    Send `prompt` to Gemini and return the text response.
    Returns an empty string on any error.
    """
    model = _get_model()
    if model is None:
        return ""

    global _quota_exhausted

    # Skip API call entirely if we know we're quota-exhausted
    if _quota_exhausted:
        return ""

    try:
        response = model.generate_content(prompt)
        return response.text.strip()
    except Exception as exc:
        err_str = str(exc)
        # Detect quota / rate-limit errors (429)
        if "429" in err_str or "quota" in err_str.lower() or "ResourceExhausted" in err_str:
            _quota_exhausted = True
            log_warning("gemini_quota_exhausted", detail="API quota exhausted – switching to rule-based fallback for this session")
        else:
            log_error("gemini_call_failed", error=err_str)
        return ""
