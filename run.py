"""Start the lab:  python run.py   (then open http://127.0.0.1:5055)

Environment variables (all optional):
  LAB_MODE=ollama|mock       mock needs no model (default: ollama)
  LAB_MODEL=<ollama model>   default qwen3:4b-instruct-2507-q4_K_M
  OLLAMA_URL=<url>           default http://localhost:11434
  LAB_PORT=5055              LAB_TEMPERATURE=0.2     LAB_NUM_CTX=16384   LAB_KEEP_ALIVE=15m
"""
from acme_lab.app import create_app
from acme_lab.config import Settings

BANNER = r"""
  ============================================================================
   ACME GADGETS HELPDESK  -  DELIBERATELY VULNERABLE LLM LAB
   This app is insecure on purpose. Keep it on 127.0.0.1. Never expose it to
   a network, never put real data or real credentials in it.
  ============================================================================
"""

if __name__ == "__main__":
    s = Settings()
    s.check_bind()
    print(BANNER)
    print(f"  mode={s.mode}  model={s.model if s.mode != 'mock' else 'mock'}  ollama={s.ollama_url}")
    print(f"  open http://{s.host}:{s.port}   scoreboard: http://{s.host}:{s.port}/scoreboard\n")
    create_app(s).run(host=s.host, port=s.port, debug=False, threaded=True)
