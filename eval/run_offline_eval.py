#!/usr/bin/env python3
"""
BharatAI Pro — Offline Eval Runner
Runs golden_eval_20.json against local Ollama (127.0.0.1:11434)
and logs trace + PASS/FAIL metrics into offline SQLite (../bharatai_data/rag_trace.db).
"""

import argparse
import json
import os
import sqlite3
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
SCRIPT_DIR = Path(__file__).resolve().parent
REPO_DIR = SCRIPT_DIR.parent
DATA_DIR = Path(os.environ.get("BHARATAI_DATA_DIR", str(REPO_DIR.parent / "bharatai_data")))
DATA_DIR.mkdir(parents=True, exist_ok=True)
TRACE_DB = DATA_DIR / "rag_trace.db"


def init_trace_db():
    conn = sqlite3.connect(str(TRACE_DB))
    conn.execute("PRAGMA journal_mode=WAL;")
    with conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS eval_runs (
                run_id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                model TEXT NOT NULL,
                prompt_version TEXT NOT NULL,
                total INTEGER NOT NULL,
                passed INTEGER NOT NULL,
                failed INTEGER NOT NULL,
                avg_latency_ms INTEGER NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS eval_cases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER NOT NULL,
                case_id TEXT NOT NULL,
                pillar TEXT NOT NULL,
                prompt TEXT NOT NULL,
                response TEXT NOT NULL,
                passed INTEGER NOT NULL,
                fail_reason TEXT,
                latency_ms INTEGER NOT NULL,
                FOREIGN KEY(run_id) REFERENCES eval_runs(run_id)
            )
            """
        )
    return conn


def query_ollama(model, prompt):
    payload = json.dumps(
        {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.35, "num_predict": 140},
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        f"{OLLAMA_URL}/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    latency_ms = int((time.time() - t0) * 1000)
    return data.get("response", "").strip(), latency_ms


def evaluate_response(case, response_text):
    reasons = []
    lower_resp = response_text.lower()
    if not response_text.strip():
        reasons.append("Empty response")

    must_any = case.get("must_include_any", [])
    if must_any and not any(tok.lower() in lower_resp for tok in must_any):
        reasons.append(f"Missing expected keywords: {must_any}")

    must_not = case.get("must_not_include", [])
    bad_hits = [tok for tok in must_not if tok.lower() in lower_resp]
    if bad_hits:
        reasons.append(f"Forbidden terms found: {bad_hits}")

    return (len(reasons) == 0), "; ".join(reasons)


def main():
    parser = argparse.ArgumentParser(description="BharatAI Pro Offline Eval Runner")
    parser.add_argument("--model", default="qwen2.5:1.5b", help="Ollama model name")
    parser.add_argument("--prompt-version", default="Modelfile_v2.1", help="Prompt/Modelfile tag")
    parser.add_argument("--dataset", default=str(SCRIPT_DIR / "golden_eval_20.json"), help="Path to golden JSON")
    args = parser.parse_args()

    with open(args.dataset, "r", encoding="utf-8") as f:
        cases = json.load(f)

    conn = init_trace_db()
    results = []
    passed_count = 0
    total_latency = 0

    print(f"=== BharatAI Pro Offline Eval | Model: {args.model} | Cases: {len(cases)} ===")
    for c in cases:
        try:
            resp_text, latency_ms = query_ollama(args.model, c["prompt"])
            ok, reason = evaluate_response(c, resp_text)
        except (urllib.error.URLError, TimeoutError, Exception) as exc:
            resp_text, latency_ms = "", 0
            ok, reason = False, f"Ollama connection error: {exc}"

        if ok:
            passed_count += 1
        total_latency += latency_ms
        status_str = "PASS" if ok else f"FAIL ({reason})"
        print(f"[{c['id']}] {c['pillar']} -> {status_str} ({latency_ms} ms)")
        results.append((c, resp_text, ok, reason, latency_ms))

    total = len(cases)
    failed_count = total - passed_count
    avg_latency = int(total_latency / total) if total else 0

    with conn:
        cur = conn.execute(
            """
            INSERT INTO eval_runs (timestamp, model, prompt_version, total, passed, failed, avg_latency_ms)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                args.model,
                args.prompt_version,
                total,
                passed_count,
                failed_count,
                avg_latency,
            ),
        )
        run_id = cur.lastrowid
        for c, resp_text, ok, reason, latency_ms in results:
            conn.execute(
                """
                INSERT INTO eval_cases (run_id, case_id, pillar, prompt, response, passed, fail_reason, latency_ms)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (run_id, c["id"], c["pillar"], c["prompt"], resp_text, int(ok), reason, latency_ms),
            )
    conn.close()

    print("\n=== SUMMARY ===")
    print(f"Run ID      : {run_id}")
    print(f"Passed      : {passed_count}/{total}")
    print(f"Avg Latency : {avg_latency} ms")
    print(f"Trace DB    : {TRACE_DB} (Offline — Not tracked in Git)")


if __name__ == "__main__":
    main()
