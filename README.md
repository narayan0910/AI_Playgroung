# ✦ AI Playground

A beautiful, premium AI chat interface powered by **OpenRouter**. This project features a FastAPI backend and a dark, modern glassmorphism frontend.

![AI Playground UI](https://img.shields.io/badge/UI-Modern%20Dark-blueviolet)
![Backend](https://img.shields.io/badge/Backend-FastAPI-009688)
![API](https://img.shields.io/badge/API-OpenRouter-FF5722)

## ✨ Features

- **Multi-Model Support**: Switch between any OpenRouter model (Gemini, GPT-4o, Claude 3.5, Llama 3.1, etc.) instantly.
- **Fallback Logic**: Automatically switches to a secondary model if your primary model fails.
- **System Prompting**: Define a custom persona or set of rules for the AI.
- **Secure Key Management**: Your API key is saved to a local `.env` file and never leaves your machine.
- **Premium Design**: Sleek dark mode UI with smooth animations and responsive layout.
- **Markdown Support**: Renders code blocks, bold text, and lists correctly.

## 🚀 Quick Start

### 1. Prerequisites
- Python 3.8+
- An [OpenRouter API Key](https://openrouter.ai/keys)

### 2. Setup & Run
The easiest way to start is using the provided batch file:
1. Double-click **`start.bat`** in the root folder.
2. This will:
   - Install required Python dependencies.
   - Start the Backend server on `http://localhost:8000`.
   - Start the Frontend server on `http://localhost:5173`.
   - Open your browser automatically.

### 3. Manual Startup
If you prefer manual commands:
- **Backend**:
  ```bash
  cd backend
  pip install -r requirements.txt
  uvicorn main:app --reload --port 8000
  ```
- **Frontend**:
  ```bash
  cd frontend
  python -m http.server 5173
  ```

## ⚙️ Configuration

Once the app is open in your browser:
1. Navigate to the **Settings** tab in the sidebar.
2. Paste your **OpenRouter API Key**.
3. Pick a **Model ID** (e.g., `google/gemini-2.0-flash-001`).
4. (Optional) Set a **Fallback Model** and a **System Prompt**.
5. Click **Save Settings**.
6. Switch back to the **Chat** tab and start talking!

## 📁 Project Structure

```text
AI Playground/
├── backend/
│   ├── main.py          # FastAPI application
│   ├── .env             # Local configuration (created on save)
│   └── requirements.txt # Python dependencies
├── frontend/
│   ├── index.html       # UI Structure
│   ├── style.css        # Premium Design System
│   └── app.js           # Frontend logic & API calls
└── start.bat            # One-click launcher
```

## 🛡️ License
MIT
