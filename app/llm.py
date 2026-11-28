"""LLM providers behind one small interface: client.messages.create(...) -> object with .content and .stop_reason.

engine.chat keeps conversations in Anthropic's block format (text / tool_use / tool_result). Two providers:
  - Vercel AI Gateway (Anthropic SDK, OIDC token on Vercel): used when no Google key is set.
  - Google Gemini through its OpenAI-compatible endpoint: used when GOOGLE_GENERATIVE_AI_API_KEY
    (or GEMINI_API_KEY) is set. Free tier, no card. The key stays in a server-side env var.
For Gemini, each turn is converted to OpenAI chat format and back. Provider-specific fields on a tool
call (Gemini's thought signature arrives as `extra_content`) are kept on the stored block as `_extra`
and sent back unchanged, which multi-step tool calling needs.
"""
from __future__ import annotations
import json, os, time, uuid

GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta/openai/"
DROP_KEYS = {"additionalProperties", "maxLength", "minimum"}   # outside Gemini's schema subset


def gemini_key():
    return os.getenv("GOOGLE_GENERATIVE_AI_API_KEY") or os.getenv("GEMINI_API_KEY")


def provider():
    return "gemini" if gemini_key() else "gateway"


# Free-tier Gemini models, tried in order. On 28 Nov 2026 the larger flash models (3.5, 3.8) on the free tier often
# returned 503 "high demand" or took 20-40 s, while the flash-lite models answered in about a second.
DEFAULT_MODELS = "gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-flash-lite-latest"


def gemini_models():
    return [m.strip() for m in os.getenv("GEMINI_MODELS", os.getenv("GEMINI_MODEL", DEFAULT_MODELS)).split(",") if m.strip()]


def model_name():
    if provider() == "gemini":
        return "google/" + gemini_models()[0]
    return os.getenv("AI_GATEWAY_MODEL", "anthropic/claude-opus-5.5")


def _clean_schema(s):
    if isinstance(s, dict):
        return {k: _clean_schema(v) for k, v in s.items() if k not in DROP_KEYS}
    if isinstance(s, list):
        return [_clean_schema(x) for x in s]
    return s


def openai_tools(tool_schemas):
    out = []
    for t in tool_schemas:
        fn = {"name": t["name"], "description": t["description"]}
        params = _clean_schema(t["input_schema"])
        if params.get("properties"):
            if not params.get("required"):
                params.pop("required", None)
            fn["parameters"] = params
        out.append({"type": "function", "function": fn})
    return out


def to_openai(system_blocks, messages):
    """Anthropic-format history -> OpenAI chat messages."""
    out = [{"role": "system", "content": "\n\n".join(b["text"] for b in system_blocks)}]
    for m in messages:
        c = m["content"]
        if isinstance(c, str):
            out.append({"role": m["role"], "content": c})
        elif m["role"] == "assistant":
            text = "\n".join(b["text"] for b in c if b["type"] == "text").strip()
            calls = [{"id": b["id"], "type": "function",
                      "function": {"name": b["name"], "arguments": json.dumps(b["input"])}, **(b.get("_extra") or {})}
                     for b in c if b["type"] == "tool_use"]
            msg = {"role": "assistant", "content": text or None}
            if calls:
                msg["tool_calls"] = calls
            out.append(msg)
        else:
            for b in c:
                if b.get("type") == "tool_result":
                    out.append({"role": "tool", "tool_call_id": b["tool_use_id"], "content": b["content"]})
                elif b.get("type") == "text":
                    out.append({"role": "user", "content": b["text"]})
    return out


def from_openai(choice):
    """OpenAI choice -> (Anthropic-style blocks, stop_reason)."""
    msg = choice.get("message") or {}
    blocks = []
    text = msg.get("content")
    if isinstance(text, list):
        text = "".join(p.get("text", "") for p in text if isinstance(p, dict))
    if text and text.strip():
        blocks.append({"type": "text", "text": text})
    for tc in msg.get("tool_calls") or []:
        fn = tc.get("function") or {}
        try:
            args = json.loads(fn.get("arguments") or "{}")
        except json.JSONDecodeError:
            args = {}
        extra = {k: v for k, v in tc.items() if k not in ("id", "type", "function", "index")}
        blocks.append({"type": "tool_use", "id": tc.get("id") or ("call_" + uuid.uuid4().hex[:12]),
                       "name": fn.get("name"), "input": args if isinstance(args, dict) else {}, "_extra": extra})
    stop = "tool_use" if any(b["type"] == "tool_use" for b in blocks) else "end_turn"
    return blocks, stop


def _auth_error(text):
    t = (text or "").lower()
    return any(w in t for w in ("api key", "api_key", "unauthenticated", "permission_denied", "credential", "access_token_type", "authentication"))


class _Busy:
    """Stands in for a response when the request itself failed (timeout, connection reset)."""
    status_code = 504

    def __init__(self, e):
        self.text = f"{e.__class__.__name__}: {str(e)[:200]}"


class _Resp:
    def __init__(self, content, stop_reason):
        self.content, self.stop_reason = content, stop_reason


class GeminiClient:
    """Duck-types anthropic.Anthropic().messages.create for engine.chat."""

    def __init__(self, key, http=None, model=None):
        import httpx
        self.models = [model] if model else gemini_models()
        self.model = self.models[0]
        self.effort = os.getenv("GEMINI_REASONING", "skip")     # "skip" leaves reasoning_effort out (model default)
        self.key = key
        self.http = http or httpx.Client(timeout=httpx.Timeout(float(os.getenv("GEMINI_TIMEOUT", "45")), connect=10))
        # Classic "AIza" keys and the newer "AQ." auth keys are both accepted with a Bearer header on the
        # OpenAI-compatible route in Google's docs, but some AQ. keys are reported to fail there. On an auth
        # error we retry once with x-goog-api-key (one credential only) and keep whichever mode worked.
        self.auth_modes = ["bearer", "goog"]
        self.messages = self

    def _headers(self, mode):
        h = {"Content-Type": "application/json"}
        if mode == "bearer":
            h["Authorization"] = f"Bearer {self.key}"
        else:
            h["x-goog-api-key"] = self.key
        return h

    def _post(self, body):
        """Try each model in order. Busy (429/500/503) gets one quick retry, then the next model."""
        r = None
        for model in self.models:
            body = {**body, "model": model}
            for mode in list(self.auth_modes):
                for attempt in range(2):
                    t0 = time.time()
                    try:
                        r = self.http.post(GEMINI_BASE + "chat/completions", content=json.dumps(body), headers=self._headers(mode))
                    except Exception as e:      # timeout or connection error: treat like a busy model
                        print(f"gemini {model} auth={mode} attempt={attempt} error={e.__class__.__name__} secs={time.time() - t0:.1f}", flush=True)
                        r = _Busy(e)
                        break
                    print(f"gemini {model} auth={mode} attempt={attempt} status={r.status_code} secs={time.time() - t0:.1f}", flush=True)
                    if r.status_code in (429, 500, 503) and attempt == 0:
                        time.sleep(2)
                        continue
                    break
                if r.status_code in (400, 401, 403) and _auth_error(r.text) and mode != self.auth_modes[-1]:
                    continue
                break
            if r.status_code < 300:
                if mode != self.auth_modes[0]:
                    self.auth_modes = [mode] + [m for m in self.auth_modes if m != mode]
                if model != self.models[0]:          # stick with the model that answered for the rest of this turn
                    self.models = [model] + [m for m in self.models if m != model]
                self.model = model
                return r
            if r.status_code not in (429, 500, 503, 504, 404):
                return r                              # a real error (bad request, auth): don't hide it behind a fallback
        return r

    def create(self, model=None, max_tokens=2500, system=(), tools=(), messages=()):
        body = {"messages": to_openai(system, messages), "tools": openai_tools(tools),
                "max_tokens": max(max_tokens, 8000)}      # thinking tokens count against this limit on Gemini
        if self.effort and self.effort != "skip":
            body["reasoning_effort"] = self.effort
        r = self._post(body)
        if r.status_code >= 300:
            raise RuntimeError(f"Gemini API error {r.status_code}: {r.text[:300]}")
        data = r.json()
        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError(f"Gemini returned no answer: {json.dumps(data)[:300]}")
        blocks, stop = from_openai(choices[0])
        if not blocks:
            blocks = [{"type": "text", "text": "I couldn't produce an answer to that. Please rephrase or ask a narrower question."}]
        return _Resp(blocks, stop)


def list_gemini_models():
    import httpx
    r = httpx.get(GEMINI_BASE + "models", headers={"Authorization": f"Bearer {gemini_key()}"}, timeout=30)
    auth = "bearer"
    if r.status_code in (400, 401, 403) and _auth_error(r.text):
        r = httpx.get(GEMINI_BASE + "models", headers={"x-goog-api-key": gemini_key()}, timeout=30)
        auth = "x-goog-api-key"
    if r.status_code >= 300:
        return {"error": f"{r.status_code}: {r.text[:300]}", "auth": auth}
    out = {"auth": auth, "models": sorted(m.get("id", "") for m in r.json().get("data", []))}
    return out


def ping_models(models, timeout=40, effort=None):
    """One tiny completion per model, in parallel, to compare latency and availability on this key."""
    import httpx
    from concurrent.futures import ThreadPoolExecutor

    def one(m):
        t = time.time()
        body = {"model": m, "messages": [{"role": "user", "content": "Reply with the single word OK."}], "max_tokens": 2000}
        eff = effort or os.getenv("GEMINI_REASONING", "skip")
        if eff != "skip":
            body["reasoning_effort"] = eff
        try:
            r = httpx.post(GEMINI_BASE + "chat/completions", content=json.dumps(body), timeout=timeout,
                           headers={"Authorization": f"Bearer {gemini_key()}", "Content-Type": "application/json"})
            txt = r.text[:200] if r.status_code >= 300 else ((r.json().get("choices") or [{}])[0].get("message") or {}).get("content")
            return {"model": m, "status": r.status_code, "secs": round(time.time() - t, 1), "out": txt}
        except Exception as e:
            return {"model": m, "status": "exception", "secs": round(time.time() - t, 1), "out": f"{e.__class__.__name__}: {str(e)[:150]}"}

    with ThreadPoolExecutor(len(models)) as ex:
        return list(ex.map(one, [m.strip() for m in models if m.strip()]))
