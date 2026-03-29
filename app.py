# ═══════════════════════════════════════════════════════════════
# ET PULSE — Personalised News App
# ═══════════════════════════════════════════════════════════════

import os, json, re, time, threading, warnings, datetime, pathlib, urllib.request, urllib.error, base64
warnings.filterwarnings("ignore", category=DeprecationWarning)

try:
    from dotenv import load_dotenv
    load_dotenv()
    print("[config] .env loaded")
except ImportError:
    pass

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "your_gemini_api_key_here")
D_ID_API_KEY   = os.environ.get("D_ID_API_KEY",   "your_d_id_api_key_here")

D_ID_AVATAR_ID    = "public_amber_casual@avt_PfMblk"
D_ID_SENTIMENT_ID = "snt_aBC123ABc"

from flask import Flask, request, jsonify, Response, send_from_directory, render_template
from flask_cors import CORS
from google import genai
from google.genai import types
import chromadb
from chromadb import EmbeddingFunction

app = Flask(__name__)
CORS(app)

VIDEOS_DIR = pathlib.Path("static/videos")
VIDEOS_DIR.mkdir(parents=True, exist_ok=True)

_news_cache   = {}   # key: f"{persona_key}:{industry}:{topics_str}" → articles
_script_cache = {}
_video_cache  = {}
_chroma_lock  = threading.Lock()
_llm_log      = []

def _log_call(model, purpose, prompt_chars, response_chars, latency_s):
    pt = prompt_chars // 4
    rt = response_chars // 4
    cost = 0.0 if any(x in model for x in ["d-id","MiniLM"]) else \
           (pt/1_000_000*0.15) + (rt/1_000_000*0.60)
    r = {"id":len(_llm_log)+1,
         "timestamp":datetime.datetime.now().strftime("%H:%M:%S"),
         "model":model,"purpose":purpose,
         "prompt_tokens":pt,"response_tokens":rt,"total_tokens":pt+rt,
         "latency_s":round(latency_s,2),"cost_usd":round(cost,4)}
    _llm_log.append(r)
    print(f"[LLM] {r['timestamp']} | {model} | {purpose} | {r['total_tokens']} tok | {latency_s:.1f}s | ${cost:.4f}")
    return r

def get_client():
    return genai.Client(api_key=GEMINI_API_KEY)

_miniLM = None
def _get_miniLM():
    global _miniLM
    if _miniLM is not None: return _miniLM
    try:
        from sentence_transformers import SentenceTransformer
        _miniLM = SentenceTransformer("all-MiniLM-L6-v2")
        print("[Embed] MiniLM loaded")
        return _miniLM
    except Exception as e:
        print(f"[Embed] MiniLM failed ({e}), using Gemini fallback")
        return None

class MiniLMEF(EmbeddingFunction):
    def __init__(self): super().__init__()
    def __call__(self, input):
        if isinstance(input, str): input = [input]
        model = _get_miniLM()
        if model:
            t0 = time.time()
            vecs = model.encode(input, normalize_embeddings=True)
            _log_call("all-MiniLM-L6-v2","embed",sum(len(t) for t in input),len(vecs)*384,time.time()-t0)
            return [v.tolist() for v in vecs]
        client = get_client()
        out = []
        for text in input:
            t0 = time.time()
            res = client.models.embed_content(model="text-embedding-004", contents=text)
            _log_call("text-embedding-004","embed",len(text),768*4,time.time()-t0)
            out.append(list(res.embeddings[0].values) if res.embeddings else [0.0]*768)
        return out

try:
    _chroma = chromadb.EphemeralClient()
except Exception:
    _chroma = chromadb.Client()
_col = _chroma.get_or_create_collection(name="news", embedding_function=MiniLMEF())

TOPIC_COLORS = {
    "AI & work":"#7c3aed","Stock markets":"#f5a623","Personal finance":"#059669",
    "Tech industry":"#2563eb","Career & hiring":"#db2777","Startups & funding":"#16a34a",
    "RBI & economy":"#d97706","Global business":"#0891b2","Leadership":"#7c3aed","Real estate":"#dc2626",
}

# ── fetch_news accepts industry + topics for personalised query ──
PERSONA_DEFAULT_QUERIES = {
    "investor":        ("Find 6 most important India financial news TODAY for a retail investor. "
                        "Focus: Sensex, Nifty, FII/DII data, earnings, IPOs, commodities, RBI. Use Google Search."),
    "startup_founder": ("Find 6 most important India startup news TODAY for a founder. "
                        "Focus: funding rounds, SEBI updates, regulatory, product launches, VC sentiment. Use Google Search."),
    "student":         ("Find 6 most important India news TODAY for a college student. "
                        "Focus: placements, new skill trends, government schemes, exam news, entry-level jobs. Use Google Search."),
}

def fetch_news(industry: str, topics: list, persona_key: str = "working_professional") -> list:
    cache_key = f"{persona_key}:{industry}:{','.join(sorted(topics))}"
    if cache_key in _news_cache: return _news_cache[cache_key]

    client = get_client()
    topics_str = ", ".join(topics) if topics else "general business news"

    system_prompt = (
        "You are a news research assistant. Find 6 important India news stories using Google Search "
        "and return them in this EXACT format — one article per block, separated by ---:\n\n"
        "TITLE: <headline>\nSUMMARY: <exactly 2 sentences: what happened and why it matters>\n"
        "SOURCE: <publication name>\nURL: <article URL>\n"
        "TOPIC: <one of: AI & work / Stock markets / Personal finance / Tech industry / "
        "Career & hiring / Startups & funding / RBI & economy / Global business / Leadership / Real estate>\n"
        "---\n\nReturn exactly 4 blocks. No extra commentary."
    )
    if persona_key in PERSONA_DEFAULT_QUERIES:
        user_query = PERSONA_DEFAULT_QUERIES[persona_key]
    else:
        user_query = (
            f"Find the 6 most important India business news stories TODAY for a working professional "
            f"in the {industry} industry who is specifically interested in: {topics_str}. "
            f"Prioritise stories relevant to {industry} professionals. Use Google Search."
        )

    t0 = time.time()
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=user_query,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            tools=[types.Tool(google_search=types.GoogleSearch())],
            temperature=0.2,
            max_output_tokens=1200,
            thinking_config=types.ThinkingConfig(thinking_budget=0),
        ),
    )
    raw = ""
    if hasattr(response,"text") and response.text:
        raw = response.text.strip()
    elif response.candidates:
        for part in response.candidates[0].content.parts:
            if hasattr(part,"text") and part.text: raw += part.text

    _log_call("gemini-2.5-flash", f"fetch_news:{industry}",
              len(user_query)+len(system_prompt), len(raw), time.time()-t0)

    articles = []
    for block in re.split(r"\n?---\n?", raw.strip()):
        block = block.strip()
        if not block: continue
        art = {}
        for line in block.splitlines():
            line = line.strip()
            if   line.startswith("TITLE:"):   art["title"]   = line[6:].strip()
            elif line.startswith("SUMMARY:"): art["summary"] = line[8:].strip()
            elif line.startswith("SOURCE:"):  art["source"]  = line[7:].strip()
            elif line.startswith("URL:"):     art["url"]     = line[4:].strip()
            elif line.startswith("TOPIC:"):   art["topic"]   = line[6:].strip()
        if art.get("title") and art.get("summary"): articles.append(art)

    if not articles:
        print("[fetch_news] Delimiter failed, trying JSON fallback...")
        clean = re.sub(r"^```(?:json)?\s*","",raw.strip())
        clean = re.sub(r"\s*```$","",clean.strip())
        m = re.search(r"\[.*\]", clean, re.DOTALL)
        if m: clean = m.group(0)
        clean = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]","",clean)
        articles = json.loads(clean)

    for i,a in enumerate(articles[:6]):
        a["id"]    = i
        a["color"] = TOPIC_COLORS.get(a.get("topic",""), "#f5a623")
        a.setdefault("url","https://economictimes.indiatimes.com")
        a.setdefault("source","Economic Times")
        a.setdefault("topic","Tech industry")

    articles = articles[:6]
    _news_cache[cache_key] = articles

    with _chroma_lock:
        docs  = [f"{a['title']}. {a['summary']}" for a in articles]
        ids   = [f"wp_{i}" for i in range(len(articles))]
        metas = [{"title":a["title"],"source":a["source"],"topic":a["topic"]} for a in articles]
        try:
            ex = _col.get(ids=ids)
            if ex["ids"]: _col.delete(ids=ex["ids"])
        except Exception: pass
        _col.add(documents=docs, ids=ids, metadatas=metas)

    return articles

def build_script(articles, industry, topics):
    if not articles: return ""
    client    = get_client()
    headlines = "\n".join(f"- {a['title']}: {a['summary']}" for a in articles[:4])
    topics_str = ", ".join(topics) if topics else "business news"
    prompt = (
        f"Write a 60-second TV news script for Meera, an AI news anchor on ET Pulse.\n"
        f"Audience: working professionals in the {industry} industry interested in {topics_str}.\n"
        f"Based on these live stories:\n{headlines}\n\n"
        "Rules: Open with one punchy hook. Cover 3 stories naturally. End with a forward-looking closer. "
        "Max 120 words, no stage directions, no markdown. Meera's tone: authoritative but warm."
    )
    t0 = time.time()
    r  = client.models.generate_content(
        model="gemini-2.5-flash", contents=prompt,
        config=types.GenerateContentConfig(temperature=0.7,
               thinking_config=types.ThinkingConfig(thinking_budget=0)),
    )
    text = r.text if (hasattr(r,"text") and r.text) else \
           (r.candidates[0].content.parts[0].text if r.candidates else "")
    _log_call("gemini-2.5-flash","build_script",len(prompt),len(text),time.time()-t0)
    return text.strip()

def generate_video(cache_key, script):
    if cache_key in _video_cache and not _video_cache[cache_key].startswith("__"):
        return _video_cache[cache_key]

    auth    = base64.b64encode(f"{D_ID_API_KEY}:".encode()).decode()
    headers = {"Authorization":f"Basic {auth}","Content-Type":"application/json","Accept":"application/json"}

    short_script = script[:500].rsplit(".",1)[0]+"." if len(script)>500 else script
    print(f"[D-ID] Script: {len(short_script)} chars")

    body = {"avatar_id":D_ID_AVATAR_ID,"sentiment_id":D_ID_SENTIMENT_ID,
            "script":{"type":"text","input":short_script}}
    t0 = time.time()
    print(f"[D-ID] POST /expressives — avatar:{D_ID_AVATAR_ID} sentiment:{D_ID_SENTIMENT_ID}")
    try:
        req = urllib.request.Request("https://api.d-id.com/expressives",
                                     data=json.dumps(body).encode(), headers=headers, method="POST")
        with urllib.request.urlopen(req) as resp:
            cr = json.loads(resp.read())
    except urllib.error.HTTPError as e:
        err = e.read().decode()
        print(f"[D-ID] {e.code}: {err}")
        if e.code in (404,500):
            print("[D-ID] Retrying without sentiment_id...")
            body.pop("sentiment_id",None)
            req2 = urllib.request.Request("https://api.d-id.com/expressives",
                                          data=json.dumps(body).encode(), headers=headers, method="POST")
            try:
                with urllib.request.urlopen(req2) as r2:
                    cr = json.loads(r2.read())
            except urllib.error.HTTPError as e2:
                raise RuntimeError(f"D-ID {e2.code}: {e2.read().decode()}")
        else:
            raise RuntimeError(f"D-ID {e.code}: {err}")

    exp_id = cr.get("id")
    if not exp_id: raise RuntimeError(f"No id: {cr}")
    print(f"[D-ID] Created: {exp_id}")
    _log_call("d-id/expressives",f"create",len(short_script),0,time.time()-t0)

    poll_url = f"https://api.d-id.com/expressives/{exp_id}"
    while True:
        time.sleep(10)
        elapsed = int(time.time()-t0)
        print(f"[D-ID] Polling ({elapsed}s)...")
        try:
            req = urllib.request.Request(poll_url, headers=headers, method="GET")
            with urllib.request.urlopen(req) as resp:
                sr = json.loads(resp.read())
        except urllib.error.HTTPError as e:
            print(f"[D-ID] Poll {e.code} retrying..."); continue
        status = sr.get("status","")
        print(f"[D-ID] Status: {status}")
        if status == "done":
            result_url = sr.get("result_url","")
            print(f"[D-ID] Done! duration={sr.get('duration','?')}s")
            break
        elif status in ("error","rejected"):
            raise RuntimeError(f"D-ID error: {sr}")

    filename = f"meera_{int(time.time())}.mp4"
    filepath = str(VIDEOS_DIR / filename)
    urllib.request.urlretrieve(result_url, filepath)
    _log_call("d-id/expressives","downloaded",0,0,time.time()-t0)
    print(f"[D-ID] Saved: {filepath}")
    _video_cache[cache_key] = filename
    return filename

def answer_question(question, industry, topics):
    with _chroma_lock:
        results = _col.query(query_texts=[question], n_results=3)
    context_docs = results["documents"][0] if results["documents"] else []
    context = "\n\n".join(context_docs) if context_docs else "No relevant articles found."
    client = get_client()
    topics_str = ", ".join(topics) if topics else "business"
    prompt = (
        f"You are Meera, a helpful AI news assistant on ET Pulse.\n"
        f"The user is a working professional in {industry} interested in {topics_str}.\n\n"
        f"Context — today's news:\n{context}\n\nQuestion: {question}\n\n"
        "Answer in 2-3 clear sentences using the context. "
        "If the context doesn't cover it, answer from general knowledge and say so."
    )
    t0 = time.time()
    r  = client.models.generate_content(
        model="gemini-2.5-flash", contents=prompt,
        config=types.GenerateContentConfig(temperature=0.4,
               thinking_config=types.ThinkingConfig(thinking_budget=0)),
    )
    text = r.text if (hasattr(r,"text") and r.text) else \
           (r.candidates[0].content.parts[0].text if r.candidates else "I could not generate an answer.")
    _log_call("gemini-2.5-flash","answer_question",len(prompt),len(text),time.time()-t0)
    return text.strip()

# ── API Routes ───────────────────────────────────────────────────
@app.route("/api/news", methods=["POST"])
def api_news():
    body      = request.get_json() or {}
    persona_k = body.get("persona", "working_professional")
    industry  = body.get("industry", "Technology")
    topics    = body.get("topics", ["AI & work", "Tech industry"])
    try:
        articles = fetch_news(industry, topics, persona_k)
        return jsonify({"articles": articles})
    except Exception as e:
        import traceback; err=traceback.format_exc()
        print(f"[ERROR] fetch_news:\n{err}")
        return jsonify({"error":str(e),"detail":err[-500:]}),500

@app.route("/api/video", methods=["POST"])
def api_video():
    body     = request.get_json() or {}
    industry = body.get("industry", "Technology")
    topics   = body.get("topics", ["AI & work", "Tech industry"])
    cache_key = f"wp:{industry}"

    cached = _video_cache.get(cache_key,"")
    if cached and not cached.startswith("__"):
        return jsonify({"status":"ready","url":f"/static/videos/{cached}",
                        "script":_script_cache.get(cache_key,"")})
    if cached == "__generating__": return jsonify({"status":"generating"})
    if cached.startswith("__error__"): return jsonify({"status":"error","message":cached[9:]})

    _video_cache[cache_key] = "__generating__"
    def _gen():
        try:
            _t = topics if topics else ["AI & work","Tech industry"]
            arts = fetch_news(industry, _t)
            if cache_key not in _script_cache:
                _script_cache[cache_key] = build_script(arts, industry, _t)
            generate_video(cache_key, _script_cache[cache_key])
        except Exception as e:
            import traceback; print(f"[D-ID ERROR]\n{traceback.format_exc()}")
            _video_cache[cache_key] = f"__error__{e}"
    threading.Thread(target=_gen, daemon=True).start()
    return jsonify({"status":"generating"})

@app.route("/api/video/status", methods=["POST"])
def api_video_status():
    body     = request.get_json() or {}
    industry = body.get("industry","Technology")
    topics   = body.get("topics",["AI & work"])
    cache_key = f"wp:{industry}"
    filename  = _video_cache.get(cache_key,"")
    if not filename:                    return jsonify({"status":"not_started"})
    if filename == "__generating__":    return jsonify({"status":"generating"})
    if filename.startswith("__error__"):return jsonify({"status":"error","message":filename[9:]})
    return jsonify({"status":"ready","url":f"/static/videos/{filename}",
                    "script":_script_cache.get(cache_key,"")})

@app.route("/api/ask", methods=["POST"])
def api_ask():
    body     = request.get_json() or {}
    question = body.get("question","").strip()
    industry = body.get("industry","Technology")
    topics   = body.get("topics",["AI & work"])
    if not question: return jsonify({"error":"No question"}),400
    try:
        return jsonify({"answer": answer_question(question, industry, topics)})
    except Exception as e:
        return jsonify({"error":str(e)}),500

@app.route("/api/llm-log")
def api_llm_log():
    return jsonify({"calls":_llm_log,"totals":{
        "calls":len(_llm_log),
        "total_tokens":sum(r["total_tokens"] for r in _llm_log),
        "total_cost":round(sum(r["cost_usd"] for r in _llm_log),4)}})

@app.route("/api/clear-cache", methods=["POST"])
def api_clear_cache():
    _news_cache.clear(); _script_cache.clear()
    return jsonify({"ok":True})

@app.route("/static/videos/<path:filename>")
def serve_video(filename):
    return send_from_directory(VIDEOS_DIR, filename)

@app.route("/api/debug")
def api_debug():
    return jsonify({
        "status":"running",
        "video_cache":_video_cache,
        "news_cache_keys":list(_news_cache.keys()),
        "video_files_on_disk":[str(p) for p in VIDEOS_DIR.glob("*.mp4")],
        "llm_calls":len(_llm_log),
        "chroma_count":_col.count(),
        "gemini_key_set":bool(GEMINI_API_KEY and GEMINI_API_KEY != "your_gemini_api_key_here"),
        "did_key_set":bool(D_ID_API_KEY and D_ID_API_KEY != "your_d_id_api_key_here"),
    })


@app.route("/api/news/prefetch", methods=["POST"])
def api_news_prefetch():
    """Called the moment user picks industry — starts fetching in background
    so news is ready by the time the dashboard fully loads."""
    body      = request.get_json() or {}
    persona_k = body.get("persona", "working_professional")
    industry  = body.get("industry", "Technology")
    topics    = body.get("topics", [])
    cache_key = f"{persona_k}:{industry}:{','.join(sorted(topics))}"
    if cache_key not in _news_cache:
        def _prefetch():
            try: fetch_news(industry, topics, persona_k)
            except Exception as e: print(f"[prefetch] {e}")
        threading.Thread(target=_prefetch, daemon=True).start()
        return jsonify({"status": "prefetching"})
    return jsonify({"status": "cached"})

@app.route("/")
def index():
    return render_template("index.html")

if __name__ == "__main__":
    print("\n" + "="*54)
    print("  ET Pulse — AI News Platform")
    print("="*54)
    print("  Open: http://localhost:5000")
    print("="*54 + "\n")
    app.run(host="0.0.0.0", port=5000, debug=False)
