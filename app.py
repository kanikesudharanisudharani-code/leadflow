"""Webhook server + dashboard.  python app.py  ->  http://localhost:8000"""
import html, json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from leadflow import config, db, pipeline

def dashboard(con):
    e = lambda v: html.escape(str(v if v is not None else "-"))
    rows = "".join(f"<tr><td>{r['id']}</td><td>{e(r['name'])}</td><td>{e(r['source'])}</td><td class='{e(r['score'])}'>{e(r['score'])}</td>"
                   f"<td>{e(r['confidence'])}</td><td>{e(r['status'])}</td><td>{e(r['owner'])}</td><td>{e(r['reason'])}</td></tr>"
                   for r in con.execute("SELECT * FROM leads ORDER BY id DESC"))
    log = "".join(f"<li>lead {a['lead_id']} | {e(a['action'])} | {e(a['detail'])}</li>"
                  for a in con.execute("SELECT * FROM activity ORDER BY id DESC LIMIT 25"))
    errs = con.execute("SELECT COUNT(*) FROM errors WHERE resolved=0").fetchone()[0]
    return f"""<!doctype html><meta charset=utf-8><meta http-equiv=refresh content=5><title>LeadFlow</title>
<style>body{{font-family:sans-serif;background:#1d1030;color:#f6eefc;padding:24px}}h1,h2{{color:#f2c14e}}
table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #6b3fa0;padding:6px;text-align:left}}th{{background:#6b3fa0}}
.Hot{{color:#ff6fb5;font-weight:bold}}.Warm{{color:#f2c14e}}.Cold{{color:#b9a7d6}}</style>
<h1>LeadFlow</h1><p>Open errors: {errs}</p><table><tr><th>ID<th>Name<th>Source<th>Score<th>Conf<th>Status<th>Owner<th>Reason</tr>{rows}</table>
<h2>Recent activity</h2><ul>{log}</ul>"""

class Handler(BaseHTTPRequestHandler):
    def reply(self, code, body, ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode())

    def do_GET(self):
        con = db.connect()
        self.reply(200, dashboard(con), "text/html")
        con.close()

    def do_POST(self):
        secret = config.get("WEBHOOK_SECRET")
        if secret and self.headers.get("X-Webhook-Secret") != secret:
            return self.reply(401, '{"error":"bad secret"}')
        source = self.path.rstrip("/").split("/")[-1]
        con = db.connect()
        try:
            size = int(self.headers.get("Content-Length", 0))
            if size > 20000:
                return self.reply(413, '{"error":"too large"}')
            payload = json.loads(self.rfile.read(size))
            self.reply(200, json.dumps(pipeline.ingest(con, source, payload)))
        except (ValueError, AttributeError) as e:
            self.reply(400, json.dumps({"error": str(e)}))
        except Exception as e:
            with con:
                db.error(con, None, "webhook", e)
            self.reply(500, '{"error":"queued for review"}')
        finally:
            con.close()

if __name__ == "__main__":
    if not config.get("LLM_API_KEY"):
        print("WARNING: no LLM_API_KEY in .env, every lead will go to human review")
    print("LeadFlow on http://localhost:8000")
    ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
