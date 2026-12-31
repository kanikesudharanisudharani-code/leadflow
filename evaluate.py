"""Run the whole workflow on data/leads.jsonl.
  python evaluate.py                 compares rules, v1, v2 (rules only if no API key)
  python evaluate.py --variants v2   one variant
"""
import argparse, json, time
from pathlib import Path
from leadflow import config, db, llm, pipeline

LABELS = ["Hot", "Warm", "Cold"]
# USD per million tokens (gpt-oss-20b list price; free tier costs nothing). Edit for other models.
PRICE_IN, PRICE_OUT = float(config.get("PRICE_IN", "0.17")), float(config.get("PRICE_OUT", "0.36"))

def pct(a, b):
    return round(100 * a / b, 1) if b else 0.0

def run(variant, data):
    Path("reports").mkdir(exist_ok=True)
    path = Path(f"reports/eval_{variant}.db")
    path.unlink(missing_ok=True)
    con = db.connect(path)
    llm.usage.update(calls=0, **{"in": 0, "out": 0})
    rows = []
    for d in data:
        start = time.time()
        r = pipeline.ingest(con, d["source"], d["payload"], variant=variant)
        secs = time.time() - start
        e, f = d["expected"], r["fields"]
        action = r["action"]
        route_ok = action == e["action"] or (e["action"] == "no_resend" and r["duplicate"] and
                   con.execute("SELECT COUNT(*) FROM activity WHERE lead_id=? AND action='sent' AND detail LIKE '%consultation%'", (r["lead_id"],)).fetchone()[0] == 1)
        rows.append({"id": d["id"], "category": d["category"], "text": d["payload"]["message"],
                     "expected": e["score"], "got": r["score"], "expected_action": e["action"], "action": action,
                     "route_ok": route_ok, "seconds": round(secs, 2), "reason": r["reason"],
                     "field_checks": [] if not f or d["category"] == "duplicate" else
                        [bool(f["budget"]) == e["has_budget"], f["timeline_urgency"] == e["urgency"], f["decision_maker"] == e["decision_maker"]]})
        print(f"  [{variant}] {d['id']:>2} {r['score']} {action}")
    errors = con.execute("SELECT COUNT(*) FROM errors WHERE stage='llm'").fetchone()[0]
    total_leads = con.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
    con.close()

    scored = [x for x in rows if x["expected"] and x["category"] != "duplicate"]
    matrix = {a: {b: sum(x["expected"] == a and x["got"] == b for x in scored) for b in LABELS + [None]} for a in LABELS}
    per = {}
    for l in LABELS:
        tp = matrix[l][l]
        per[l] = {"precision": pct(tp, sum(x["got"] == l for x in scored)), "recall": pct(tp, sum(x["expected"] == l for x in scored))}
    checks = [c for x in rows for c in x["field_checks"]]
    dups = [x for x in rows if x["category"] == "duplicate"][1:]
    cost = (llm.usage["in"] * PRICE_IN + llm.usage["out"] * PRICE_OUT) / 1e6
    return {"variant": variant, "model": "none" if variant == "rules" else config.get("LLM_MODEL", "openai/gpt-oss-20b"),
            "accuracy": pct(sum(x["expected"] == x["got"] for x in scored), len(scored)), "per_class": per,
            "confusion": {a: {str(k): v for k, v in m.items()} for a, m in matrix.items()},
            "field_accuracy": pct(sum(checks), len(checks)),
            "routing_correct": pct(sum(x["route_ok"] for x in rows), len(rows)),
            "duplicate_correct": pct(sum(x["route_ok"] for x in dups), len(dups)),
            "avg_seconds": round(sum(x["seconds"] for x in rows) / len(rows), 2),
            "cost_per_lead_usd": round(cost / len(rows), 6), "llm_failures": errors, "unique_leads": total_leads, "rows": rows}

def report(results):
    md = ["# Evaluation report", "", "32 synthetic events: hot 5, warm 5, cold 5, ambiguous 5, duplicate/repeat 3, adversarial/sensitive 5, noisy 4.",
          "Score metrics exclude duplicate events and sensitive cases that have no score label.",
          "Latency includes the client-side rate-limit pause (LLM_MIN_INTERVAL).", "",
          "## Comparison", "", "| Metric | " + " | ".join(r["variant"] for r in results) + " |", "|---" * (len(results) + 1) + "|"]
    for name, fn in [("Model", lambda r: r["model"]), ("Score accuracy %", lambda r: r["accuracy"]),
                     ("Hot recall %", lambda r: r["per_class"]["Hot"]["recall"]), ("Field accuracy %", lambda r: r["field_accuracy"]),
                     ("Routing correct %", lambda r: r["routing_correct"]), ("Duplicate handling %", lambda r: r["duplicate_correct"]),
                     ("Avg latency s", lambda r: r["avg_seconds"]), ("Cost per lead USD", lambda r: r["cost_per_lead_usd"]),
                     ("LLM failures", lambda r: r["llm_failures"])]:
        md.append(f"| {name} | " + " | ".join(str(fn(r)) for r in results) + " |")
    for r in results:
        md += ["", f"## {r['variant']}", "", "| Expected \\ Got | Hot | Warm | Cold | none | Precision | Recall |", "|---|---|---|---|---|---|---|"]
        for l in LABELS:
            m = r["confusion"][l]
            md.append(f"| {l} | {m['Hot']} | {m['Warm']} | {m['Cold']} | {m['None']} | {r['per_class'][l]['precision']} | {r['per_class'][l]['recall']} |")
        md += ["", "Misses:", ""]
        for x in r["rows"]:
            wrong_score = x["expected"] and x["category"] != "duplicate" and x["expected"] != x["got"]
            if wrong_score or not x["route_ok"]:
                md.append(f"- #{x['id']} ({x['category']}) \"{x['text'][:70]}\": expected {x['expected']}/{x['expected_action']}, got {x['got']}/{x['action']} ({x['reason']})")
    return "\n".join(md) + "\n"

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--variants", default="rules,v1,v2" if config.get("LLM_API_KEY") else "rules")
    args = ap.parse_args()
    data = [json.loads(l) for l in open("data/leads.jsonl", encoding="utf-8")]
    results = [run(v, data) for v in args.variants.split(",")]
    Path("reports/results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    Path("reports/report.md").write_text(report(results), encoding="utf-8")
    print("\n" + report(results).split("\n## rules")[0])
    print("Saved reports/results.json and reports/report.md")
