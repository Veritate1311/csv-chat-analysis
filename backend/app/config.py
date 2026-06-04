import os
from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

if not ANTHROPIC_API_KEY and not OPENAI_API_KEY:
    raise RuntimeError("Set ANTHROPIC_API_KEY or OPENAI_API_KEY")

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", "15"))
SESSION_TTL_SECONDS = int(os.getenv("SESSION_TTL_SECONDS", "3600"))
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")

# Primary model. "claude-*" routes to Anthropic, "gpt-*" routes to OpenAI.
MODEL = os.getenv("MODEL", "claude-3-5-haiku-20241022")
# Fallback model used if the primary provider errors (e.g. no credit).
FALLBACK_MODEL = os.getenv("FALLBACK_MODEL", "gpt-4o-mini")
