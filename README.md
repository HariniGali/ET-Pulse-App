# ET Pulse — AI-Powered Personalised News Platform

> **ET Gen AI Hackathon 2026** · AI Native news experience

ET Pulse is an AI-native news intelligence platform that delivers live, personalised news briefings tailored to who you are. Professionals, investors, founders, and students each get a feed curated to their world — powered by **Gemini 2.5 Flash** for real-time grounded retrieval.

What sets ET Pulse apart is **Meera** — an AI video anchor powered by D-ID — who presents your personalised briefing in a human-like broadcast format, making news feel less like something you read and more like something you experience.

---

## Features

### 🎯 Personalised Onboarding
Users are segmented into four personas: **Working Professional**, **Investor**, **Startup Founder**, and **Student**. Working Professionals can also select their industry, enabling deeper contextual targeting of news.

### 📰 Live Personalised News Feed
News is fetched in real-time using Gemini 2.5 Flash with Google Search grounding. Each feed is dynamically curated based on user persona — market trends for investors, funding news for founders, placements and opportunities for students, and industry updates for professionals.

### 🎙️ Meera — AI Video Anchor
A personalised video briefing generated using D-ID, where Meera delivers a concise summary of the most relevant news, creating a familiar and engaging experience similar to a news broadcast.

### 💬 Ask Meera — Interactive Q&A
Users can ask questions about the news they see. The system uses semantic search (ChromaDB + MiniLM embeddings) to retrieve relevant context and generate precise answers.

### 📊 LLM Cost Tracker
Every AI call is logged with token usage, latency, and estimated cost, enabling transparency and optimisation for production scalability.

### ⚡ Prefetch Optimisation
News retrieval begins as soon as the user selects their persona/industry, significantly reducing perceived latency and improving user experience.

---

## Setup

### 1. Clone and Install

```bash
git clone https://github.com/YOUR_USERNAME/et-pulse.git
cd et-pulse
pip install -r requirements.txt
```

### 2. Configure API Keys

```bash
cp .env.example .env
```

Edit `.env`:

```env
GEMINI_API_KEY=your_gemini_api_key_here
D_ID_API_KEY=your_d_id_api_key_here
```

### 3. Configure D-ID Avatar

In `app.py`, set your real avatar and sentiment IDs:

```python
D_ID_AVATAR_ID    = "your_real_avatar_id"
D_ID_SENTIMENT_ID = "your_real_sentiment_id"
```

### 4. Run

```bash
python app.py
```

Open [http://localhost:5000](http://localhost:5000) in your browser.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python · Flask · Flask-CORS |
| AI / LLM | Gemini 2.5 Flash (google-genai SDK) |
| News Grounding | Gemini Google Search tool |
| Video Anchor | D-ID Expressives API |
| Embeddings | all-MiniLM-L6-v2 (local) · Gemini text-embedding-004 (fallback) |
| Vector Store | ChromaDB EphemeralClient (in-memory) |
| Frontend | Vanilla JS · CSS |

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/news` | Fetch live personalised news |
| `POST` | `/api/news/prefetch` | Start news fetch in background |
| `POST` | `/api/video` | Trigger video generation |
| `POST` | `/api/video/status` | Poll video status |
| `POST` | `/api/ask` | Ask Meera questions |
| `GET` | `/api/llm-log` | View LLM usage and cost |
| `POST` | `/api/clear-cache` | Clear cached data |
| `GET` | `/api/debug` | Inspect application state |

---

## Onboarding Flow

```
Select Persona
    ├── Working Professional → Select Industry → Personalised Feed
    ├── Investor             → Feed
    ├── Startup Founder      → Feed
    └── Student              → Feed
```

---

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `GEMINI_API_KEY` | Yes | Google AI Studio API key |
| `D_ID_API_KEY` | Yes | D-ID API key |

---

## Notes

- Video generation is asynchronous; the frontend polls for completion.
- ChromaDB runs in-memory and resets on server restart.
- News is re-fetched and re-embedded on each session for freshness and relevance.

---

## Hackathon Submission

Built for the **ET  Gen AI Hackathon 2026** by **Team Ace of Case**.
