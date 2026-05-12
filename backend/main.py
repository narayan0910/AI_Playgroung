from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session
import httpx
import os
from database import init_db, get_db, Config, ChatMessage, encrypt_key, decrypt_key

# Initialize DB on start
init_db()

app = FastAPI(title="AI Playground API")

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Request models ─────────────────────────────────────────────────────────────
class ConfigPayload(BaseModel):
    api_key: str
    model: str
    fallback_model: str = ""
    system_prompt: str = ""

class ChatPayload(BaseModel):
    message: str
    history: list[dict] = []

# ── Helper: call OpenRouter ────────────────────────────────────────────────────
async def call_openrouter(
    client: httpx.AsyncClient, api_key: str, model: str, messages: list[dict]
):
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

# ── POST /api/config ───────────────────────────────────────────────────────────
@app.post("/api/config")
async def save_config(payload: ConfigPayload, db: Session = Depends(get_db)):
    clean_key      = payload.api_key.strip()
    clean_model    = payload.model.strip()
    clean_fallback = payload.fallback_model.strip()

    if not clean_key:
        raise HTTPException(status_code=400, detail="API key cannot be empty.")
    if not clean_model:
        raise HTTPException(status_code=400, detail="Model ID cannot be empty.")

    # Encrypt the key
    encrypted_key = encrypt_key(clean_key)

    # For simplicity, we assume one config for now
    config = db.query(Config).first()
    if config:
        config.encrypted_api_key = encrypted_key
        config.model = clean_model
        config.fallback_model = clean_fallback
        config.system_prompt = payload.system_prompt
    else:
        config = Config(
            encrypted_api_key=encrypted_key,
            model=clean_model,
            fallback_model=clean_fallback,
            system_prompt=payload.system_prompt
        )
        db.add(config)
    
    db.commit()
    return {"status": "saved", "model": clean_model, "fallback_model": clean_fallback}

# ── GET /api/config ────────────────────────────────────────────────────────────
@app.get("/api/config")
async def get_config(db: Session = Depends(get_db)):
    config = db.query(Config).first()
    if not config:
        return {
            "api_key_preview": "Not set",
            "model": "Not set",
            "fallback_model": "",
            "system_prompt": "",
            "configured": False,
        }
    
    # Decrypt key just to get a preview (mask it)
    try:
        raw_key = decrypt_key(config.encrypted_api_key)
        masked = ("*" * (len(raw_key) - 4) + raw_key[-4:]) if len(raw_key) > 4 else "Set"
    except:
        masked = "Encrypted"

    return {
        "api_key_preview": masked,
        "model": config.model,
        "fallback_model": config.fallback_model,
        "system_prompt": config.system_prompt,
        "configured": True,
    }

# ── GET /api/chats ─────────────────────────────────────────────────────────────
@app.get("/api/chats")
async def get_chats(db: Session = Depends(get_db)):
    chats = db.query(ChatMessage).order_by(ChatMessage.timestamp.asc()).all()
    return [{"role": c.role, "content": c.content, "model": c.model_used, "fallback": c.fallback_used} for c in chats]

# ── POST /api/chat ─────────────────────────────────────────────────────────────
@app.post("/api/chat")
async def chat(payload: ChatPayload, db: Session = Depends(get_db)):
    # 1. Get Config
    config = db.query(Config).first()
    if not config or not config.encrypted_api_key:
        raise HTTPException(status_code=400, detail="No API key configured. Go to Settings first.")
    
    try:
        api_key = decrypt_key(config.encrypted_api_key)
    except:
        raise HTTPException(status_code=500, detail="Failed to decrypt API key.")

    model = config.model
    fallback_model = config.fallback_model
    system_prompt = config.system_prompt.strip()

    # 2. Save User Message
    user_msg = ChatMessage(role="user", content=payload.message)
    db.add(user_msg)
    db.commit()

    # 3. Prepare Messages for LLM
    messages: list[dict] = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.extend(payload.history)
    messages.append({"role": "user", "content": payload.message})

    async def try_model(client: httpx.AsyncClient, target_model: str):
        response = await call_openrouter(client, api_key, target_model, messages)
        if response.status_code == 200:
            data = response.json()
            return data["choices"][0]["message"]["content"], target_model
        detail = response.json().get("error", {}).get("message", "OpenRouter error")
        raise ValueError(f"{response.status_code}: {detail}")

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            primary_error = None
            reply = ""
            used_model = ""
            fallback_used = False

            try:
                reply, used_model = await try_model(client, model)
            except ValueError as err:
                primary_error = str(err)
                if fallback_model:
                    try:
                        reply, used_model = await try_model(client, fallback_model)
                        fallback_used = True
                    except ValueError as fallback_err:
                        raise HTTPException(
                            status_code=502,
                            detail=f"Both models failed.\nPrimary ({model}): {primary_error}\nFallback ({fallback_model}): {fallback_err}"
                        )
                else:
                    raise HTTPException(status_code=502, detail=primary_error)

            # 4. Save Assistant Reply
            assistant_msg = ChatMessage(
                role="assistant", 
                content=reply, 
                model_used=used_model, 
                fallback_used=fallback_used
            )
            db.add(assistant_msg)
            db.commit()

            return {
                "reply": reply, 
                "model": used_model, 
                "fallback_used": fallback_used,
                "primary_error": primary_error if fallback_used else None
            }

    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Request to OpenRouter timed out.")
    except httpx.RequestError as e:
        raise HTTPException(status_code=502, detail=f"Network error: {str(e)}")
