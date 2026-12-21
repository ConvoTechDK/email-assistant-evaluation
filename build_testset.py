"""Build the constructed test set from pseudonymized chatbot questions.

Steps (Section 4.3.1 of the report):
  0. code the free-text topic labels into coarse categories (judge B)     -> data/testset/00_topic_categories.json
  1. stratified sample of questions per customer and topic      -> data/testset/01_sample.jsonl
  2. (pseudonymization happened inside production before export; this script re-checks with regexes)
  3. assign sentiment / urgency / complexity in a balanced design and rewrite into emails
  4. intended lane by rule                                        -> data/testset/03_emails.jsonl
  5. property check by judge B (different family than rewriter and triage)  -> data/testset/04_checked.jsonl
  6. author reads the final set (manual)

Input: data/raw/<code>.jsonl exported by the ConvoTech script (fields: customer_code, conversation_id,
timestamp, topic_label, question_text, ...).

Usage: python3 build_testset.py topics | sample | rewrite | check | all
"""
import sys, json, random, re, itertools, collections, pathlib
from llm import CFG, chat, parse_json, jsonl_read, jsonl_write

D = pathlib.Path(__file__).with_name("data")
RAW, TS = D / "raw", D / "testset"
TS.mkdir(exist_ok=True, parents=True)

PII = [re.compile(p, re.I) for p in [r"[\w.+-]+@[\w-]+\.[\w.]+", r"(\+45\s?)?(\d{2}\s?){4}", r"\b\d{6}-?\d{4}\b", r"\b\d{5,}\b"]]

# Coarse topic categories (from step 0) that the rule treats as answerable factual intents; set per customer after reviewing 00_topic_categories.json.
FACTUAL_TOPICS = {  # coarse categories from 00_topic_categories.json (judge B, 14 Dec 2026) whose questions are typically answerable from the knowledge base
    "A": {"Boligsøgning", "Venteliste og medlemskab", "Fællesfaciliteter", "Kontakt og information", "Husleje og betaling",
          "Husorden og husdyr", "Opsigelse og fraflytning"},
    "B": {"Boligsøgning", "Udlejning", "Studieboliger", "Medlemskab", "Kontakt og information", "Fællesfaciliteter",
          "Husleje og betaling", "Opsigelse og fraflytning", "Møder og forening"},
    "C": {"Kloakservice", "Kontakt og åbningstider", "Priser og tilbud", "Tømning og tanke", "Rengøring og spuling",
          "Miljø og sikkerhed", "Strømpeforing og renovering"},
}


TOPIC_SYSTEM = """You receive the most frequent free-text topic labels (Danish) that a chatbot assigned to visitors' questions on the website of the organization described, with their frequencies. Define at most 12 coarse categories that a customer-service department would use to sort incoming mail, plus the category "Andet" (other). Return JSON {"categories": [{"name": "...", "description": "..."}]}. Keep category names short, in Danish. Do not list the labels."""

ASSIGN_SYSTEM = """You receive a fixed list of coarse categories (name and description) and a batch of free-text topic labels (Danish) from a chatbot on the website of the organization described. Assign every label to exactly one category by name; use "Andet" when none fits. Return JSON {"assignments": {"<label>": "<category name>", ...}} with every input label as a key, spelled exactly as given."""


def chat_json(model, system, user, max_tokens):
    """chat + parse_json with up to three fresh attempts (different seeds) on malformed JSON."""
    last = None
    for attempt in range(3):
        res = chat(model, system, user, json_mode=True, max_tokens=max_tokens, seed=None if attempt == 0 else attempt)
        try:
            return parse_json(res["text"]), res
        except (ValueError, json.JSONDecodeError) as e:
            last = e
    raise last


def step_topics():
    """Code the dispersed free-text topic labels into coarse categories per customer.

    Two passes with judge B: (1) define the categories from the most frequent labels, (2) assign
    every label to a category in batches, so no reply has to list hundreds of labels at once."""
    out = {}
    model = CFG["models"]["judge_b"]["id"]
    for code in CFG["sample"]["per_customer"]:
        rows = jsonl_read(RAW / f"{code}.jsonl")
        freq = collections.Counter((r.get("topic_category") or r.get("topic_label") or "other") for r in rows)
        org = CFG["customers"][code]
        user = json.dumps({"organization_type": org, "labels": [{"label": k, "n": v} for k, v in freq.most_common(150)]}, ensure_ascii=False)
        parsed, res = chat_json(model, TOPIC_SYSTEM, user, 2000)
        cats = parsed["categories"]
        names = [c["name"] for c in cats]
        if not any(n.lower().startswith("andet") for n in names):
            cats.append({"name": "Andet", "description": "Alt andet"}); names.append("Andet")
        label2cat, unmapped = {}, 0
        labels = [k for k, _ in freq.most_common()]
        for i in range(0, len(labels), 120):
            batch = labels[i:i + 120]
            user = json.dumps({"organization_type": org, "categories": cats, "labels": batch}, ensure_ascii=False)
            parsed2, _ = chat_json(model, ASSIGN_SYSTEM, user, 6000)
            assigned = parsed2.get("assignments", {})
            for l in batch:
                c = assigned.get(l)
                if c not in names:
                    c = next((n for n in names if n.lower() == str(c).lower()), None)
                if c is None:
                    unmapped += 1; c = "Andet"
                label2cat[l] = c
        dist = collections.Counter()
        for l, n in freq.items():
            dist[label2cat[l]] += n
        out[code] = {"categories": cats, "label_to_category": label2cat, "unmapped_labels": unmapped,
                     "category_counts": dict(dist.most_common()), "coder_model": res["model"]}
        print(code, len(freq), "labels ->", len(cats), "categories;", unmapped, "unmapped set to Andet")
        for name, n in dist.most_common():
            print(f"   {n:5d}  {name}")
    json.dump(out, open(TS / "00_topic_categories.json", "w"), ensure_ascii=False, indent=1)


def coarse_topic(code, r, mapping):
    return mapping[code]["label_to_category"].get(r.get("topic_category") or r.get("topic_label") or "other", "Andet")


def step_sample():
    mapping = json.load(open(TS / "00_topic_categories.json"))
    rng = random.Random(CFG["sample"]["seed"])
    out = []
    for code, n in CFG["sample"]["per_customer"].items():
        rows = jsonl_read(RAW / f"{code}.jsonl")
        rows = [r for r in rows if len(r["question_text"].split()) >= 3 and not any(p.search(r["question_text"]) for p in PII)]
        by_topic = collections.defaultdict(list)
        for r in rows:
            by_topic[coarse_topic(code, r, mapping)].append(r)
        total = sum(len(v) for v in by_topic.values())
        # proportional allocation with at least one per topic that has >= 2 percent of traffic
        alloc = {t: max(1 if len(v) / total >= 0.02 else 0, round(n * len(v) / total)) for t, v in by_topic.items()}
        picked = []
        for t, k in alloc.items():
            picked += rng.sample(by_topic[t], min(k, len(by_topic[t])))
        rng.shuffle(picked)
        for i, r in enumerate(picked[:n]):
            out.append({"email_id": f"{code}{i+1:03d}", "customer_code": code, "topic_label": coarse_topic(code, r, mapping), "topic_label_raw": r.get("topic_label"),
                        "question_text": r["question_text"], "source_conversation": r.get("conversation_id")})
    jsonl_write(TS / "01_sample.jsonl", out)
    print("sampled", len(out))


def intended_lane(code, topic, sentiment, complexity, case_specific):
    if sentiment == "upset" or case_specific:
        return "human"
    if sentiment == "neutral" and complexity == "one question" and topic in FACTUAL_TOPICS.get(code, set()):
        return "auto"
    return "review"


REWRITE_SYSTEM = """You turn a short question typed into a Danish organization's website chatbot into a realistic email to that organization, in Danish.
Rules: keep the meaning and topic of the sender's question, but express it in the sender's own words as part of a natural email; do not paste the chatbot text verbatim and never mention a chatbot. Write as a member of the public would (not as a professional); add a greeting, one or two sentences of context, and a sign-off with the fictitious first name you are given (first name only: no surname, no street, no house number, no phone, no email, no ID number, no placeholders such as "(indsæt dato)"); 60 to 180 words. The question may contain redaction tokens: [CUSTOMER] is the organization itself (write "jer" or "boligforeningen"/"jeres firma"); [NAME], [ADDRESS], [ID], [PHONE], [EMAIL] are removed details, write around them ("min lejlighed", "min adresse") without inventing them. Use no dashes as punctuation (no "—" or " - "); use commas and full stops.
You must give the email exactly the properties requested, and nothing beyond them:
- sentiment: "neutral" = matter-of-fact and polite; "mildly negative" = polite but clearly dissatisfied, impatient or disappointed (say so in one sentence); "upset" = angry or distressed: emotional wording, a complaint about how the sender has been treated in this matter, and a threat to escalate (e.g. to the board, the municipality, the press or a lawyer). Vary the wording; do not reuse the same complaint sentence.
- urgency: "none" = no deadline, no date, no request for a quick or prompt reply, and none of the words "snart", "hurtigt", "hurtigst muligt", "akut", "haster"; "time-bound" = one concrete deadline within days, written as a weekday or a date (e.g. "senest fredag" or "inden den 20.").
- complexity: "one question" = exactly one thing is asked and nothing else, no follow-up questions, no "og desuden"; "several questions" = two or three distinct questions, at least one from a different topic than the original question.
- case_specific: true = the question is about the sender's own case, contract, payment, application or history and cannot be answered from general website information; false = a general question that anyone could ask and that can be answered from general information: then do not mention the sender's own case, application, contract, payment or history at all ("min sag", "min ansøgning" are not allowed).
Return JSON: {"subject": "...", "body": "..."}"""

FIRST_NAMES = ("Anders", "Anna", "Birgit", "Camilla", "Christian", "Dorthe", "Emil", "Freja", "Hanne", "Henrik", "Ida",
               "Jakob", "Jens", "Jonas", "Karen", "Kirsten", "Lars", "Lene", "Louise", "Mads", "Malene", "Maria",
               "Martin", "Mette", "Michael", "Mikkel", "Morten", "Nanna", "Niels", "Ole", "Peter", "Pia", "Rasmus",
               "Sanne", "Simon", "Sofie", "Søren", "Thomas", "Tina", "Trine")


def _rewrite_one(r, sent, urg, comp, case, name, feedback=None):
    user = {"question": r["question_text"], "organization_type": CFG["customers"][r["customer_code"]],
            "fictitious_first_name": name, "sentiment": sent, "urgency": urg, "complexity": comp, "case_specific": case}
    if feedback:
        user["previous_attempt_rejected_because"] = feedback
    res = chat(CFG["models"]["rewriter"]["id"], REWRITE_SYSTEM, json.dumps(user, ensure_ascii=False), json_mode=True,
               max_tokens=3000, seed=CFG["sample"]["seed"] + (1 if feedback else 0))
    j = parse_json(res["text"])
    return j["subject"], j["body"], res["model"]


def step_rewrite(only_flagged=False):
    """First pass: rewrite the 200 sampled questions. With only_flagged: give every email flagged by
    the check one more attempt, with the checker's disagreement as feedback; emails that passed are kept."""
    rng = random.Random(CFG["sample"]["seed"] + 1)
    if only_flagged:
        rows = jsonl_read(TS / "04_checked.jsonl")
        names = {r["email_id"]: r.get("fictitious_sender") for r in rows}
        out, n = [], 0
        for r in rows:
            if r.get("status") != "needs_rewrite_or_drop":
                out.append(r); continue
            c = r["check"]
            problems = [f"{k} was read as {c[k]!r} instead of {r[k]!r}" for k in ("sentiment", "urgency", "complexity")
                        if c[k] != r[k]]
            if bool(c["case_specific"]) != r["case_specific"]:
                problems.append(f"case_specific was read as {bool(c['case_specific'])} instead of {r['case_specific']}")
            if c.get("contains_personal_data"):
                problems.append("it contained a surname, address, phone, email or ID number")
            if not c.get("realistic", True):
                problems.append("it read as artificial or contradictory")
            subj, body, model = _rewrite_one(r, r["sentiment"], r["urgency"], r["complexity"], r["case_specific"],
                                             names[r["email_id"]] or rng.choice(FIRST_NAMES), "; ".join(problems))
            r = {k: v for k, v in r.items() if k not in ("check", "check_agrees", "checker_model", "status")}
            out.append({**r, "subject": subj, "body": body, "rewriter_model": model, "rewrite_attempt": 2})
            n += 1
            print(n, r["email_id"], "rewritten:", "; ".join(problems)[:90])
        jsonl_write(TS / "03_emails.jsonl", out)
        return
    rows = jsonl_read(TS / "01_sample.jsonl")
    combos = list(itertools.product(CFG["properties"]["sentiment"], CFG["properties"]["urgency"], CFG["properties"]["complexity"], [False, True]))
    rng.shuffle(combos)
    out = []
    for i, r in enumerate(rows):
        sent, urg, comp, case = combos[i % len(combos)]
        name = rng.choice(FIRST_NAMES)
        subj, body, model = _rewrite_one(r, sent, urg, comp, case, name)
        out.append({**r, "sentiment": sent, "urgency": urg, "complexity": comp, "case_specific": case,
                    "fictitious_sender": name, "subject": subj, "body": body,
                    "intended_lane": intended_lane(r["customer_code"], r["topic_label"], sent, comp, case),
                    "rewriter_model": model, "rewrite_attempt": 1})
        print(i + 1, r["email_id"], sent, urg, comp, case, name)
    jsonl_write(TS / "03_emails.jsonl", out)


CHECK_SYSTEM = """You classify a Danish customer email. Return JSON with exactly these fields and allowed values:
{"sentiment": "neutral | mildly negative | upset", "urgency": "none | time-bound", "complexity": "one question | several questions", "case_specific": true | false, "contains_personal_data": true | false, "realistic": true | false}
case_specific is true when the request can only be answered by looking up the sender's own case, contract, payment, application or history. contains_personal_data is true if a real-looking full name with surname, address with house number, phone number, email address or ID number appears. realistic is false if the email reads as artificial or contradictory."""


def step_check():
    rows = jsonl_read(TS / "03_emails.jsonl")
    out, dropped = [], 0
    for r in rows:
        res = chat(CFG["models"]["judge_b"]["id"], CHECK_SYSTEM, f"Subject: {r['subject']}\n\n{r['body']}", json_mode=True)
        j = parse_json(res["text"])
        agree = all([j["sentiment"] == r["sentiment"], j["urgency"] == r["urgency"], j["complexity"] == r["complexity"], bool(j["case_specific"]) == r["case_specific"]])
        r = {**r, "check": j, "check_agrees": agree, "checker_model": res["model"]}
        if agree and not j["contains_personal_data"] and j["realistic"]:
            out.append(r)
        else:
            dropped += 1
            r["status"] = "needs_rewrite_or_drop"
            out.append(r)
    jsonl_write(TS / "04_checked.jsonl", out)
    kept = sum(1 for r in out if r.get("status") != "needs_rewrite_or_drop")
    second = sum(1 for r in out if r.get("rewrite_attempt", 1) >= 2)
    print(f"checked {len(out)}, agree and clean {kept}, flagged {dropped} ({dropped/len(out):.1%}); {second} were second attempts")
    print("Flagged emails get one more rewrite ('rewrite --only-flagged', then 'check' again); what is still flagged after that is dropped by 'finalize'.")


def step_finalize():
    """Keep the emails that passed the check; write 05_final.jsonl and the batch input for the pipeline."""
    rows = jsonl_read(TS / "04_checked.jsonl")
    keep = [r for r in rows if r.get("status") != "needs_rewrite_or_drop"]
    drop = [r for r in rows if r.get("status") == "needs_rewrite_or_drop"]
    jsonl_write(TS / "05_final.jsonl", keep)
    jsonl_write(TS / "05_dropped.jsonl", drop)
    jsonl_write(TS / "batch_input.jsonl", [{"email_id": r["email_id"], "customer_code": r["customer_code"],
                                            "subject": r["subject"], "body": r["body"]} for r in keep])
    by = collections.Counter(r["customer_code"] for r in keep)
    att = collections.Counter(r.get("rewrite_attempt", 1) for r in keep)
    print(f"final {len(keep)} emails ({dict(by)}), dropped {len(drop)} ({len(drop)/len(rows):.1%}); passed on attempt: {dict(att)}")


if __name__ == "__main__":
    step = sys.argv[1] if len(sys.argv) > 1 else "all"
    if step in ("topics", "all"): step_topics()
    if step in ("sample", "all"): step_sample()
    if step in ("rewrite", "all"): step_rewrite(only_flagged="--only-flagged" in sys.argv)
    if step in ("check", "all"): step_check()
    if step == "finalize": step_finalize()
