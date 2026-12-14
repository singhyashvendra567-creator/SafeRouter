import os
import time
from dotenv import load_dotenv
import ollama
from groq import Groq
try:
    from google import genai
except Exception:
    genai = None

load_dotenv()

_RESPONSE_CACHE = {}
_GROQ_CHAT_MODELS = None

COMPLEX_KEYWORDS = [
    "architecture", "code", "python", "debug", "algorithm", "analyze",
    "compare", "strategy", "business plan", "detailed", "explain in depth",
    "refactor", "sql", "system design", "roadmap", "microservices"
]


def _get_secret(key: str, default: str = "") -> str:
    val = os.getenv(key, "").strip()
    if val:
        return val
    try:
        import streamlit as st
        if key in st.secrets:
            return str(st.secrets[key]).strip()
    except Exception:
        pass
    return default


def get_local_ollama_model(preferred: str = "") -> str:
    preferred = preferred or _get_secret("OLLAMA_MODEL", "qwen2.5vl:3b")
    try:
        resp = ollama.list()
        models = getattr(resp, "models", None)
        if models is None and isinstance(resp, dict):
            models = resp.get("models", [])
        names = []
        for m in models or []:
            name = getattr(m, "model", None)
            if not name and isinstance(m, dict):
                name = m.get("model") or m.get("name")
            if name:
                names.append(name)
        if preferred in names:
            return preferred
        if names:
            return names[0]
    except Exception:
        pass
    return preferred


def is_complex_prompt(prompt: str) -> bool:
    words = prompt.split()
    if len(words) > 20:
        return True
    lower_p = prompt.lower()
    return any(kw in lower_p for kw in COMPLEX_KEYWORDS)


def estimate_tokens(text: str) -> int:
    return max(1, int(len(text.split()) * 1.35))


def _call_ollama(prompt: str, model_name: str) -> str:
    response = ollama.chat(
        model=model_name,
        messages=[{"role": "user", "content": prompt}],
    )
    if isinstance(response, dict):
        return response["message"]["content"]
    return response.message.content


def _pick_groq_model(client, *args, **kwargs):
    vals = list(args) + list(kwargs.values())
    eco = any((v is True) or (isinstance(v, str) and any(k in v.lower() for k in ("eco", "small", "fast", "lite"))) for v in vals)
    cache = getattr(_pick_groq_model, "_cache", None)
    if cache is None:
        try:
            skip = ("whisper", "tts", "guard", "embed", "allam", "playai", "compound", "orpheus", "safeguard")
            ids = [m.id for m in client.models.list().data]
            cache = [i for i in ids if not any(s in i.lower() for s in skip)]
        except Exception:
            cache = []
        _pick_groq_model._cache = cache
    prefs = ["llama-3.1-8b-instant", "llama3-8b", "gemma2-9b"] if eco else ["llama-3.3-70b-versatile", "llama-3.1-70b", "llama-3.1-8b-instant"]
    for p in prefs:
        for m in cache:
            if p in m.lower():
                return m
    return cache[0] if cache else ("llama-3.1-8b-instant" if eco else "llama-3.3-70b-versatile")

def _call_groq(prompt: str, eco: bool = False) -> tuple:
    api_key = _get_secret("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY missing")
    client = Groq(api_key=api_key, timeout=12.0)
    model_name = _pick_groq_model(client, eco=eco)
    completion = client.chat.completions.create(
        model=model_name,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=512,
    )
    return completion.choices[0].message.content, model_name


def _call_gemini(prompt: str) -> str:
    api_key = _get_secret("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY missing")
    client = genai.Client(api_key=api_key)
    resp = client.models.generate_content(
        model=_get_secret("GEMINI_MODEL", "gemini-2.5-flash"),
        contents=prompt,
    )
    return resp.text


def _try_local_or_eco_cloud(prompt: str, local_model: str, label_prefix: str) -> tuple:
    try:
        reply = _call_ollama(prompt, local_model)
        return reply, f"Local Ollama ({local_model}){label_prefix}", 0.0, False
    except Exception:
        try:
            reply, used_model = _call_groq(prompt, eco=True)
            return reply, f"Groq Eco-Tier ({used_model}){label_prefix}", 0.00003, True
        except Exception as e_eco:
            fallback_msg = (
                f"Edge Fallback Response: Local Ollama is not running on this cloud host "
                f"and Groq Eco-Tier was unreachable ({e_eco}). Add GROQ_API_KEY in Secrets "
                f"or run locally with Ollama for 100% offline inference."
            )
            return fallback_msg, f"Edge Safe-Mode{label_prefix}", 0.0, True


def route_query(
    prompt: str,
    has_pii: bool = False,
    simulate_offline: bool = False,
    budget_exceeded: bool = False,
    preferred_ollama: str = "",
) -> dict:
    start = time.perf_counter()
    cache_key = prompt.strip().lower()

    if not has_pii and not simulate_offline and cache_key in _RESPONSE_CACHE:
        cached_reply = _RESPONSE_CACHE[cache_key]
        latency = round(time.perf_counter() - start, 4)
        total_tokens = estimate_tokens(prompt) + estimate_tokens(cached_reply)
        baseline_cost_usd = round((total_tokens / 1000) * 0.01, 5)
        return {
            "reply": cached_reply,
            "provider": "Zero-Cost Semantic Cache",
            "mode": "CACHE",
            "latency": latency,
            "failover": False,
            "route_reason": "Repeat query served instantly from Cache ($0.00, 0 API calls)",
            "baseline_cost_usd": baseline_cost_usd,
            "actual_cost_usd": 0.0,
            "saved_usd": baseline_cost_usd,
        }

    local_model = get_local_ollama_model(preferred_ollama)
    complex_task = is_complex_prompt(prompt)

    provider = ""
    reply = ""
    failover = False
    route_reason = ""
    actual_cost_usd = 0.0
    mode = "LOCAL"

    if budget_exceeded:
        mode = "BUDGET_LOCK"
        reply, provider, actual_cost_usd, used_eco = _try_local_or_eco_cloud(prompt, local_model, " [Budget Lock]")
        route_reason = (
            "Budget Kill-Switch Active -> Shifted to Ultra-Low-Cost Eco Tier"
            if used_eco else
            "Budget Kill-Switch Active -> Forced 100% Free Local Mode"
        )
    elif has_pii or not complex_task:
        mode = "LOCAL"
        reply, provider, actual_cost_usd, used_eco = _try_local_or_eco_cloud(prompt, local_model, "")
        if has_pii:
            route_reason = (
                "PII redacted before routing to Eco-Tier (cloud host mode)"
                if used_eco else
                "Private/PII data locked 100% local ($0 cost)"
            )
        else:
            route_reason = (
                "Simple query routed to Eco-Tier (Zero-GPU Cloud Mode)"
                if used_eco else
                "Simple query routed locally ($0 cost)"
            )
    else:
        cloud_errors = []
        if not simulate_offline:
            try:
                reply, used_model = _call_groq(prompt, eco=False)
                mode = "CLOUD"
                provider = f"Groq Cloud ({used_model})"
                route_reason = "Complex task routed to high-speed Cloud (Groq)"
                actual_cost_usd = 0.00025
            except Exception as e_groq:
                cloud_errors.append(f"Groq: {e_groq}")
                try:
                    reply = _call_gemini(prompt)
                    mode = "CLOUD"
                    provider = "Gemini Cloud (Fallback)"
                    route_reason = "Groq unavailable -> shifted to Gemini Cloud"
                    failover = True
                    actual_cost_usd = 0.0003
                except Exception as e_gem:
                    cloud_errors.append(f"Gemini: {e_gem}")

        if not reply:
            failover = True
            mode = "FAILOVER"
            reply, provider, actual_cost_usd, used_eco = _try_local_or_eco_cloud(prompt, local_model, " [Failover]")
            route_reason = (
                "Primary cloud offline -> Zero-Downtime Failover to Eco-Tier"
                if used_eco else
                "Cloud offline/unreachable -> Zero-Downtime Failover to Local Ollama"
            )

    if not has_pii and reply and "Edge Fallback Response" not in reply:
        _RESPONSE_CACHE[cache_key] = reply

    latency = round(time.perf_counter() - start, 2)
    total_tokens = estimate_tokens(prompt) + estimate_tokens(reply)
    baseline_cost_usd = round((total_tokens / 1000) * 0.01, 5)
    saved_usd = max(0.0, round(baseline_cost_usd - actual_cost_usd, 5))

    return {
        "reply": reply,
        "provider": provider,
        "mode": mode,
        "latency": latency,
        "failover": failover,
        "route_reason": route_reason,
        "baseline_cost_usd": baseline_cost_usd,
        "actual_cost_usd": actual_cost_usd,
        "saved_usd": saved_usd,
    }

