from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import set_key, dotenv_values
import httpx
import os

app = FastAPI(title="AI Playground API")

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

ENV_PATH = os.path.join(os.path.dirname(__file__), ".env")

# ── Request models ─────────────────────────────────────────────────────────────
class ConfigPayload(BaseModel):
    api_key: str
    model: str
    fallback_model: str = ""
    system_prompt: str = ""

class ChatPayload(BaseModel):
    message: str
    history: list[dict] = []

# ── Helper: call OpenRouter with a specific model ──────────────────────────────
async def call_openrouter(client: httpx.AsyncClient, api_key: str, model: str, messages: list[dict]) -> dict:
    """Send a chat request to OpenRouter. Returns the raw response object."""
    return await client.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:5173",
            "X-Title": "AI Playground",
        },
        json={"model": model, "messages": messages},
    )

# ── /api/config POST ────────────────────────────────────────────────────────────
@app.post("/api/config")
async def save_config(payload: ConfigPayload):
    # Strip whitespace and remove any non-ASCII characters (emojis, BOM, etc.)
    clean_key      = payload.api_key.strip().encode("ascii", errors="ignore").decode("ascii")
    clean_model    = payload.model.strip().encode("ascii", errors="ignore").decode("ascii")
    clean_fallback = payload.fallback_model.strip().encode("ascii", errors="ignore").decode("ascii")

    if not clean_key:
        raise HTTPException(status_code=400, detail="API key cannot be empty (or contained only non-ASCII characters).")
    if not clean_model:
        raise HTTPException(status_code=400, detail="Model ID cannot be empty.")

    set_key(ENV_PATH, "OPENROUTER_API_KEY", clean_key)
    set_key(ENV_PATH, "OPENROUTER_MODEL", clean_model)
    set_key(ENV_PATH, "FALLBACK_MODEL", clean_fallback)
    set_key(ENV_PATH, "SYSTEM_PROMPT", payload.system_prompt)

    return {"status": "saved", "model": clean_model, "fallback_model": clean_fallback}


# ── /api/config GET ─────────────────────────────────────────────────────────────
@app.get("/api/config")
async def get_config():
    config  = dotenv_values(ENV_PATH)
    raw_key = config.get("OPENROUTER_API_KEY", "")
    model   = config.get("OPENROUTER_MODEL", "")

    # Mask all but the last 4 chars
    masked = ("*" * (len(raw_key) - 4) + raw_key[-4:]) if len(raw_key) > 4 else "Not set"

    return {
        "api_key_preview": masked,
        "model": model or "Not set",
        "fallback_model": config.get("FALLBACK_MODEL", ""),
        "system_prompt": config.get("SYSTEM_PROMPT", ""),
        "configured": bool(raw_key and model),
    }

# ── /api/chat ──────────────────────────────────────────────────────────────────
@app.post("/api/chat")
async def chat(payload: ChatPayload):
    config = dotenv_values(ENV_PATH)
    # Ensure headers only contain ASCII (guard against copied emoji/BOM chars)
    api_key        = config.get("OPENROUTER_API_KEY", "").strip().encode("ascii", errors="ignore").decode("ascii")
    model          = config.get("OPENROUTER_MODEL", "").strip().encode("ascii", errors="ignore").decode("ascii")
    fallback_model = config.get("FALLBACK_MODEL", "").strip().encode("ascii", errors="ignore").decode("ascii")

    if not api_key:
        raise HTTPException(status_code=400, detail="No API key configured. Go to Settings first.")
    if not model:
        raise HTTPException(status_code=400, detail="No model configured. Go to Settings first.")

    system_prompt = config.get("SYSTEM_PROMPT", "").strip()

    # Build message list: system prompt (if any) + history + new message
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.extend(payload.history)
    messages.append({"role": "user", "content": payload.message})

    # ── Attempt primary model, then fallback ───────────────────────────────────
    async def try_model(client: httpx.AsyncClient, target_model: str):
        """Call OpenRouter with target_model. Returns (reply_text, used_model) or raises."""
        response = await call_openrouter(client, api_key, target_model, messages)
        if response.status_code == 200:
            data = response.json()
            return data["choices"][0]["message"]["content"], target_model
        # Return the error detail so the caller can decide whether to fall back
        detail = response.json().get("error", {}).get("message", "OpenRouter error")
        raise ValueError(f"{response.status_code}: {detail}")

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            primary_error = None

            # 1️⃣  Try the primary model
            try:
                reply, used_model = await try_model(client, model)
                return {"reply": reply, "model": used_model, "fallback_used": False}
            except ValueError as err:
                primary_error = str(err)

            # 2️⃣  Primary failed — attempt fallback if configured
            if fallback_model:
                try:
                    reply, used_model = await try_model(client, fallback_model)
                    return {
                        "reply": reply,
                        "model": used_model,
                        "fallback_used": True,
                        "primary_error": primary_error,
                    }
                except ValueError as fallback_err:
                    raise HTTPException(
                        status_code=502,
                        detail=(
                            f"Both models failed.\n"
                            f"Primary ({model}): {primary_error}\n"
                            f"Fallback ({fallback_model}): {fallback_err}"
                        ),
                    )

            # No fallback configured — surface the primary error
            raise HTTPException(status_code=502, detail=primary_error)

    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Request to OpenRouter timed out.")
    except httpx.RequestError as e:
        raise HTTPException(status_code=502, detail=f"Network error: {str(e)}")
