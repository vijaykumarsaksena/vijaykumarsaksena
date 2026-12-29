#!/usr/bin/env python3
"""
BharatAI Pro — Local Offline Viewer & Human-in-the-Loop (HITL) Approval App
Owner: V. K. Saksena (Bhoja, Begusarai, Bihar 848202)
Stack: 100% Offline-First | Bound to 127.0.0.1 | SQLite WAL + FTS5 | Ollama qwen2.5:1.5b
Security: Code-on-GitHub, Data-Offline (SQLite stored outside Git repo in ../bharatai_data/)
"""

import json
import os
import sqlite3
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

from flask import Flask, jsonify, redirect, render_template_string, request, url_for

APP_HOST = "127.0.0.1"
APP_PORT = int(os.environ.get("BHARATAI_PORT", "5000"))
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
DEFAULT_MODEL = os.environ.get("BHARATAI_MODEL", "qwen2.5:1.5b")

# Store SQLite strictly OUTSIDE the Git repository folder (Code-on-GitHub, Data-Offline)
REPO_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("BHARATAI_DATA_DIR", str(REPO_DIR.parent / "bharatai_data")))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "bharatai_local.db"

app = Flask(__name__)

PILLARS = [
    "AI Gurukul",
    "Cyber-Raksha & KDSP",
    "Kisan Mitra",
    "Vansh-Raksha",
]

SEED_NOTES = [
    (
        "AI Gurukul",
        "Python if-else (खेती उदाहरण)",
        "Python में if-else खेत की सिंचाई के फैसले जैसा होता है: अगर मिट्टी सूखी है (if), तो पंप चालू करो, वरना (else) पंप बंद रखो।",
        "approved",
    ),
    (
        "Cyber-Raksha & KDSP",
        "Zero-Trust OTP और हेल्पलाइन 1930",
        "कोई भी बैंक, पुलिस या सरकारी विभाग फोन पर OTP, PIN या पासवर्ड नहीं माँगता। डिजिटल ठगी होने पर तुरंत 1930 पर कॉल करें और cybercrime.gov.in पर शिकायत दर्ज करें। KDSP भोजा (8210684331) की सक्रिय सेवाएँ: RTPS, Bihar Bhumi, NBPDCL, Smart Dukaan (₹499 व ₹1,299)।",
        "approved",
    ),
    (
        "Kisan Mitra",
        "आलू और मक्का सिंचाई व नमी प्रबंधन",
        "आलू और मक्का की फसल में हल्की और समय पर सिंचाई करें ताकि मिट्टी में बराबर नमी रहे और जल-भराव न हो। किसी भी खाद या दवा की सटीक मात्रा के लिए पैकेट के निर्देश या नज़दीकी कृषि विशेषज्ञ (KVK) से पुष्टि अवश्य करें।",
        "approved",
    ),
    (
        "Vansh-Raksha",
        "ऑफलाइन वंशावली सुरक्षा नियम",
        "पारिवारिक वंशावली और पूर्वजों के रिकॉर्ड को अनजान वेबसाइट पर न डालें। इन्हें केवल अपने निजी ऑफलाइन डिवाइस, SQLite डेटाबेस और AES-256 एन्क्रिप्टेड USB बैकअप में सुरक्षित रखें।",
        "approved",
    ),
]


def get_db():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    return conn


def init_db():
    conn = get_db()
    with conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS knowledge_notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pillar TEXT NOT NULL,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts
            USING fts5(title, content, pillar, content='knowledge_notes', content_rowid='id')
            """
        )
        conn.execute(
            """
            CREATE TRIGGER IF NOT EXISTS knowledge_ai AFTER INSERT ON knowledge_notes BEGIN
                INSERT INTO knowledge_fts(rowid, title, content, pillar)
                VALUES (new.id, new.title, new.content, new.pillar);
            END;
            """
        )
        conn.execute(
            """
            CREATE TRIGGER IF NOT EXISTS knowledge_ad AFTER DELETE ON knowledge_notes BEGIN
                INSERT INTO knowledge_fts(knowledge_fts, rowid, title, content, pillar)
                VALUES ('delete', old.id, old.title, old.content, old.pillar);
            END;
            """
        )
        conn.execute(
            """
            CREATE TRIGGER IF NOT EXISTS knowledge_au AFTER UPDATE ON knowledge_notes BEGIN
                INSERT INTO knowledge_fts(knowledge_fts, rowid, title, content, pillar)
                VALUES ('delete', old.id, old.title, old.content, old.pillar);
                INSERT INTO knowledge_fts(rowid, title, content, pillar)
                VALUES (new.id, new.title, new.content, new.pillar);
            END;
            """
        )
        count = conn.execute("SELECT COUNT(*) FROM knowledge_notes").fetchone()[0]
        if count == 0:
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            for pillar, title, content, status in SEED_NOTES:
                conn.execute(
                    "INSERT INTO knowledge_notes (pillar, title, content, status, created_at) VALUES (?, ?, ?, ?, ?)",
                    (pillar, title, content, status, now),
                )
    conn.close()


def search_local_rag(query_text, limit=3):
    conn = get_db()
    tokens = [t.strip() for t in query_text.replace("?", " ").replace("।", " ").split() if len(t.strip()) >= 2]
    rows = []
    if tokens:
        fts_query = " OR ".join(f'"{t}"' for t in tokens[:6])
        try:
            rows = conn.execute(
                """
                SELECT n.id, n.pillar, n.title, n.content
                FROM knowledge_fts f
                JOIN knowledge_notes n ON n.id = f.rowid
                WHERE knowledge_fts MATCH ? AND n.status = 'approved'
                LIMIT ?
                """,
                (fts_query, limit),
            ).fetchall()
        except sqlite3.OperationalError:
            rows = []
    if not rows:
        like_pat = f"%{query_text.strip()}%"
        rows = conn.execute(
            """
            SELECT id, pillar, title, content
            FROM knowledge_notes
            WHERE status = 'approved' AND (title LIKE ? OR content LIKE ? OR pillar LIKE ?)
            LIMIT ?
            """,
            (like_pat, like_pat, like_pat, limit),
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def check_ollama_status():
    try:
        req = urllib.request.Request(f"{OLLAMA_URL}/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=2) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            models = [m.get("name", "") for m in data.get("models", [])]
            return True, models
    except Exception:
        return False, []


def ask_local_ollama(question, rag_hits):
    context_lines = [f"[{h['pillar']}] {h['title']}: {h['content']}" for h in rag_hits]
    context_block = "\n".join(context_lines) if context_lines else "कोई लोकल रिकॉर्ड नहीं मिला।"

    prompt = (
        "नीचे दिए गए लोकल SQLite रिकॉर्ड को पहली प्राथमिकता देते हुए 2 से 3 छोटे, सरल हिंदी वाक्यों में उत्तर दो। "
        "कोई मार्कडाउन स्टार या लिस्ट मत लिखो। जो पक्का न पता हो, उसे मन से मत गढ़ो।\n\n"
        f"लोकल रिकॉर्ड:\n{context_block}\n\n"
        f"सवाल: {question}\nउत्तर:"
    )

    payload = json.dumps(
        {
            "model": DEFAULT_MODEL,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.35, "num_predict": 140},
        }
    ).encode("utf-8")

    try:
        req = urllib.request.Request(
            f"{OLLAMA_URL}/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=45) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            return result.get("response", "").strip(), True
    except (urllib.error.URLError, TimeoutError, Exception) as exc:
        if rag_hits:
            fallback = f"(Ollama अभी बंद है — सीधे लोकल SQLite से उत्तर): {rag_hits[0]['content']}"
        else:
            fallback = (
                f"लोकल Ollama ({OLLAMA_URL}) अभी सक्रिय नहीं है ({exc.__class__.__name__}) "
                "और लोकल SQLite में मिलता-जुलता रिकॉर्ड नहीं मिला। कृपया Ollama चालू करें या नया नोट जोड़ें।"
            )
        return fallback, False


HTML_TEMPLATE = """<!doctype html>
<html lang="hi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>BharatAI Pro — Offline Local Viewer</title>
<style>
  * { box-sizing: border-box; }
  body { font-family: Arial, "Noto Sans Devanagari", sans-serif; background: #fff; color: #000; margin: 0; padding: 16px; line-height: 1.5; }
  .wrap { max-width: 960px; margin: 0 auto; }
  header { border-bottom: 2px solid #000; padding-bottom: 10px; margin-bottom: 16px; display: flex; justify-content: space-between; align-items: baseline; flex-wrap: wrap; gap: 8px; }
  h1 { margin: 0; font-size: 20px; }
  .meta { font-size: 13px; }
  .badge { display: inline-block; border: 1px solid #000; padding: 2px 8px; font-size: 12px; font-weight: bold; }
  .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
  @media (max-width: 720px) { .grid { grid-template-columns: 1fr; } }
  .card { border: 1.5px solid #000; padding: 12px; margin-bottom: 16px; }
  .card h2 { margin: 0 0 10px 0; font-size: 16px; border-bottom: 1px solid #000; padding-bottom: 4px; }
  label { display: block; font-size: 13px; font-weight: bold; margin-top: 8px; }
  input[type=text], select, textarea { width: 100%; padding: 8px; border: 1px solid #000; font-size: 14px; background: #fff; color: #000; }
  button { margin-top: 10px; padding: 7px 14px; border: 1.5px solid #000; background: #000; color: #fff; cursor: pointer; font-size: 13px; font-weight: bold; }
  button.sec { background: #fff; color: #000; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th, td { border: 1px solid #000; padding: 6px 8px; text-align: left; vertical-align: top; }
  th { background: #f2f2f2; }
  .ans-box { margin-top: 10px; padding: 10px; border: 1.5px dashed #000; background: #fafafa; }
  .actions form { display: inline; }
  .actions button { margin-top: 2px; padding: 4px 8px; font-size: 12px; }
  footer { margin-top: 20px; border-top: 1px solid #000; padding-top: 8px; font-size: 12px; }
  @media print { .no-print { display: none; } }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>BharatAI Pro — Offline Local Viewer (127.0.0.1)</h1>
      <div class="meta">वी. के. सक्सेना | भोजा, बेगूसराय | Code-on-GitHub, Data-Offline</div>
    </div>
    <div class="meta">
      <span class="badge">SQLite: {{ db_path }}</span>
      <span class="badge">Ollama: {{ "ONLINE (" + default_model + ")" if ollama_ok else "OFFLINE (SQLite Fallback)" }}</span>
    </div>
  </header>

  <div class="grid">
    <div class="card">
      <h2>1. लोकल RAG सवाल पूछें (Local First)</h2>
      <form method="post" action="{{ url_for('ask') }}">
        <label for="question">अपना सवाल लिखें (हिंदी / अंगिका / अंग्रेज़ी):</label>
        <input type="text" id="question" name="question" value="{{ question or '' }}" placeholder="उदाहरण: OTP माँगने पर क्या करें?" required>
        <button type="submit">लोकल उत्तर देखें</button>
        <button type="button" class="sec no-print" onclick="window.print()">A4 प्रिंट करें</button>
      </form>
      {% if answer %}
      <div class="ans-box">
        <strong>उत्तर ({{ "Ollama + SQLite" if used_ollama else "SQLite Offline" }}):</strong><br>
        {{ answer }}
        {% if hits %}
          <hr>
          <small><strong>मिले हुए लोकल रिकॉर्ड:</strong>
          {% for h in hits %}[{{ h.pillar }}: {{ h.title }}] {% endfor %}</small>
        {% endif %}
      </div>
      {% endif %}
    </div>

    <div class="card no-print">
      <h2>2. नया ऑफलाइन नोट जोड़ें (HITL अनुमोदन हेतु)</h2>
      <form method="post" action="{{ url_for('add_note') }}">
        <label for="pillar">स्तंभ चुनें:</label>
        <select id="pillar" name="pillar">
          {% for p in pillars %}
          <option value="{{ p }}">{{ p }}</option>
          {% endfor %}
        </select>
        <label for="title">शीर्षक:</label>
        <input type="text" id="title" name="title" placeholder="संक्षिप्त शीर्षक" required>
        <label for="content">विवरण:</label>
        <textarea id="content" name="content" rows="3" placeholder="यहाँ ऑफलाइन जानकारी लिखें..." required></textarea>
        <button type="submit">Pending सूची में सेव करें</button>
      </form>
    </div>
  </div>

  <div class="card">
    <h2>3. Human-in-the-Loop (HITL) अनुमोदन व लोकल रिकॉर्ड ({{ notes|length }})</h2>
    <table>
      <thead>
        <tr>
          <th>ID</th>
          <th>स्तंभ</th>
          <th>शीर्षक व सामग्री</th>
          <th>स्थिति</th>
          <th class="no-print">कार्रवाई</th>
        </tr>
      </thead>
      <tbody>
        {% for n in notes %}
        <tr>
          <td>{{ n.id }}</td>
          <td>{{ n.pillar }}</td>
          <td><strong>{{ n.title }}</strong><br>{{ n.content }}<br><small>{{ n.created_at }}</small></td>
          <td><strong>{{ n.status|upper }}</strong></td>
          <td class="actions no-print">
            {% if n.status != 'approved' %}
            <form method="post" action="{{ url_for('update_status', note_id=n.id, new_status='approved') }}">
              <button type="submit">Approve</button>
            </form>
            {% endif %}
            {% if n.status != 'rejected' %}
            <form method="post" action="{{ url_for('update_status', note_id=n.id, new_status='rejected') }}">
              <button type="submit" class="sec">Reject</button>
            </form>
            {% endif %}
          </td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
  </div>

  <footer>
    Zero-Trust नियम: कभी भी OTP/PIN साझा न करें। साइबर ठगी पर हेल्पलाइन <strong>1930</strong> / <strong>cybercrime.gov.in</strong>।
    यह डेटाबेस Git रिपॉज़िटरी से बाहर <code>{{ db_path }}</code> में सुरक्षित है।
  </footer>
</div>
</body>
</html>
"""


@app.route("/", methods=["GET"])
def index():
    conn = get_db()
    notes = conn.execute("SELECT * FROM knowledge_notes ORDER BY id DESC").fetchall()
    conn.close()
    ollama_ok, _ = check_ollama_status()
    return render_template_string(
        HTML_TEMPLATE,
        notes=notes,
        pillars=PILLARS,
        db_path=str(DB_PATH),
        ollama_ok=ollama_ok,
        default_model=DEFAULT_MODEL,
        question="",
        answer="",
        hits=[],
        used_ollama=False,
    )


@app.route("/ask", methods=["POST"])
def ask():
    question = request.form.get("question", "").strip()
    hits = search_local_rag(question) if question else []
    answer, used_ollama = ask_local_ollama(question, hits) if question else ("", False)
    conn = get_db()
    notes = conn.execute("SELECT * FROM knowledge_notes ORDER BY id DESC").fetchall()
    conn.close()
    ollama_ok, _ = check_ollama_status()
    return render_template_string(
        HTML_TEMPLATE,
        notes=notes,
        pillars=PILLARS,
        db_path=str(DB_PATH),
        ollama_ok=ollama_ok,
        default_model=DEFAULT_MODEL,
        question=question,
        answer=answer,
        hits=hits,
        used_ollama=used_ollama,
    )


@app.route("/add", methods=["POST"])
def add_note():
    pillar = request.form.get("pillar", PILLARS[0]).strip()
    title = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()
    if title and content:
        conn = get_db()
        with conn:
            conn.execute(
                "INSERT INTO knowledge_notes (pillar, title, content, status, created_at) VALUES (?, ?, ?, 'pending', ?)",
                (pillar, title, content, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
            )
        conn.close()
    return redirect(url_for("index"))


@app.route("/status/<int:note_id>/<new_status>", methods=["POST"])
def update_status(note_id, new_status):
    if new_status in ("approved", "rejected", "pending"):
        conn = get_db()
        with conn:
            conn.execute("UPDATE knowledge_notes SET status = ? WHERE id = ?", (new_status, note_id))
        conn.close()
    return redirect(url_for("index"))


@app.route("/health", methods=["GET"])
def health():
    ollama_ok, models = check_ollama_status()
    conn = get_db()
    integrity = conn.execute("PRAGMA integrity_check;").fetchone()[0]
    conn.close()
    return jsonify(
        {
            "status": "ok",
            "host": APP_HOST,
            "db_path": str(DB_PATH),
            "sqlite_integrity": integrity,
            "ollama_online": ollama_ok,
            "ollama_models": models,
        }
    )


if __name__ == "__main__":
    init_db()
    print(f"[BharatAI Pro] Offline DB ready at: {DB_PATH}")
    print(f"[BharatAI Pro] Open browser at: http://{APP_HOST}:{APP_PORT}")
    app.run(host=APP_HOST, port=APP_PORT, debug=False)
