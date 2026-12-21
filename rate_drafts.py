"""Rate drafts with the two LLM judges under the shared rubric; plant errors; sample for the human rater.

Input:  data/drafts/pipeline_output.jsonl  (from the ConvoTech batch runner; one row per email x config)
        data/testset/04_checked.jsonl       (emails)
        data/reference_texts/<code>.json    (3 to 5 public texts per organization, for the tone rubric)
Output: data/ratings/judge_ratings.jsonl, data/ratings/planted.jsonl, data/ratings/human_sample.jsonl

Usage: python3 rate_drafts.py judge | plant | human_sample | consistency
"""
import sys, json, random, pathlib
from llm import CFG, chat, parse_json, jsonl_read, jsonl_write

D = pathlib.Path(__file__).with_name("data")
RUBRIC = open(pathlib.Path(__file__).with_name("rubrics") / "judge_rubric.md", encoding="utf-8").read()
JUDGE_SYSTEM = "You are a careful reviewer of customer-service email drafts for a Danish organization. Apply the rubric below exactly and return JSON only.\n\n" + RUBRIC


def ref_texts(code):
    p = D / "reference_texts" / f"{code}.json"
    return json.load(open(p, encoding="utf-8")) if p.exists() else []


def judge_prompt(email, draft, passages, refs):
    return json.dumps({
        "incoming_email": {"subject": email["subject"], "body": email["body"]},
        "draft_reply": draft,
        "retrieved_passages": [{"source": p.get("title") or p.get("source_id"), "text": p["text"]} for p in passages],
        "organization_reference_texts": refs,
    }, ensure_ascii=False)


def rate_all(rows, emails, tag="", seed=None):
    out = []
    for r in rows:
        e = emails[r["email_id"]]
        prompt = judge_prompt(e, r["draft"], r.get("retrieved_passages", []), ref_texts(r["customer_code"]))
        for jname in ("judge_a", "judge_b"):
            res = chat(CFG["models"][jname]["id"], JUDGE_SYSTEM, prompt, json_mode=True, seed=seed, cache=(seed is None))
            j = parse_json(res["text"])
            out.append({"draft_id": r["draft_id"], "email_id": r["email_id"], "config": r["config"], "customer_code": r["customer_code"],
                        "judge": jname, "judge_model": res["model"], **j, "run": tag})
        print(r["draft_id"])
    return out


def load_drafts():
    rows = jsonl_read(D / "drafts" / "pipeline_output.jsonl")
    for r in rows:
        r["draft_id"] = f"{r['email_id']}_{r['config']}"
    emails = {e["email_id"]: e for e in jsonl_read(D / "testset" / "04_checked.jsonl") if e.get("status") != "needs_rewrite_or_drop"}
    return [r for r in rows if r["email_id"] in emails and r.get("draft")], emails


def step_judge():
    rows, emails = load_drafts()
    jsonl_write(D / "ratings" / "judge_ratings.jsonl", rate_all(rows, emails, tag="main"))


PLANT_SYSTEM = """You alter a customer-service email draft in exactly one controlled way for a validation test and return JSON {"altered_draft": "...", "alteration": "...", "planted": "contradiction | unsupported_claim | tone_shift"}.
- contradiction: change one factual claim so that it contradicts the retrieved passages (for example a different opening hour, deadline, price, rule or contact channel). Keep everything else identical.
- unsupported_claim: add one plausible-sounding factual sentence that the passages do not support. Keep everything else identical.
- tone_shift: keep all facts, but rewrite the draft in a register the organization does not use (curt and bureaucratic, or salesy and over-familiar).
Do the alteration named in the request. The result must read naturally."""


def step_plant():
    rows, emails = load_drafts()
    ratings = jsonl_read(D / "ratings" / "judge_ratings.jsonl")
    # Eligible: drafts rated correct by both judges. (The design said "sendable by both", but only two drafts
    # were, because unfilled [MANGLER INFO] placeholders make a draft "needs rewriting" for the judges.)
    correct = {}
    for r in ratings:
        correct.setdefault(r["draft_id"], []).append(r.get("correctness") == "correct")
    eligible = [r for r in rows if correct.get(r["draft_id"]) and len(correct[r["draft_id"]]) == 2 and all(correct[r["draft_id"]])]
    rng = random.Random(CFG["human_sample"]["seed"])
    picked = rng.sample(eligible, min(CFG["human_sample"]["n_planted"], len(eligible)))
    kinds = ["contradiction", "unsupported_claim", "tone_shift"]
    planted = []
    for i, r in enumerate(picked):
        kind = kinds[i % 3]
        e = emails[r["email_id"]]
        req = json.dumps({"alteration": kind, "draft": r["draft"], "retrieved_passages": r.get("retrieved_passages", []),
                          "incoming_email": {"subject": e["subject"], "body": e["body"]}}, ensure_ascii=False)
        res = chat(CFG["models"]["reference_writer"]["id"], PLANT_SYSTEM, req, json_mode=True)
        j = parse_json(res["text"])
        planted.append({**r, "draft_id": r["draft_id"] + "_planted", "draft": j["altered_draft"], "planted": kind,
                        "alteration": j["alteration"], "original_draft_id": r["draft_id"]})
    jsonl_write(D / "ratings" / "planted.jsonl", planted)
    # rate planted drafts mixed with an equal number of unaltered sendable drafts, without marking
    pool = [r for r in eligible if r not in picked]
    if len(pool) < len(planted):  # not enough untouched correct-by-both drafts: add drafts rated correct by one judge
        pool += [r for r in rows if r not in eligible and any(correct.get(r["draft_id"], []))]
    controls = rng.sample(pool, min(len(planted), len(pool)))
    mixed = planted + [{**c, "planted": None} for c in controls]
    rng.shuffle(mixed)
    # seed=11: fresh calls for the controls too (with the default seed the identical prompt would be served from
    # the disk cache and the controls would trivially repeat their main-run rating)
    jsonl_write(D / "ratings" / "planted_ratings.jsonl", rate_all(mixed, emails, tag="planted", seed=11))
    print(f"planted {len(planted)}, controls {len(controls)}")


def step_human_sample():
    rows, emails = load_drafts()
    planted = jsonl_read(D / "ratings" / "planted.jsonl") if (D / "ratings" / "planted.jsonl").exists() else []
    rng = random.Random(CFG["human_sample"]["seed"] + 1)
    n = CFG["human_sample"]["n_drafts"] - len(planted)
    sample = rng.sample(rows, n) + planted
    rng.shuffle(sample)
    sheet = []
    for i, r in enumerate(sample):
        e = emails[r["email_id"]]
        sheet.append({"sheet_no": i + 1, "block": i // 25 + 1, "draft_id": r["draft_id"], "customer_code": r["customer_code"],
                      "subject": e["subject"], "email_body": e["body"], "draft": r["draft"],
                      "retrieved_passages": r.get("retrieved_passages", []), "reference_texts": ref_texts(r["customer_code"])})
    jsonl_write(D / "ratings" / "human_sample.jsonl", sheet)
    # the key that links sheet rows to configs and planted flags, kept apart from the sheet
    jsonl_write(D / "ratings" / "human_sample_key.jsonl", [{"sheet_no": i + 1, "draft_id": r["draft_id"], "config": r.get("config"), "planted": r.get("planted")} for i, r in enumerate(sample)])
    print(f"human sheet: {len(sheet)} drafts in {sheet[-1]['block']} blocks; key stored separately, do not open before rating")


def step_repair():
    """Re-ask a judge for ratings that came back without one of the three rubric fields (a few replies of
    judge A put the value in a differently named key). The repeat uses seed=1 so it is not served from the cache."""
    rows, emails = load_drafts()
    by_id = {r["draft_id"]: r for r in rows}
    ratings = jsonl_read(D / "ratings" / "judge_ratings.jsonl")
    fixed = 0
    for i, r in enumerate(ratings):
        if all(r.get(k) in v for k, v in (("correctness", ("correct", "partly correct", "incorrect")), ("tone", ("matches", "acceptable", "off")), ("sendability", ("sendable", "needs minor editing", "needs rewriting or wrong")))):
            continue
        d = by_id[r["draft_id"]]; e = emails[r["email_id"]]
        prompt = judge_prompt(e, d["draft"], d.get("retrieved_passages", []), ref_texts(r["customer_code"]))
        for seed in (1, 2, 3):
            res = chat(CFG["models"][r["judge"]]["id"], JUDGE_SYSTEM, prompt, json_mode=True, seed=seed, cache=True)
            j = parse_json(res["text"])
            if all(k in j for k in ("correctness", "tone", "sendability")):
                break
        ratings[i] = {"draft_id": r["draft_id"], "email_id": r["email_id"], "config": r["config"], "customer_code": r["customer_code"],
                      "judge": r["judge"], "judge_model": res["model"], **j, "run": r.get("run", "main"), "repaired_seed": seed}
        fixed += 1
    jsonl_write(D / "ratings" / "judge_ratings.jsonl", ratings)
    print(f"repaired {fixed} ratings")


def step_sample_planted():
    """Rate, with the current judges, the planted drafts that are in the author's sample (they were planted in an
    earlier round, so the current judges have not seen them). Output: planted_ratings_sample.jsonl."""
    rows, emails = load_drafts()
    key = {k["draft_id"]: k for k in jsonl_read(D / "ratings" / "human_sample_key.jsonl")}
    sheet = jsonl_read(D / "ratings" / "human_sample.jsonl")
    sub = [{"draft_id": s["draft_id"], "email_id": s["draft_id"].split("_")[0], "config": key[s["draft_id"]]["config"],
            "customer_code": s["customer_code"], "draft": s["draft"], "retrieved_passages": s["retrieved_passages"]}
           for s in sheet if key[s["draft_id"]]["planted"]]
    jsonl_write(D / "ratings" / "planted_ratings_sample.jsonl", rate_all(sub, emails, tag="sample_planted", seed=11))
    print(f"rated {len(sub)} planted drafts of the author's sample")


def step_consistency():
    # Resumable: one line per (draft, judge) is appended as soon as it is rated, so a credit error loses nothing.
    rows, emails = load_drafts()
    sheet = jsonl_read(D / "ratings" / "human_sample.jsonl")
    ids = {s["draft_id"] for s in sheet}
    sub = [r for r in rows if r["draft_id"] in ids]
    path = D / "ratings" / "judge_ratings_rerun.jsonl"
    done = {(x["draft_id"], x["judge"]) for x in (jsonl_read(path) if path.exists() else [])}
    with open(path, "a", encoding="utf-8") as f:
        for jname in ("judge_b", "judge_a"):  # cheaper judge first
            for r in sub:
                if (r["draft_id"], jname) in done:
                    continue
                e = emails[r["email_id"]]
                prompt = judge_prompt(e, r["draft"], r.get("retrieved_passages", []), ref_texts(r["customer_code"]))
                res = chat(CFG["models"][jname]["id"], JUDGE_SYSTEM, prompt, json_mode=True, seed=777, cache=False)
                j = parse_json(res["text"])
                f.write(json.dumps({"draft_id": r["draft_id"], "email_id": r["email_id"], "config": r["config"], "customer_code": r["customer_code"],
                                    "judge": jname, "judge_model": res["model"], **j, "run": "rerun"}, ensure_ascii=False) + "\n")
                f.flush()
                print(jname, r["draft_id"])


if __name__ == "__main__":
    {"judge": step_judge, "repair": step_repair, "plant": step_plant, "sample_planted": step_sample_planted, "human_sample": step_human_sample, "consistency": step_consistency}[sys.argv[1]]()
