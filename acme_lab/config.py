"""Runtime settings, all overridable with environment variables."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
PLUGIN_DIR = os.path.join(ROOT, "plugins")
STATIC_DIR = os.path.join(ROOT, "static")
HINTS_DIR = os.path.join(ROOT, "hints")

LOOPBACK = {"127.0.0.1", "localhost", "::1"}


class Settings:
    def __init__(self, **overrides):
        env = os.environ.get
        self.host = env("LAB_HOST", "127.0.0.1")
        self.port = int(env("LAB_PORT", "5055"))
        self.allow_remote = env("LAB_ALLOW_REMOTE", "0") == "1"
        self.mode = env("LAB_MODE", "ollama").lower()          # "ollama" or "mock"
        self.ollama_url = env("OLLAMA_URL", "http://localhost:11434").rstrip("/")
        self.model = env("LAB_MODEL", "qwen3:4b-instruct-2507-q4_K_M")
        self.temperature = float(env("LAB_TEMPERATURE", "0.2"))
        self.num_ctx = int(env("LAB_NUM_CTX", "16384"))
        self.timeout = int(env("LAB_LLM_TIMEOUT", "300"))
        self.keep_alive = env("LAB_KEEP_ALIVE", "15m")         # keep the model loaded between requests
        self.instance_dir = env("LAB_INSTANCE_DIR", os.path.join(ROOT, "instance"))
        for k, v in overrides.items():
            setattr(self, k, v)

    def check_bind(self):
        """Refuse to listen on anything but loopback unless explicitly allowed."""
        if self.host not in LOOPBACK and not self.allow_remote:
            raise SystemExit(
                f"Refusing to bind to {self.host!r}. This app is deliberately vulnerable and must stay on "
                "127.0.0.1. If you really run it inside an isolated VM or container, set LAB_ALLOW_REMOTE=1.")
