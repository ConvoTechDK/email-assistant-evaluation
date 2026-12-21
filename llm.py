"""Minimal OpenRouter client (OpenAI-compatible chat completions) with retries and JSON extraction.

All models in the study are called through this one function so that provider,
model id, temperature and token usage are logged uniformly.
"""
import json, os, time, re, hashlib, pathlib
import urllib.request
import ssl
try:
    import certifi
    _SSL_CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:  # the python.org build has no CA bundle without certifi
    _SSL_CTX = ssl.create_default_context()
import urllib.error

CFG = json.load(open(pathlib.Path(__file__).with_name("config.json")))
CACHE_DIR = pathlib.Path(__file__).with_name("data") / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _key():
    k = os.environ.get(CFG["api_key_env"])
    if not k:
        raise SystemExit(f"Set {CFG['api_key_env']} in the environment before running.")
    return k



def _reasoning_for(model_id):
    """Reasoning setting per model. OpenRouter rejects {"enabled": false} for models where reasoning
    is mandatory (OpenAI GPT-5 series, Qwen3.8); those get the lowest effort instead, which costs
    no or very few reasoning tokens. CFG["reasoning_overrides"] maps model id -> setting."""
    overrides = CFG.get("reasoning_overrides", {})
    if model_id in overrides:
        return overrides[model_id]
    return CFG.get("reasoning", {"enabled": False})


def chat(model_id, system, user, temperature=None, max_tokens=None, json_mode=False, cache=True, seed=None):
    """Call a model once. Returns dict(text, model, usage, latency_ms). Cached on disk by request hash."""
    body = {
        "model": model_id,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": CFG["temperature"] if temperature is None else temperature,
        "max_tokens": max_tokens or CFG["max_tokens"],
    }
    if seed is not None:
        body["seed"] = seed
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    # Reasoning models (DeepSeek V4.x, Qwen3.8, GPT-6.x) otherwise spend the whole token budget on
    # hidden reasoning and return no content. The judges and helpers are run without reasoning so
    # the rating is a direct, reproducible read of the rubric; CFG["reasoning"] can override.
    body["reasoning"] = _reasoning_for(model_id)
    h = hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    cpath = CACHE_DIR / f"{h}.json"
    if cache and cpath.exists():
        return json.load(open(cpath))
    req = urllib.request.Request(
        CFG["openrouter_base_url"] + "/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {_key()}", "Content-Type": "application/json",
                 "HTTP-Referer": "https://convotech.dk", "X-Title": "ConvoTech email assistant evaluation"},
    )
    delay = 2.0
    for attempt in range(6):
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=180, context=_SSL_CTX) as r:
                data = json.load(r)
            msg = data["choices"][0]["message"]
            if not msg.get("content"):
                raise RuntimeError(f"empty content from {data.get('model', model_id)}: "
                                   f"finish={data['choices'][0].get('finish_reason')} usage={data.get('usage')}")
            out = {
                "text": msg["content"],
                "model": data.get("model", model_id),
                "usage": data.get("usage", {}),
                "latency_ms": int((time.time() - t0) * 1000),
            }
            if cache:
                json.dump(out, open(cpath, "w"), ensure_ascii=False)
            return out
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < 5:
                time.sleep(delay); delay *= 2; continue
            if e.code == 402 and attempt < 3:
                # in-flight budget exhausted on a low balance: wait for earlier requests to settle, then retry
                time.sleep(125); continue
            try:
                detail = e.read().decode()[:500]
            except Exception:
                detail = ""
            raise RuntimeError(f"OpenRouter HTTP {e.code} for {model_id}: {detail}") from e
        except (urllib.error.URLError, TimeoutError):
            if attempt < 5:
                time.sleep(delay); delay *= 2; continue
            raise


def parse_json(text):
    """Extract the JSON object from a model reply. Tolerates text around it, raw newlines inside strings and
    a broken first attempt followed by a corrected object (the last complete top-level object wins)."""
    dec = json.JSONDecoder(strict=False)
    objs, i = [], 0
    while True:
        i = text.find("{", i)
        if i < 0:
            break
        try:
            obj, end = dec.raw_decode(text[i:])
            objs.append(obj); i += end
        except json.JSONDecodeError:
            i += 1
    if not objs:
        raise ValueError("no JSON object in reply: " + text[:800])
    return objs[-1]


def jsonl_read(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def jsonl_write(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
