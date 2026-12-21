"""Blind pairwise comparison of pipeline drafts against reference or expert answers (Section 4.4.3).

Two uses:
  python3 compare_pairs.py reference   # constructed test set: pipeline draft vs reference answer written by the reference writer
  python3 compare_pairs.py wixqa       # WixQA: pipeline draft vs expert-written answer

Each judge sees the two answers in random order and states a preference; position is recorded so position bias can be checked.
"""
import sys, json, random, pathlib
from llm import CFG, chat, parse_json, jsonl_read, jsonl_write

D = pathlib.Path(__file__).with_name("data")


class BM25:
    """Small dependency-free BM25 over chunk dicts with a 'text' field (Danish/English, lowercase word tokens)."""
    def __init__(self, chunks, k1=1.5, b=0.75):
        import math, re, collections
        self.chunks, self.k1, self.b = chunks, k1, b
        self.tok = lambda t: re.findall(r"[a-zA-ZæøåÆØÅéü0-9]+", t.lower())
        self.docs = [self.tok(c["text"]) for c in chunks]
        self.avgdl = sum(len(d) for d in self.docs) / max(1, len(self.docs))
        df = collections.Counter(w for d in self.docs for w in set(d))
        n = len(self.docs)
        self.idf = {w: math.log(1 + (n - f + 0.5) / (f + 0.5)) for w, f in df.items()}
        self.tf = [collections.Counter(d) for d in self.docs]

    def top(self, query, k):
        q = [w for w in self.tok(query) if w in self.idf]
        scores = []
        for i, d in enumerate(self.docs):
            dl = len(d); s = 0.0
            for w in q:
                f = self.tf[i].get(w, 0)
                if f:
                    s += self.idf[w] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
            scores.append((s, i))
        scores.sort(reverse=True)
        return [self.chunks[i] for s, i in scores[:k] if s > 0]

REF_SYSTEM = """You are an experienced customer-service employee of the organization described. Write the reply you would send to this email, in the language of the email, using only the knowledge base excerpt provided. Be correct, complete, friendly and concise. If the knowledge base does not contain the answer, say so and explain the next step. Return JSON {"reply": "..."}"""

PAIR_SYSTEM = """You compare two replies to the same customer inquiry. Judge which reply a competent support organization would rather send, considering correctness against the knowledge passages, completeness, tone and clarity. Ignore the formatting and validity of hyperlinks and markdown; judge the content only. Return JSON {"preferred": "1 | 2 | tie", "reason": "one sentence"}."""


def write_references(emails, kb_lookup):
    out = []
    for e in emails:
        kb = kb_lookup(e)
        user = json.dumps({"organization": CFG["customers"].get(e["customer_code"], e["customer_code"]), "email": {"subject": e["subject"], "body": e["body"]}, "knowledge_base": kb}, ensure_ascii=False)
        res = chat(CFG["models"]["reference_writer"]["id"], REF_SYSTEM, user, json_mode=True, max_tokens=1500)
        try:
            reply = parse_json(res["text"])["reply"]
        except (ValueError, KeyError):  # truncated at 1500 tokens: ask again with room for a long answer
            res = chat(CFG["models"]["reference_writer"]["id"], REF_SYSTEM, user, json_mode=True, max_tokens=4000)
            reply = parse_json(res["text"])["reply"]
        out.append({"email_id": e["email_id"], "reference": reply, "reference_model": res["model"]})
    return out


def compare(pairs, tag):
    rng = random.Random(4242)
    out = []
    for p in pairs:
        first_is_pipeline = rng.random() < 0.5
        a1, a2 = (p["draft"], p["other"]) if first_is_pipeline else (p["other"], p["draft"])
        user = json.dumps({"inquiry": p["inquiry"], "knowledge_passages": p.get("passages", []), "reply_1": a1, "reply_2": a2}, ensure_ascii=False)
        for jname in ("judge_a", "judge_b"):
            res = chat(CFG["models"][jname]["id"], PAIR_SYSTEM, user, json_mode=True)
            j = parse_json(res["text"])
            pref = j["preferred"]
            winner = "tie" if pref == "tie" else ("pipeline" if (pref == "1") == first_is_pipeline else "other")
            out.append({"id": p["id"], "set": tag, "judge": jname, "judge_model": res["model"], "pipeline_position": 1 if first_is_pipeline else 2, "winner": winner, "reason": j.get("reason")})
    jsonl_write(D / "ratings" / f"pairs_{tag}.jsonl", out)
    wins = sum(1 for o in out if o["winner"] in ("pipeline", "tie"))
    print(f"{tag}: pipeline preferred or tie in {wins}/{len(out)} judgments ({wins/len(out):.1%})")


def run_reference():
    emails = [e for e in jsonl_read(D / "testset" / "04_checked.jsonl") if e.get("status") != "needs_rewrite_or_drop"]
    drafts = {r["email_id"]: r for r in jsonl_read(D / "drafts" / "pipeline_output.jsonl") if r["config"] == "retrieval_style"}
    refp = D / "ratings" / "reference_answers.jsonl"
    if not refp.exists():
        # Knowledge base for the reference writer: the 30 chunks most relevant to the email under a local BM25
        # search over data/knowledge_base/<code>.jsonl (chunks dumped by the ConvoTech batch runner, part F of prompt 02).
        # This keeps the reference answer independent of the pipeline's embedding retrieval and costs ~8k tokens per email.
        indexes = {code: BM25(jsonl_read(D / "knowledge_base" / f"{code}.jsonl")) for code in CFG["sample"]["per_customer"] if (D / "knowledge_base" / f"{code}.jsonl").exists()}
        def kb_lookup(e):
            idx = indexes.get(e["customer_code"])
            if idx is None:
                return drafts[e["email_id"]].get("retrieved_passages", [])
            return [{"source": c.get("title") or c.get("source_id"), "text": c["text"]} for c in idx.top(e["subject"] + " " + e["body"], CFG.get("reference_kb_passages", 30))]
        jsonl_write(refp, write_references(emails, kb_lookup))
    refs = {r["email_id"]: r["reference"] for r in jsonl_read(refp)}
    pairs = [{"id": e["email_id"], "inquiry": {"subject": e["subject"], "body": e["body"]}, "draft": drafts[e["email_id"]]["draft"],
              "other": refs[e["email_id"]], "passages": drafts[e["email_id"]].get("retrieved_passages", [])} for e in emails if e["email_id"] in drafts]
    compare(pairs, "reference")


def run_wixqa():
    # data/wixqa/expertwritten.jsonl from Hugging Face (Wix/WixQA, config wixqa_expertwritten); fields question, answer, article_ids
    # data/drafts/wixqa_output.jsonl from the ConvoTech batch runner with the Wix knowledge base loaded as customer "W"
    # Batch ids are W000..W199 in the order of the expertwritten file. W has no style data (no public texts,
    # no corrected drafts), so the comparison uses the "retrieval" config, which for W is what retrieval_style would be.
    exp = {f"W{i:03d}": r for i, r in enumerate(jsonl_read(D / "wixqa" / "expertwritten.jsonl"))}
    drafts = {r["email_id"]: r for r in jsonl_read(D / "drafts" / "wixqa_output.jsonl") if r["config"] == CFG.get("wixqa_config", "retrieval")}
    # Knowledge passages for the judges: the gold articles the expert answer was written from (WixQA article_ids),
    # not the pipeline's own retrieved passages, so that neither side is judged against the other's sources.
    corpus = {a["id"]: a for a in jsonl_read(D / "wixqa" / "wix_kb_corpus.jsonl")}
    def gold(e):
        return [{"source": corpus[i]["title"], "text": corpus[i]["contents"][:CFG.get("wixqa_gold_chars", 5000)]} for i in e["article_ids"] if i in corpus]
    pairs = [{"id": k, "inquiry": {"subject": "", "body": exp[k]["question"]}, "draft": drafts[k]["draft"], "other": exp[k]["answer"],
              "passages": gold(exp[k])} for k in exp if k in drafts]
    compare(pairs, "wixqa")


if __name__ == "__main__":
    {"reference": run_reference, "wixqa": run_wixqa}[sys.argv[1]]()
