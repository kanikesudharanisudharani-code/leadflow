import json, re, time, urllib.request, urllib.error
from . import config

SCHEMA = json.loads((config.ROOT / "prompts" / "schema.json").read_text(encoding="utf-8"))
_last_call = 0.0
usage = {"calls": 0, "in": 0, "out": 0}

def system_prompt(version):
    text = (config.ROOT / "prompts" / f"extract_{version}.txt").read_text(encoding="utf-8")
    return text.replace("{schema}", json.dumps(SCHEMA))

def validate(data):
    """Return a list of schema errors (empty list = valid)."""
    if not isinstance(data, dict):
        return ["output is not a JSON object"]
    errors = []
    for key, rule in SCHEMA.items():
        if key not in data:
            errors.append(f"missing key {key}")
            continue
        v = data[key]
        if v is None:
            if not rule.get("nullable"):
                errors.append(f"{key} must not be null")
        elif rule["type"] == "number":
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= 1:
                errors.append(f"{key} must be a number from 0 to 1")
        elif not isinstance(v, str):
            errors.append(f"{key} must be a string")
        elif "enum" in rule and v not in rule["enum"]:
            errors.append(f"{key} must be one of {rule['enum']}")
    return errors

def parse(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        raise ValueError("no JSON object in output")
    data = json.loads(m.group(0))
    errors = validate(data)
    if errors:
        raise ValueError("; ".join(errors))
    return {k: data[k] for k in SCHEMA}

def _call(messages, model):
    global _last_call
    wait = float(config.get("LLM_MIN_INTERVAL", "6.5")) - (time.time() - _last_call)
    if wait > 0:
        time.sleep(wait)
    _last_call = time.time()
    body = {"model": model, "messages": messages, "temperature": 0}
    req = urllib.request.Request(
        config.get("LLM_BASE_URL", "https://api.groq.com/openai/v1") + "/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + config.get("LLM_API_KEY"),
                 "Content-Type": "application/json", "User-Agent": "leadflow/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.load(r)
    usage["calls"] += 1
    usage["in"] += out.get("usage", {}).get("prompt_tokens", 0)
    usage["out"] += out.get("usage", {}).get("completion_tokens", 0)
    return out["choices"][0]["message"]["content"]

def extract(text, version, model, retries=3):
    """LLM extraction with retry and repair. Raises RuntimeError when all attempts fail."""
    safe = text.replace("<", "(").replace(">", ")")[:3000]
    messages = [{"role": "system", "content": system_prompt(version)},
                {"role": "user", "content": f"<lead_message>\n{safe}\n</lead_message>"}]
    last = ""
    for attempt in range(retries):
        try:
            reply = _call(messages, model)
            return parse(reply)
        except ValueError as e:  # malformed output: ask the model to repair it
            last = str(e)
            messages = messages[:2] + [
                {"role": "assistant", "content": reply or ""},
                {"role": "user", "content": f"Invalid output: {last}. Return only the corrected JSON."}]
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}: {e.read()[:200].decode(errors='ignore')}"
            if e.code in (401, 403, 404):
                break
            time.sleep(int(e.headers.get("retry-after") or 2 ** (attempt + 2)) if e.code == 429 else 2 ** attempt)
        except (urllib.error.URLError, TimeoutError, OSError, KeyError) as e:
            last = str(e)
            time.sleep(2 ** attempt)
    raise RuntimeError(last)
