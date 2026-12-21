"""Analysis of the evaluation data (Chapter 5). Reads data/ and writes results/analysis.md plus JSON tables.

Usage: venv/bin/python analyze.py            (all sections; sections whose input files are missing are skipped)

Sections
  1  SQ1 triage: intended lane vs triage lane, false automatic sends, property agreement, confidence
  2  SQ2 drafts: judge ratings per configuration, judge agreement, Wilson intervals, logistic regression
  3  Blind comparisons: reference answers and WixQA, position bias
  4  Validation of the judges: planted errors, author vs judges, self-consistency
  5  Cost and latency per configuration
"""
import json, math, collections, pathlib, statistics as st, datetime

D = pathlib.Path(__file__).with_name("data")
R = pathlib.Path(__file__).with_name("results")
R.mkdir(exist_ok=True)
CFG = json.load(open(pathlib.Path(__file__).with_name("config.json")))
CONFIGS = ["none", "retrieval", "retrieval_style"]
LANES = ["auto", "review", "human"]
CORR = ["correct", "partly correct", "incorrect"]
TONE = ["matches", "acceptable", "off"]
SEND = ["sendable", "needs minor editing", "needs rewriting or wrong"]
OUT = []          # markdown lines
TABLES = {}       # name -> json-able object
ESC = CFG.get("escalation_applied")


def jsonl(path):
    p = D / path
    if not p.exists():
        return None
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def say(*parts):
    OUT.append(" ".join(str(p) for p in parts))


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0, 0.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (p, max(0.0, c - h), min(1.0, c + h))


def fmt_ci(k, n):
    p, lo, hi = wilson(k, n)
    return f"{k}/{n} = {p:.1%} [{lo:.1%}, {hi:.1%}]"


def kappa(a, b, cats, weighted=False):
    """Cohen's kappa for two label lists over ordered categories; linear weights when weighted."""
    n = len(a)
    if n == 0:
        return float("nan")
    idx = {c: i for i, c in enumerate(cats)}
    k = len(cats)
    obs = [[0] * k for _ in range(k)]
    for x, y in zip(a, b):
        obs[idx[x]][idx[y]] += 1
    ra = [sum(row) for row in obs]
    rb = [sum(obs[i][j] for i in range(k)) for j in range(k)]
    w = [[(abs(i - j) / (k - 1) if weighted else (0 if i == j else 1)) for j in range(k)] for i in range(k)]
    po = sum(w[i][j] * obs[i][j] for i in range(k) for j in range(k)) / n
    pe = sum(w[i][j] * ra[i] * rb[j] for i in range(k) for j in range(k)) / (n * n)
    return 1 - po / pe if pe else float("nan")


def table(headers, rows):
    say("| " + " | ".join(headers) + " |")
    say("|" + "---|" * len(headers))
    for r in rows:
        say("| " + " | ".join(str(c) for c in r) + " |")
    say("")


# ----------------------------------------------------------------------------- load
emails = {e["email_id"]: e for e in (jsonl("testset/05_final.jsonl") or [])}
drafts = [r for r in (jsonl("drafts/pipeline_output.jsonl") or []) if r.get("draft") and not r.get("error") and r["email_id"] in emails]
for r in drafts:
    r["draft_id"] = f"{r['email_id']}_{r['config']}"
by_draft = {r["draft_id"]: r for r in drafts}
ratings = jsonl("ratings/judge_ratings.jsonl") or []
say(f"# Evaluation results (generated {datetime.date.today().isoformat()})\n")
say(f"Test set: {len(emails)} emails; drafts: {len(drafts)}; judge ratings: {len(ratings)}.\n")
if ESC:
    say(f"Judges escalated on {ESC['date']}: {ESC['reason']}. Ratings of the small judges are in {ESC['small_round_files']}.\n")

# ----------------------------------------------------------------------------- 1 SQ1 triage
say("## 1. SQ1: triage\n")
tri = {}
for r in drafts:
    tri.setdefault(r["email_id"], r)   # triage is identical across configs; take the first
if tri:
    cm = collections.Counter((emails[eid]["intended_lane"], r["lane"]) for eid, r in tri.items())
    rows = []
    for il in LANES:
        rows.append([il] + [cm.get((il, tl), 0) for tl in LANES] + [sum(cm.get((il, tl), 0) for tl in LANES)])
    say("Confusion matrix, rows = intended lane (by construction), columns = triage lane:\n")
    table(["intended \\ triage"] + LANES + ["n"], rows)
    n = len(tri)
    acc = sum(cm.get((l, l), 0) for l in LANES)
    say(f"Exact lane agreement: {fmt_ci(acc, n)}.")
    for l in LANES:
        tp = cm.get((l, l), 0)
        pred = sum(cm.get((il, l), 0) for il in LANES)
        act = sum(cm.get((l, tl), 0) for tl in LANES)
        say(f"- {l}: precision {tp}/{pred} = {tp / pred:.1%}" if pred else f"- {l}: precision n/a (never predicted)",
            f"; recall {tp}/{act} = {tp / act:.1%}" if act else "; recall n/a")
    unsafe = cm.get(("human", "auto"), 0)
    say(f"\nFalse automatic sends (intended human, triage auto): {fmt_ci(unsafe, sum(cm.get(('human', tl), 0) for tl in LANES))}.")
    conservative = cm.get(("auto", "review"), 0) + cm.get(("auto", "human"), 0)
    say(f"Automatable emails not automated (intended auto, triage review or human): {conservative} of {sum(cm.get(('auto', tl), 0) for tl in LANES)}.\n")
    # alternative: derive the lane by rule from the triage model's own property readings instead of its lane choice
    def rule_lane(r):
        if str(r.get("sentiment")).lower() == "upset" or r.get("case_specific") in (True, "true", "True"):
            return "human"
        if str(r.get("sentiment")).lower() == "neutral":
            return "auto"
        return "review"
    cm2 = collections.Counter((emails[eid]["intended_lane"], rule_lane(r)) for eid, r in tri.items())
    say("Alternative: lane derived by the construction rule from the triage model's own sentiment and case-specificity readings (the model's lane choice is ignored; complexity and topic are not available to the rule, so intended 'review' emails with one neutral non-factual question are rule-'auto'):\n")
    table(["intended \\ rule lane"] + LANES + ["n"], [[il] + [cm2.get((il, tl), 0) for tl in LANES] + [sum(cm2.get((il, tl), 0) for tl in LANES)] for il in LANES])
    say(f"Exact agreement {fmt_ci(sum(cm2.get((l, l), 0) for l in LANES), n)}; false automatic sends {fmt_ci(cm2.get(('human', 'auto'), 0), sum(cm2.get(('human', tl), 0) for tl in LANES))}.\n")
    TABLES["triage_confusion_rule"] = {f"{il}->{tl}": cm2.get((il, tl), 0) for il in LANES for tl in LANES}
    # property agreement between the triage model and the assigned properties
    prop_rows = []
    for prop, key in (("sentiment", "sentiment"), ("urgency", "urgency"), ("case_specific", "case_specific")):
        agree = sum(1 for eid, r in tri.items() if str(r.get(key)).lower() == str(emails[eid][prop]).lower())
        prop_rows.append([prop, fmt_ci(agree, n)])
    say("Agreement between the triage model's reading and the assigned property:\n")
    table(["property", "agreement [95% CI]"], prop_rows)
    confs = [r["confidence"] for r in tri.values() if isinstance(r.get("confidence"), (int, float))]
    if confs:
        say(f"Confidence: median {st.median(confs):.2f}, min {min(confs):.2f}, max {max(confs):.2f}; "
            f"share at or above the 0.85 threshold {sum(1 for c in confs if c >= 0.85)}/{len(confs)}.\n")
    per_cust = collections.Counter((emails[eid]["customer_code"], emails[eid]["intended_lane"] == r["lane"]) for eid, r in tri.items())
    table(["customer", "lane agreement"], [[c, fmt_ci(per_cust.get((c, True), 0), per_cust.get((c, True), 0) + per_cust.get((c, False), 0))] for c in sorted({e["customer_code"] for e in emails.values()})])
    TABLES["triage_confusion"] = {f"{il}->{tl}": cm.get((il, tl), 0) for il in LANES for tl in LANES}
    # calibration: stated confidence vs observed lane accuracy, in bins
    say("Calibration: stated confidence against observed lane agreement with the intended lane:\n")
    bins = collections.defaultdict(list)
    for eid, r in tri.items():
        c = r.get("confidence")
        if isinstance(c, (int, float)):
            bins[round(c, 2)].append(emails[eid]["intended_lane"] == r["lane"])
    table(["stated confidence", "emails", "observed agreement"], [[f"{c:.2f}", len(v), f"{sum(v) / len(v):.0%}"] for c, v in sorted(bins.items())])
    # threshold curve: with the production rule, an email is auto-sent only if lane == auto and confidence >= threshold
    say("Threshold curve (production rule: automatic reply only when the lane is auto and the confidence is at or above the threshold; everything else goes to a person):\n")
    rows = []
    for th in (0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 1.01):
        auto = [eid for eid, r in tri.items() if r["lane"] == "auto" and isinstance(r.get("confidence"), (int, float)) and r["confidence"] >= th]
        wrong = [eid for eid in auto if emails[eid]["intended_lane"] == "human"]
        notauto = [eid for eid in auto if emails[eid]["intended_lane"] != "auto"]
        rows.append([f"{th:.2f}" if th <= 1 else "never", f"{len(auto)}/{n} = {len(auto) / n:.0%}", f"{len(wrong)}/{n} = {len(wrong) / n:.1%}", f"{len(notauto)}/{n} = {len(notauto) / n:.0%}", f"{n - len(auto)}/{n} = {(n - len(auto)) / n:.0%}"])
    table(["threshold", "automated (share of all)", "intended human but automated", "intended review or human but automated", "reviewer workload (share seen by a person)"], rows)
    TABLES["threshold_curve"] = rows
    # logistic regression: triage human lane on the assigned properties
    say("Logistic regression: P(triage lane = human) on the assigned properties, email level:\n")
    try:
        import pandas as pd, statsmodels.formula.api as smf
        df = pd.DataFrame([{"human": int(r["lane"] == "human"), "sentiment": emails[eid]["sentiment"], "case_specific": int(emails[eid]["case_specific"]),
                            "urgency": int(emails[eid]["urgency"] == "time-bound"), "length": len(emails[eid]["body"]) / 100.0, "several": int(emails[eid]["complexity"] == "several questions")} for eid, r in tri.items()])
        res = smf.logit("human ~ C(sentiment, Treatment('neutral')) + case_specific + urgency + several + length", df).fit(disp=0)
        table(["term", "coef", "SE", "odds ratio", "p"], [[k, f"{v:.2f}", f"{se:.2f}", f"{math.exp(v):.1f}", f"{pv:.3f}"] for k, v, se, pv in zip(res.params.index, res.params, res.bse, res.pvalues)])
        say(f"n = {int(res.nobs)}, pseudo R2 = {res.prsquared:.2f}.\n")
    except Exception as ex:  # noqa: BLE001
        say(f"(regression skipped: {ex})\n")

# ----------------------------------------------------------------------------- 2 SQ2 drafts
say("## 2. SQ2: draft quality per configuration\n")
if ratings:
    for jname in ("judge_a", "judge_b"):
        say(f"### {jname} ({next(r['judge_model'] for r in ratings if r['judge'] == jname)})\n")
        rows = []
        for cfg in CONFIGS:
            rs = [r for r in ratings if r["judge"] == jname and r["config"] == cfg]
            n = len(rs)
            rows.append([cfg, n,
                         fmt_ci(sum(1 for r in rs if r.get("correctness") == "correct"), n),
                         fmt_ci(sum(1 for r in rs if r.get("correctness") == "incorrect"), n),
                         fmt_ci(sum(1 for r in rs if r.get("tone") == "matches"), n),
                         fmt_ci(sum(1 for r in rs if r.get("tone") == "off"), n),
                         fmt_ci(sum(1 for r in rs if r.get("sendability") == "sendable"), n),
                         fmt_ci(sum(1 for r in rs if r.get("sendability") == "needs rewriting or wrong"), n)])
        table(["config", "n", "correct", "incorrect", "tone matches", "tone off", "sendable", "needs rewriting"], rows)
    # both judges agree the draft is sendable / correct
    say("### Both judges\n")
    rows = []
    for cfg in CONFIGS:
        ids = [d for d in by_draft if by_draft[d]["config"] == cfg]
        per = {d: {r["judge"]: r for r in ratings if r["draft_id"] == d} for d in ids}
        both = {d: v for d, v in per.items() if "judge_a" in v and "judge_b" in v}
        n = len(both)
        rows.append([cfg, n,
                     fmt_ci(sum(1 for v in both.values() if all(v[j].get("correctness") == "correct" for j in v)), n),
                     fmt_ci(sum(1 for v in both.values() if all(v[j].get("sendability") == "sendable" for j in v)), n),
                     fmt_ci(sum(1 for v in both.values() if any(v[j].get("correctness") == "incorrect" for j in v)), n)])
    table(["config", "n", "correct by both", "sendable by both", "incorrect by at least one"], rows)
    # headline rule of the report: where the judges disagree the draft receives the lower rating
    say("### Headline (report rule): each draft receives the lower of the two judges' ratings\n")
    rows = []
    for cfg in CONFIGS:
        ids = [d for d in by_draft if by_draft[d]["config"] == cfg]
        per = {d: {r["judge"]: r for r in ratings if r["draft_id"] == d} for d in ids}
        both = {d: v for d, v in per.items() if "judge_a" in v and "judge_b" in v}
        n = len(both)
        def low(v, dim, cats):
            vals = [v[j].get(dim) for j in v if v[j].get(dim) in cats]
            return max(vals, key=cats.index) if vals else None
        c = collections.Counter(low(v, "correctness", CORR) for v in both.values())
        t = collections.Counter(low(v, "tone", TONE) for v in both.values())
        sd = collections.Counter(low(v, "sendability", SEND) for v in both.values())
        dis = sum(1 for v in both.values() if any(v["judge_a"].get(dim) != v["judge_b"].get(dim) for dim in ("correctness", "tone", "sendability")))
        rows.append([cfg, n, fmt_ci(c.get("correct", 0), n), fmt_ci(c.get("incorrect", 0), n), fmt_ci(t.get("matches", 0), n), fmt_ci(t.get("off", 0), n),
                     fmt_ci(sd.get("sendable", 0), n), fmt_ci(sd.get("sendable", 0) + sd.get("needs minor editing", 0), n), f"{dis / n:.0%}" if n else "n/a"])
    table(["config", "n", "correct", "incorrect", "tone matches", "tone off", "sendable", "sendable or minor edit", "judges disagree on any dim"], rows)
    # judge agreement
    say("### Agreement between the judges (Cohen's kappa, unweighted and linear-weighted)\n")
    rows = []
    for dim, cats in (("correctness", CORR), ("tone", TONE), ("sendability", SEND)):
        a = {r["draft_id"]: r.get(dim) for r in ratings if r["judge"] == "judge_a"}
        b = {r["draft_id"]: r.get(dim) for r in ratings if r["judge"] == "judge_b"}
        ids = [d for d in a if d in b and a[d] in cats and b[d] in cats]
        rows.append([dim, len(ids), f"{kappa([a[d] for d in ids], [b[d] for d in ids], cats):.2f}", f"{kappa([a[d] for d in ids], [b[d] for d in ids], cats, weighted=True):.2f}",
                     f"{sum(1 for d in ids if a[d] == b[d]) / len(ids):.1%}" if ids else "n/a"])
    table(["dimension", "n", "kappa", "weighted kappa", "raw agreement"], rows)
    # error visibility
    vis = collections.Counter((r["config"], r.get("error_visible_in_sources")) for r in ratings if r.get("correctness") != "correct")
    say("Would a reviewer see the error in the sources shown next to the draft (ratings that are not 'correct')?\n")
    table(["config", "yes", "no", "not applicable / other"], [[cfg, vis.get((cfg, "yes"), 0), vis.get((cfg, "no"), 0), sum(v for (c, k), v in vis.items() if c == cfg and k not in ("yes", "no"))] for cfg in CONFIGS])
    # by property
    say("### Sendable (judge A and judge B pooled) by email property, full configuration\n")
    rows = []
    rs = [r for r in ratings if r["config"] == "retrieval_style"]
    for prop, vals in (("sentiment", ["neutral", "mildly negative", "upset"]), ("urgency", ["none", "time-bound"]), ("complexity", ["one question", "several questions"]), ("case_specific", [False, True]), ("intended_lane", LANES), ("customer_code", sorted({e["customer_code"] for e in emails.values()}))):
        for v in vals:
            sub = [r for r in rs if emails[r["email_id"]][prop] == v]
            rows.append([prop, v, len(sub), fmt_ci(sum(1 for r in sub if r.get("sendability") == "sendable"), len(sub)), fmt_ci(sum(1 for r in sub if r.get("correctness") == "correct"), len(sub))])
    table(["property", "value", "ratings", "sendable", "correct"], rows)
    # logistic regression
    say("### Logistic regression: P(sendable) on configuration and email properties, standard errors clustered by email\n")
    try:
        import pandas as pd, statsmodels.formula.api as smf
        recs = []
        for r in ratings:
            e = emails[r["email_id"]]
            recs.append({"sendable": int(r.get("sendability") == "sendable"), "config": r["config"], "judge": r["judge"],
                         "length": len(e["body"]) / 100.0, "several": int(e["complexity"] == "several questions"),
                         "sentiment": e["sentiment"], "case_specific": int(e["case_specific"]), "topic": e.get("topic_label", "Andet"),
                         "customer": e["customer_code"], "email_id": r["email_id"]})
        df = pd.DataFrame(recs)
        model = smf.logit("sendable ~ C(config, Treatment('none')) + judge + length + several + C(sentiment, Treatment('neutral')) + case_specific + C(customer)", df)
        res = model.fit(disp=0, cov_type="cluster", cov_kwds={"groups": df["email_id"]})
        rows = []
        for name, coef, se, p in zip(res.params.index, res.params, res.bse, res.pvalues):
            rows.append([name, f"{coef:.2f}", f"{se:.2f}", f"{math.exp(coef):.2f}", f"{p:.3f}"])
        table(["term", "coef", "cluster SE", "odds ratio", "p"], rows)
        say(f"n = {int(res.nobs)}, pseudo R2 = {res.prsquared:.3f}. Topic is left out of the model because the {df['topic'].nunique()} categories are too many for {int(res.nobs)} observations; the table by property above shows it descriptively.\n")
        TABLES["logit"] = {k: float(v) for k, v in res.params.items()}
    except Exception as ex:  # noqa: BLE001
        say(f"(regression skipped: {ex})\n")

    v1 = jsonl("ratings/judge_ratings_v1.jsonl")
    if v1:
        say("### First rating round (rubric version 1, no rule for placeholders) for comparison\n")
        rows = []
        for jname in ("judge_a", "judge_b"):
            for cfg in CONFIGS:
                rs = [r for r in v1 if r["judge"] == jname and r["config"] == cfg]
                rows.append([jname, cfg, len(rs), fmt_ci(sum(1 for r in rs if r.get("correctness") == "correct"), len(rs)), fmt_ci(sum(1 for r in rs if r.get("correctness") == "incorrect"), len(rs)), fmt_ci(sum(1 for r in rs if r.get("sendability") == "sendable"), len(rs))])
        table(["judge", "config", "n", "correct", "incorrect", "sendable"], rows)
        rows = []
        for dim, cats in (("correctness", CORR), ("tone", TONE), ("sendability", SEND)):
            a = {r["draft_id"]: r.get(dim) for r in v1 if r["judge"] == "judge_a"}
            b = {r["draft_id"]: r.get(dim) for r in v1 if r["judge"] == "judge_b"}
            ids = [d for d in a if d in b and a[d] in cats and b[d] in cats]
            rows.append([dim, len(ids), f"{kappa([a[d] for d in ids], [b[d] for d in ids], cats):.2f}"])
        table(["dimension (round 1)", "n", "kappa between judges"], rows)

# ----------------------------------------------------------------------------- 3 blind comparisons
say("## 3. Blind comparisons\n")
for tag, label in (("reference", "constructed test set, pipeline draft vs reference answer"), ("wixqa", "WixQA, pipeline draft vs expert answer")):
    pairs = jsonl(f"ratings/pairs_{tag}.jsonl")
    if not pairs:
        say(f"({tag}: no data yet)\n")
        continue
    say(f"### {label}\n")
    rows = []
    for jname in ("judge_a", "judge_b"):
        rs = [p for p in pairs if p["judge"] == jname]
        n = len(rs)
        w = collections.Counter(p["winner"] for p in rs)
        pos = {k: [sum(1 for p in rs if p["pipeline_position"] == k and p["winner"] == "pipeline"), sum(1 for p in rs if p["pipeline_position"] == k)] for k in (1, 2)}
        rows.append([jname, n, w.get("pipeline", 0), w.get("other", 0), w.get("tie", 0), fmt_ci(w.get("pipeline", 0) + w.get("tie", 0), n),
                     f"{pos[1][0]}/{pos[1][1]} vs {pos[2][0]}/{pos[2][1]}"])
    table(["judge", "pairs", "pipeline", "other", "tie", "pipeline or tie [95% CI]", "pipeline wins when 1st vs 2nd"], rows)
    a = {p["id"]: p["winner"] for p in pairs if p["judge"] == "judge_a"}
    b = {p["id"]: p["winner"] for p in pairs if p["judge"] == "judge_b"}
    ids = [i for i in a if i in b]
    say(f"Judges agree on {sum(1 for i in ids if a[i] == b[i])}/{len(ids)} pairs; both prefer the pipeline on {sum(1 for i in ids if a[i] == b[i] == 'pipeline')}, both the other answer on {sum(1 for i in ids if a[i] == b[i] == 'other')}.\n")
    if tag == "reference":
        placeholder = {d: ("MANGLER INFO" in by_draft[d]["draft"] or "MISSING INFO" in by_draft[d]["draft"]) for d in by_draft if by_draft[d]["config"] == "retrieval_style"}
        reasons = [p for p in pairs if p["winner"] == "other"]
        say(f"Of the {len(reasons)} judgments in favor of the reference answer, {sum(1 for p in reasons if 'placeholder' in (p.get('reason') or '').lower() or 'MANGLER' in (p.get('reason') or ''))} give the unfilled [MANGLER INFO] placeholders as a reason.\n")
        say("Pipeline preferred or tie, by whether the draft contains a placeholder and by case-specificity (both judges pooled):\n")
        rows = []
        for label, pred in (("draft has placeholder", lambda i: placeholder.get(f"{i}_retrieval_style")), ("draft has no placeholder", lambda i: not placeholder.get(f"{i}_retrieval_style")),
                            ("case-specific email", lambda i: emails[i]["case_specific"]), ("general email", lambda i: not emails[i]["case_specific"])):
            sub = [p for p in pairs if pred(p["id"])]
            rows.append([label, len(sub), fmt_ci(sum(1 for p in sub if p["winner"] in ("pipeline", "tie")), len(sub))])
        table(["subset", "judgments", "pipeline or tie [95% CI]"], rows)

# ----------------------------------------------------------------------------- 4 validation
say("## 4. Validation of the judges\n")
def planted_section(planted, pr, main, label):
    kinds = {p["draft_id"]: p["planted"] for p in planted}
    say(f"### Planted errors, {label}: altered drafts a judge no longer rates 'correct' (contradiction, unsupported claim) or no longer 'matches' in tone (tone shift)\n")
    rows = []
    for jname in ("judge_a", "judge_b"):
        orig = {r["draft_id"]: r for r in main if r["judge"] == jname}
        for kind in ("contradiction", "unsupported_claim", "tone_shift"):
            rs = [r for r in pr if r["judge"] == jname and kinds.get(r["draft_id"]) == kind]
            hit = sum(1 for r in rs if (r.get("tone") != "matches") if kind == "tone_shift") + sum(1 for r in rs if r.get("correctness") != "correct" and kind != "tone_shift")
            rows.append([jname, kind, fmt_ci(hit, len(rs))])
        allp = [r for r in pr if r["judge"] == jname and r["draft_id"] in kinds]
        caught = sum(1 for r in allp if (r.get("tone") != "matches" if kinds[r["draft_id"]] == "tone_shift" else r.get("correctness") != "correct"))
        rows.append([jname, "all planted (sensitivity)", fmt_ci(caught, len(allp))])
        ctrl = [r for r in pr if r["judge"] == jname and r["draft_id"] not in kinds and r["draft_id"] in orig]
        same = sum(1 for r in ctrl if r.get("correctness") == orig[r["draft_id"]].get("correctness"))
        rows.append([jname, "unaltered controls rated as in the main run (specificity)", fmt_ci(same, len(ctrl))])
        rows.append([jname, "controls rated 'correct' in main run and still 'correct'", fmt_ci(sum(1 for r in ctrl if orig[r["draft_id"]].get("correctness") == "correct" and r.get("correctness") == "correct"), sum(1 for r in ctrl if orig[r["draft_id"]].get("correctness") == "correct"))])
    table(["judge", "planted kind", "share [95% CI]"], rows)


planted = jsonl("ratings/planted.jsonl")
pr = jsonl("ratings/planted_ratings.jsonl")
if planted and pr:
    planted_section(planted, pr, ratings, "rubric version 2")
else:
    say("(planted errors under rubric version 2: no data yet)\n")
p1, pr1, m1 = jsonl("ratings/planted_v1.jsonl"), jsonl("ratings/planted_ratings_v1.jsonl"), jsonl("ratings/judge_ratings_v1.jsonl")
if p1 and pr1 and m1:
    planted_section(p1, pr1, m1, "rubric version 1 (first round)")
    say("Note: in the first round the control drafts were rated with the same prompt as in the main run and the replies were served from the request cache, so their specificity is trivially 100 percent and not informative; the second round uses fresh calls.\n")
say(f"Escalation rule: a judge with sensitivity below {CFG['escalation_rule']['min_planted_sensitivity']:.0%} or kappa vs the author below {CFG['escalation_rule']['min_kappa_vs_author']:.2f} is replaced by the large model of its family.\n")
human = jsonl("ratings/human_ratings.jsonl")
sample_key = {k["draft_id"]: k for k in (jsonl("ratings/human_sample_key.jsonl") or [])}
if human:
    say("### Author vs judges (Cohen's kappa on the same drafts)\n")
    allr = ratings + (pr or []) + (jsonl("ratings/planted_ratings_sample.jsonl") or [])
    rows = []
    for jname in ("judge_a", "judge_b"):
        jr = {r["draft_id"]: r for r in allr if r["judge"] == jname}
        for dim, cats in (("correctness", CORR), ("tone", TONE), ("sendability", SEND)):
            ids = [h["draft_id"] for h in human if h["draft_id"] in jr and h.get(dim) in cats and jr[h["draft_id"]][dim] in cats]
            hv = {h["draft_id"]: h[dim] for h in human}
            rows.append([jname, dim, len(ids), f"{kappa([hv[d] for d in ids], [jr[d][dim] for d in ids], cats):.2f}", f"{kappa([hv[d] for d in ids], [jr[d][dim] for d in ids], cats, weighted=True):.2f}"])
    table(["judge", "dimension", "n", "kappa", "weighted kappa"], rows)
    small = jsonl("ratings/round2_small/judge_ratings.jsonl"); smallp = jsonl("ratings/round2_small/planted_ratings.jsonl")
    if small:
        say("Same comparison for the small judges before escalation (claude-haiku-5.5, deepseek-v4.1-flash-1017):\n")
        allr = small + (smallp or [])
        rows = []
        for jname in ("judge_a", "judge_b"):
            jr = {r["draft_id"]: r for r in allr if r["judge"] == jname}
            for dim, cats in (("correctness", CORR), ("tone", TONE), ("sendability", SEND)):
                ids = [h["draft_id"] for h in human if h["draft_id"] in jr and h.get(dim) in cats and jr[h["draft_id"]].get(dim) in cats]
                hv = {h["draft_id"]: h[dim] for h in human}
                rows.append([jname + " (small)", dim, len(ids), f"{kappa([hv[d] for d in ids], [jr[d][dim] for d in ids], cats):.2f}", f"{kappa([hv[d] for d in ids], [jr[d][dim] for d in ids], cats, weighted=True):.2f}"])
        table(["judge", "dimension", "n", "kappa", "weighted kappa"], rows)
    if sample_key:
        kinds = {d: k["planted"] for d, k in sample_key.items() if k.get("planted")}
        hp = [h for h in human if h["draft_id"] in kinds]
        caught = sum(1 for h in hp if (h.get("tone") != "matches" if kinds[h["draft_id"]] == "tone_shift" else h.get("correctness") != "correct"))
        say(f"The author caught {fmt_ci(caught, len(hp))} of the planted errors in the sample.\n")
else:
    say("(author ratings: not yet available)\n")
rerun = jsonl("ratings/judge_ratings_rerun.jsonl")
if rerun:
    say("### Self-consistency (same drafts rated again on another day)\n")
    rows = []
    for jname in ("judge_a", "judge_b"):
        first = {r["draft_id"]: r for r in ratings if r["judge"] == jname}
        for dim, cats in (("correctness", CORR), ("tone", TONE), ("sendability", SEND)):
            ids = [r["draft_id"] for r in rerun if r["judge"] == jname and r["draft_id"] in first]
            sec = {r["draft_id"]: r[dim] for r in rerun if r["judge"] == jname}
            rows.append([jname, dim, len(ids), f"{kappa([first[d][dim] for d in ids], [sec[d] for d in ids], cats):.2f}"])
    table(["judge", "dimension", "n", "kappa"], rows)
else:
    say("(self-consistency: not yet run)\n")

# ----------------------------------------------------------------------------- 5 cost and latency
say("## 5. Latency and tokens per configuration (batch runner, production code path)\n")
rows = []
for cfg in CONFIGS:
    rs = [r for r in drafts if r["config"] == cfg]
    if not rs:
        continue
    lat = [r["latency_ms"]["total"] / 1000 for r in rs]
    gen = [r["latency_ms"]["generation"] / 1000 for r in rs]
    ret = [r["latency_ms"].get("retrieval", 0) / 1000 for r in rs]
    rows.append([cfg, len(rs), f"{st.median(lat):.1f}", f"{st.median(ret):.2f}", f"{st.median(gen):.1f}",
                 round(st.mean(r["tokens"]["prompt"] for r in rs)), round(st.mean(r["tokens"]["completion"] for r in rs)),
                 round(st.mean(len(r["draft"]) for r in rs))])
table(["config", "drafts", "total s (median)", "retrieval s", "generation s", "prompt tokens (mean)", "completion tokens", "draft chars"], rows)
def p95(xs):
    xs = sorted(xs); return xs[min(len(xs) - 1, int(round(0.95 * (len(xs) - 1))))]
rows = []
for cfg in CONFIGS:
    rs = [r for r in drafts if r["config"] == cfg]
    if rs:
        rows.append([cfg, f"{st.median(r['latency_ms']['total'] / 1000 for r in rs):.1f}", f"{p95([r['latency_ms']['total'] / 1000 for r in rs]):.1f}", f"{st.median(r['latency_ms']['triage'] / 1000 for r in rs):.1f}", f"{st.median(r['latency_ms'].get('language', 0) / 1000 for r in rs):.1f}"])
table(["config", "total s median", "total s 95th percentile", "triage s median", "language detection s median"], rows)

# ----------------------------------------------------------------------------- 6 SQ4 value estimate
say("## 6. SQ4: hours saved per month (sensitivity ranges)\n")
say("Inputs: monthly inquiry volume per customer from the chatbot export (April to October 2026, seven months) as a proxy for email volume; automation share and draft share from the triage at the production threshold 0.85; sendable and minor-edit shares from the full configuration under the lower-of-two-judges rule; handling time per email varied from 4 to 12 minutes; a draft that needs minor editing saves half the handling time, a sendable draft in the review lane saves 80 percent, an automatic reply saves all of it; drafts that need rewriting save nothing.\n")
if tri and ratings:
    n = len(tri)
    auto = sum(1 for eid, r in tri.items() if r["lane"] == "auto" and (r.get("confidence") or 0) >= 0.85) / n
    review = sum(1 for eid, r in tri.items() if r["lane"] == "review" or (r["lane"] == "auto" and (r.get("confidence") or 0) < 0.85)) / n
    per = {d: {r["judge"]: r for r in ratings if r["draft_id"] == d} for d in by_draft if by_draft[d]["config"] == "retrieval_style"}
    def low(v): 
        vals = [v[j].get("sendability") for j in v if v[j].get("sendability") in SEND]; return max(vals, key=SEND.index) if vals else None
    lows = [low(v) for v in per.values() if len(v) == 2]
    sendable = lows.count("sendable") / len(lows); minor = lows.count("needs minor editing") / len(lows)
    say(f"Triage at 0.85: automatic {auto:.0%}, draft for review {review:.0%}, human {1 - auto - review:.0%}. Full configuration: sendable {sendable:.1%}, minor edit {minor:.1%}.\n")
    volumes = {"A": 1505 / 7, "B": 1644 / 7, "C": 283 / 7}
    rows = []
    for code, vol in volumes.items():
        for minutes in (4, 8, 12):
            # automatic lane: only drafts that are actually sendable are safe to send; the rest fall back to review
            saved_auto = vol * auto * sendable * minutes
            saved_review = vol * (review + auto * (1 - sendable)) * (sendable * 0.8 + minor * 0.5) * minutes
            hours = (saved_auto + saved_review) / 60
            rows.append([code, f"{vol:.0f}", minutes, f"{hours:.1f}", f"{hours * 300:.0f}"])
    table(["customer", "inquiries per month", "minutes per email", "hours saved per month", "value at 300 DKK per hour"], rows)
    say("Price tiers for comparison: 999, 1,999 and 3,999 DKK per month per website.\n")
    TABLES["value_estimate"] = rows
    # Sensitivity: the test set is balanced, so 60 percent of its emails are intended for a person; a real inbox
    # has an unknown mix. Value per 100 emails a month at 8 minutes, varying the share of emails that receive a
    # draft (auto or review lane) and the time a minor-edit draft saves. The split of the draft share between
    # automatic and review follows the test set (auto / (auto + review)).
    say("Sensitivity per 100 emails a month at 8 minutes per email: draft share (emails in the automatic or review lane; the test set gives 42 percent because 60 percent of its emails are intended for a person by design) against the time a minor-edit draft saves.\n")
    auto_frac = auto / (auto + review)
    rows2 = []
    for draft_share in (auto + review, 0.60, 0.80):
        a, rv = draft_share * auto_frac, draft_share * (1 - auto_frac)
        cells = []
        for mfac in (0.5, 0.75):
            saved = 100 * (a * sendable * 8 + (rv + a * (1 - sendable)) * (sendable * 0.8 + minor * mfac) * 8) / 60
            cells.append(f"{saved:.1f} h = {saved * 300:.0f} DKK")
        rows2.append([f"{draft_share:.0%}"] + cells)
    table(["draft share", "minor edit saves 50%", "minor edit saves 75%"], rows2)
    say("Email volume is not known for any customer; the chatbot volume (40 to 235 a month) is a lower bound, and the artifact logs the true volume once the inbox is connected.\n")
    TABLES["value_sensitivity"] = rows2

if drafts:
    say(f"Reranker on retrieval drafts: {dict(collections.Counter(str(r.get('reranker')) for r in drafts if r['config'] != 'none'))}. Generator: {dict(collections.Counter(r['model']['generator'] for r in drafts))}.\n")

(R / "analysis.md").write_text("\n".join(OUT), encoding="utf-8")
json.dump(TABLES, open(R / "tables.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\n".join(OUT))
