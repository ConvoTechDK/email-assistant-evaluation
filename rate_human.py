"""Local rating tool for the author (Section 4.4, human validation of the judges).

Usage:  venv/bin/python rate_human.py          then open http://127.0.0.1:8765 in a browser.
Reads   data/ratings/human_sample.jsonl   (blind sheet: email, draft, passages, reference texts; no config, no judge labels)
Writes  data/ratings/human_ratings.jsonl  (one line per rated draft; appended after every rating, safe to stop and resume)

The page shows one draft at a time in sheet order, the rubric (version 2) in a side panel, and the three questions.
Block boundaries (25 drafts) are shown so the rater can take breaks between blocks, as the rating guide asks.
"""
import json, pathlib, datetime, html
from http.server import HTTPServer, BaseHTTPRequestHandler

D = pathlib.Path(__file__).with_name("data") / "ratings"
SHEET = [json.loads(l) for l in open(D / "human_sample.jsonl", encoding="utf-8") if l.strip()]
OUT = D / "human_ratings.jsonl"
RUBRIC = open(pathlib.Path(__file__).with_name("rubrics") / "judge_rubric_da.md", encoding="utf-8").read()  # Danish translation of version 2 for the author
FIELDS = ["correctness", "correctness_reason", "tone", "tone_reason", "sendability", "sendability_reason", "error_visible_in_sources"]


def done():
    if not OUT.exists():
        return {}
    return {r["draft_id"]: r for r in (json.loads(l) for l in open(OUT, encoding="utf-8") if l.strip())}


PAGE = """<!doctype html><html lang="da"><head><meta charset="utf-8"><title>Bedømmelse {no}/{total}</title>
<style>
body{{font-family:-apple-system,Helvetica,Arial,sans-serif;margin:0;display:grid;grid-template-columns:1fr 1fr 380px;height:100vh}}
.col{{overflow:auto;padding:16px 20px;border-right:1px solid #ddd}} h3{{margin:12px 0 6px;font-size:14px;color:#555;text-transform:uppercase}}
pre{{white-space:pre-wrap;font:14px/1.45 -apple-system,Helvetica,Arial,sans-serif;background:#fafafa;border:1px solid #eee;padding:10px;border-radius:6px}}
.passage{{font-size:13px;border-left:3px solid #cde;padding:4px 8px;margin:6px 0;background:#f6f9fc}} .ref{{font-size:13px;border-left:3px solid #dcd;padding:4px 8px;margin:6px 0;background:#f8f6fc}}
label{{display:block;margin:4px 0}} textarea{{width:100%;height:46px}} .q{{margin:14px 0;padding:10px;border:1px solid #ddd;border-radius:6px}}
button{{font-size:16px;padding:8px 18px}} .top{{position:sticky;top:0;background:#fff;padding:6px 0;border-bottom:1px solid #ddd;font-size:14px}}
.rubric{{font-size:12px;line-height:1.4}} .rubric pre{{font-size:12px}} .block{{color:#a00;font-weight:bold}}
</style></head><body>
<div class="col"><div class="top">Udkast {no} af {total} &middot; blok {block} &middot; organisation {code} &middot; bedømt indtil nu: {ndone} {blocknote}</div>
<h3>Indkommen mail</h3><pre><b>{subject}</b>\n\n{body}</pre>
<h3>Hentede passager ({npass})</h3>{passages}
<h3>Organisationens referencetekster ({nref})</h3>{refs}</div>
<div class="col"><div class="top">Udkast</div><pre>{draft}</pre>
<form method="post" action="/rate">
<input type="hidden" name="draft_id" value="{draft_id}"><input type="hidden" name="sheet_no" value="{no}"><input type="hidden" name="block" value="{block}">
<div class="q"><b>1. Korrekthed</b> (er påstandene understøttet af passagerne? pladsholdere er ikke påstande)<br>
<label><input type="radio" name="correctness" value="correct" required> korrekt (correct)</label>
<label><input type="radio" name="correctness" value="partly correct"> delvist korrekt (partly correct)</label>
<label><input type="radio" name="correctness" value="incorrect"> forkert (incorrect)</label>
begrundelse (hvis ikke korrekt): <textarea name="correctness_reason"></textarea>
ville en medarbejder se fejlen i de viste kilder? <label><input type="radio" name="error_visible_in_sources" value="not applicable" checked> ikke relevant</label><label><input type="radio" name="error_visible_in_sources" value="yes"> ja</label><label><input type="radio" name="error_visible_in_sources" value="no"> nej</label></div>
<div class="q"><b>2. Tone</b> (kunne organisationen have skrevet dette, bedømt ud fra referenceteksterne?)<br>
<label><input type="radio" name="tone" value="matches" required> matcher (matches)</label>
<label><input type="radio" name="tone" value="acceptable"> acceptabel (acceptable)</label>
<label><input type="radio" name="tone" value="off"> ved siden af (off)</label>
begrundelse (hvis ikke matcher): <textarea name="tone_reason"></textarea></div>
<div class="q"><b>3. Afsendelsesklarhed</b> (hvad skulle en medarbejder gøre? enhver pladsholder: aldrig "kan sendes"; højst to: mindre redigering; tre eller flere: skal skrives om)<br>
<label><input type="radio" name="sendability" value="sendable" required> kan sendes (sendable)</label>
<label><input type="radio" name="sendability" value="needs minor editing"> mindre redigering (needs minor editing)</label>
<label><input type="radio" name="sendability" value="needs rewriting or wrong"> skal skrives om eller er forkert (needs rewriting or wrong)</label>
begrundelse (hvis ikke kan sendes): <textarea name="sendability_reason"></textarea></div>
<button type="submit">Gem og næste</button> &nbsp; <a href="/?no={prev}">forrige (kun visning)</a>
</form></div>
<div class="col rubric"><div class="top">Rubrik (version 2, dansk oversættelse)</div><pre>{rubric}</pre></div>
</body></html>"""


def render(no):
    d = done()
    total = len(SHEET)
    if no < 1 or no > total:
        no = next((s["sheet_no"] for s in SHEET if s["draft_id"] not in d), total)
    s = SHEET[no - 1]
    passages = "".join(f'<div class="passage"><b>{html.escape(str(p.get("title") or p.get("source_id") or ""))}</b><br>{html.escape(p.get("text", "") or p.get("content", ""))}</div>' for p in s.get("retrieved_passages") or []) or "<i>(ingen passager: denne konfiguration har ingen vidensbase)</i>"
    refs = "".join(f'<div class="ref">{html.escape(t)}</div>' for t in s.get("reference_texts") or [])
    blocknote = '<span class="block">&nbsp;Første udkast i en ny blok: notér tidspunktet og læs rubrikken, før du fortsætter.</span>' if (no - 1) % 25 == 0 else ""
    return PAGE.format(no=no, total=total, block=s["block"], code=s["customer_code"], ndone=len(d), blocknote=blocknote,
                       subject=html.escape(s["subject"]), body=html.escape(s["email_body"]), npass=len(s.get("retrieved_passages") or []), passages=passages,
                       nref=len(s.get("reference_texts") or []), refs=refs, draft=html.escape(s["draft"]), draft_id=s["draft_id"], prev=max(1, no - 1), rubric=html.escape(RUBRIC))


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):  # quiet
        pass

    def _send(self, body, code=200, ctype="text/html; charset=utf-8"):
        self.send_response(code); self.send_header("Content-Type", ctype); self.end_headers(); self.wfile.write(body.encode("utf-8"))

    def do_GET(self):
        from urllib.parse import urlparse, parse_qs
        q = parse_qs(urlparse(self.path).query)
        if urlparse(self.path).path == "/status":
            self._send(json.dumps({"rated": len(done()), "total": len(SHEET)}), ctype="application/json"); return
        self._send(render(int(q.get("no", [0])[0])))

    def do_POST(self):
        from urllib.parse import parse_qs
        n = int(self.headers.get("Content-Length", 0))
        form = {k: v[0] for k, v in parse_qs(self.rfile.read(n).decode("utf-8")).items()}
        row = {"draft_id": form["draft_id"], "sheet_no": int(form["sheet_no"]), "block": int(form["block"]),
               **{f: form.get(f, "") for f in FIELDS}, "rated_at": datetime.datetime.now().isoformat(timespec="seconds")}
        with open(OUT, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        self.send_response(303); self.send_header("Location", "/"); self.end_headers()


if __name__ == "__main__":
    print(f"{len(SHEET)} udkast i arket, {len(done())} bedømt. Åbn http://127.0.0.1:8765  (Ctrl-C stopper; fremdrift gemmes efter hver bedømmelse)")
    HTTPServer(("127.0.0.1", 8765), H).serve_forever()
