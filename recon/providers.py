"""Which LLM runs the agent. The tools, guardrail and report format are the same for every provider.

Pick one in the app sidebar, or set RECON_PROVIDER (and optionally RECON_MODEL) in .env.
Claude uses Anthropic's own API. The others are all called through the OpenAI-compatible
Chat Completions format, so one code path in agent.py covers them.

Default model names change over time; if a provider rejects one, set RECON_MODEL or type a
current model name in the sidebar.
"""
import os

PROVIDERS = {
    "anthropic": {"label": "Claude (Anthropic)", "kind": "anthropic",
                  "key_env": ["ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"],
                  "default_model": "claude-opus-5-5", "base_url": None},
    "groq": {"label": "Groq (free tier)", "kind": "openai",
             "key_env": ["GROQ_API_KEY"],
             "default_model": "llama-3.3-70b-versatile",
             "base_url": "https://api.groq.com/openai/v1"},
    "gemini": {"label": "Google Gemini (free tier)", "kind": "openai",
               "key_env": ["GEMINI_API_KEY"],
               "default_model": "gemini-2.5-flash",
               "base_url": "https://generativelanguage.googleapis.com/v1beta/openai"},
    "xai": {"label": "xAI Grok", "kind": "openai",
            "key_env": ["XAI_API_KEY"],
            "default_model": "grok-4",
            "base_url": "https://api.x.ai/v1"},
    "ollama": {"label": "Local model (Ollama)", "kind": "openai",
               "key_env": [],  # no key; needs `ollama serve` and a pulled model
               "default_model": "qwen2.5:7b",
               "base_url": os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434/v1")},
}


def default_provider() -> str:
    name = os.environ.get("RECON_PROVIDER", "anthropic").strip().lower()
    return name if name in PROVIDERS else "anthropic"


def default_model(provider: str) -> str:
    # RECON_MODEL only applies to the provider chosen in .env, so switching providers in the
    # sidebar doesn't send e.g. a Claude model name to Groq.
    if provider == default_provider() and os.environ.get("RECON_MODEL"):
        return os.environ["RECON_MODEL"].strip()
    return PROVIDERS[provider]["default_model"]


def api_key(provider: str):
    for env in PROVIDERS[provider]["key_env"]:
        if os.environ.get(env):
            return os.environ[env]
    return None


def is_configured(provider: str) -> bool:
    """True if the provider can be tried: it has a key, or (Ollama) needs none."""
    return provider == "ollama" or bool(api_key(provider))


def label(provider: str, model: str) -> str:
    return f"{PROVIDERS[provider]['label']}: {model}"
