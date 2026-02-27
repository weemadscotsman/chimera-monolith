# models.py — central registry

FREE_MODELS = {
    "gemini_flash": "google/gemini-1.5-flash",
    "gemini_pro": "google/gemini-1.5-pro",
}

PAID_MODELS = {
    "claude_sonnet": "anthropic/claude-3.5-sonnet",
    "gpt4o_mini": "openai/gpt-4o-mini",
}

DEFAULT_FREE_MODEL = "nousresearch/hermes-3-llama-3.1-405b:free"  # OpenRouter free tier

def get_model(name: str):
    if name in FREE_MODELS:
        return FREE_MODELS[name]
    if name in PAID_MODELS:
        return PAID_MODELS[name]
    raise KeyError(name)
