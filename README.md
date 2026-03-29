# ET Pulse — AI-Powered Personalised News Platform

> **ET AI Hackathon 2026** · Personalised news intelligence for every Indian

ET Pulse delivers a personalised news briefing for every Indian — whether you're a working professional, investor, startup founder, or student. Powered by **Gemini 2.5 Flash** with Google Search grounding, an AI video anchor named **Meera** (D-ID), and a context-aware Q&A assistant.

---

## Features

- **Personalised onboarding** — 4 personas: Working Professional, Investor, Startup Founder, and Student. Working Professionals also pick their industry for even deeper personalisation.
- **Live news feed** — 4 articles fetched in real-time via Gemini 2.5 Flash + Google Search, uniquely tailored to each persona — markets for Investors, funding news for Founders, placements for Students.
- **Meera — AI Anchor** — D-ID generates a personalised video briefing delivered by Meera, your named AI anchor.
- **Ask Meera** — Semantic Q&A over today's articles powered by ChromaDB + all-MiniLM-L6-v2 embeddings.
- **LLM Cost Tracker** — Every Gemini and D-ID call logged with tokens, latency, and estimated cost.
- **Prefetch optimisation** — News fetch starts as soon as industry is selected, reducing perceived latency.

---

## Project Structure

```
et-pulse/
├── app.py                  # Flask backend — all routes and AI logic
├── templates/
│   └── index.html          # Single-page frontend (onboarding + feed + video + chat)
├── static/
│   └── videos/             # D-ID generated .mp4 files served here
├── requirements.txt
├── .env.example            # Copy to .env and add your API keys
├── .gitignore
└── README.md
```

---

## Setup

### 1. Clone and install

```bash
git clone https://github.com/YOUR_USERNAME/et-pulse.git
cd et-pulse
pip install -r requirements.txt
```

### 2. Configure API keys

```bash
cp .env.example .env
```

Edit `.env`:

```
GEMINI_API_KEY=your_gemini_api_key_here
D_ID_API_KEY=your_d_id_api_key_here
```

### 3. Configure D-ID avatar

In `app.py`, set your real avatar and sentiment IDs (get them from `GET /expressives/avatars`):

```python
D_ID_AVATAR_ID    = "your_real_avatar_id"
D_ID_SENTIMENT_ID = "your_real_sentiment_id"
```

### 4. Run

```bash
python app.py
```

Open **http://localhost:5000** in your browser.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python · Flask · Flask-CORS |
| AI / LLM | Gemini 2.5 Flash (google-genai SDK) |
| News grounding | Gemini Google Search tool |
| Video anchor | D-ID Expressives API |
| Embeddings | all-MiniLM-L6-v2 (local) · Gemini text-embedding-004 (fallback) |
| Vector store | ChromaDB EphemeralClient (in-memory) |
| Frontend | Vanilla JS · CSS · Playfair Display + DM Sans |

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/news` | Fetch live personalised news |
| POST | `/api/news/prefetch` | Start news fetch in background (called on industry select) |
| POST | `/api/video` | Trigger D-ID video generation |
| POST | `/api/video/status` | Poll video generation status |
| POST | `/api/ask` | Ask Meera a question (semantic Q&A) |
| GET  | `/api/llm-log` | LLM call tracker (tokens, cost, latency) |
| POST | `/api/clear-cache` | Clear news and video cache |
| GET  | `/api/debug` | Full app state dump |

---

## Onboarding Flow

```
Screen 1: Select persona
    ├── Working Professional → Screen 2: Select industry → Feed
    ├── Investor             → Feed directly
    ├── Startup Founder      → Feed directly
    └── Student              → Feed directly
```

---

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `GEMINI_API_KEY` | Yes | Google AI Studio API key |
| `D_ID_API_KEY` | Yes | D-ID API key for Meera video generation |

---

## Notes

- Videos are generated asynchronously. The frontend polls `/api/video/status` every 8 seconds.
- ChromaDB is in-memory and resets on server restart. Articles are re-embedded on each news fetch.
- The `static/videos/` folder is git-ignored. Generated `.mp4` files are stored locally during the session.

---

## Hackathon Submission

Built for the **ET AI Hackathon 2026** by the ET Pulse team.
