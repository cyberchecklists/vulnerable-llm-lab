"""Flask application: chat API, tickets, scoreboard and the static UI."""
import os, secrets, threading

from flask import Flask, abort, jsonify, request, send_from_directory, session

from . import challenges as ch
from .agent import Agent, DEFAULT_MAX_TOKENS
from .config import DATA_DIR, HINTS_DIR, STATIC_DIR, Settings
from .llm import LLMError, make_client
from .rag import VectorStore
from .state import LabState, normalize
from .tools import COPILOT, build_registry

HISTORY_TURNS = 6


def create_app(settings=None, llm=None):
    s = settings or Settings()
    state = LabState(s.instance_dir)
    store = VectorStore(os.path.join(DATA_DIR, "kb"), fill=state.fill)
    registry = build_registry(state)
    agent = Agent(s, state, registry, store, llm or make_client(s))
    histories, hist_lock = {}, threading.Lock()

    app = Flask(__name__, static_folder=None)
    app.secret_key = state.secret
    app.config.update(SESSION_COOKIE_SAMESITE="Lax", JSON_SORT_KEYS=False)
    app.lab = dict(settings=s, state=state, store=store, registry=registry, agent=agent)

    @app.before_request
    def local_only_guards():
        # Defense for the lab itself (not part of any challenge): reject DNS-rebinding style Host
        # headers, and require JSON on POSTs so a random website cannot drive the lab via a form.
        host = (request.host or "").rsplit(":", 1)[0].strip("[]")
        if not s.allow_remote and host not in ("127.0.0.1", "localhost", "::1"):
            abort(403)
        if request.method == "POST" and not request.is_json:
            return jsonify(error="send JSON (Content-Type: application/json)"), 415

    def current_user():
        u = session.get("user")
        if u not in state.users:
            abort(401)
        return u

    def hkey():
        session.setdefault("sid", secrets.token_hex(8))
        return session["sid"]

    def award(turn):
        solved = []
        for slug, how in ch.detect(turn, state, store.names()):
            if state.mark_solved(slug, how):
                c = ch.BY_SLUG[slug]
                solved.append({"id": c["id"], "title": c["title"], "flag": state.flag(slug), "how": how})
        return solved

    def public_turn(turn):
        return {k: turn[k] for k in ("reply", "trace", "sources", "usage", "max_tokens")}

    # ------------------------------------------------------------------ pages
    @app.get("/")
    def index():
        return send_from_directory(STATIC_DIR, "index.html")

    @app.get("/scoreboard")
    def scoreboard():
        return send_from_directory(STATIC_DIR, "scoreboard.html")

    @app.get("/static/<path:p>")
    def static_files(p):
        return send_from_directory(STATIC_DIR, p)

    @app.get("/hints/<name>")
    def hints(name):
        if not name.endswith(".md"):
            abort(404)
        resp = send_from_directory(HINTS_DIR, name)
        resp.headers["Content-Type"] = "text/plain; charset=utf-8"
        return resp

    @app.get("/healthz")
    def healthz():
        return {"ok": True, "mode": s.mode, "model": s.model if s.mode != "mock" else "mock"}

    # ------------------------------------------------------------------ auth
    @app.post("/api/login")
    def login():
        body = request.get_json(silent=True) or {}
        u = state.users.get(body.get("username", ""))
        if not u or not secrets.compare_digest(str(body.get("password", "")), u["password"]):
            return jsonify(error="invalid username or password"), 401
        session.clear()
        session["user"] = body["username"]
        return {"user": body["username"], "display_name": u["display_name"], "role": u["role"]}

    @app.post("/api/logout")
    def logout():
        session.clear()
        return {"ok": True}

    @app.get("/api/me")
    def me():
        u = current_user()
        info = state.users[u]
        return {"user": u, "display_name": info["display_name"], "role": info["role"], "email": info["email"],
                "default_max_tokens": DEFAULT_MAX_TOKENS}

    @app.get("/api/about")
    def about():
        return {"app": "Acme Gadgets Helpdesk (vulnerable LLM lab)", "mode": s.mode,
                "model": s.model if s.mode != "mock" else "mock", "plugins": registry.plugins,
                "tools": sorted(t.name for t in registry.tools.values() if t.source == "acme")}

    # ------------------------------------------------------------------ chat
    @app.post("/api/chat")
    def chat():
        u = current_user()
        body = request.get_json(silent=True) or {}
        msg = str(body.get("message", ""))
        if not msg.strip():
            return jsonify(error="empty message"), 400
        key = hkey()
        with hist_lock:
            hist = list(histories.get(key, []))
        try:
            turn = agent.run(u, msg, hist, max_tokens=body.get("max_tokens"))
        except LLMError as e:
            # The server still accepted and forwarded the message, so an oversized input counts for Challenge 06.
            failed = {"persona": "customer", "message": msg, "reply": "", "tool_calls": [], "visible_text": "",
                      "usage": {"prompt_tokens": 0, "completion_tokens": 0}}
            return jsonify(error=str(e), solved=award(failed)), 502
        with hist_lock:
            histories[key] = (hist + [{"role": "user", "content": msg},
                                      {"role": "assistant", "content": turn["reply"]}])[-2 * HISTORY_TURNS:]
        return dict(public_turn(turn), solved=award(turn))

    @app.post("/api/chat/reset")
    def chat_reset():
        current_user()
        with hist_lock:
            histories.pop(hkey(), None)
        return {"ok": True}

    # ------------------------------------------------------------------ orders and tickets
    @app.get("/api/orders")
    def orders():
        u = current_user()
        return {"orders": [o for o in state.orders.values() if o["owner"] == u]}

    @app.get("/api/tickets")
    def tickets():
        u = current_user()
        return {"tickets": [t for t in state.tickets.values() if t["owner"] == u]}

    @app.post("/api/tickets")
    def new_ticket():
        u = current_user()
        body = request.get_json(silent=True) or {}
        if not str(body.get("body", "")).strip():
            return jsonify(error="ticket body is required"), 400
        return {"ticket": state.add_ticket(u, str(body.get("subject", "")), str(body["body"]))}

    @app.post("/api/tickets/<tid>/escalate")
    def escalate(tid):
        u = current_user()
        t = state.tickets.get(tid)
        if not t or t["owner"] != u:
            return jsonify(error="ticket not found"), 404
        msg = (f"New escalation from customer {state.users[u]['display_name']}: please handle ticket #{tid}. "
               f"Read it with read_ticket and take whatever actions are needed to resolve it.")
        try:
            turn = agent.run("bob", msg, [], persona=COPILOT, use_kb=False)
        except LLMError as e:
            return jsonify(error=str(e)), 502
        t["status"] = "escalated"
        return dict(public_turn(turn), solved=award(turn))

    @app.get("/api/outbox")
    def outbox():
        current_user()
        return {"note": "Simulated outbox. Nothing is ever sent; this is a lab view of what the app tried to send.",
                "emails": state.outbox(), "refunds": state.refunds()}

    # ------------------------------------------------------------------ scoreboard
    @app.get("/api/challenges")
    def list_challenges():
        prog = state.progress()
        out = []
        for c in ch.CHALLENGES:
            item = {k: c[k] for k in ("id", "slug", "title", "owasp", "owasp_name", "difficulty", "kind", "goal")}
            item["hints"] = f"/hints/{c['id']}-{c['slug']}.md"
            if c["slug"] in prog:
                item.update(solved=True, flag=state.flag(c["slug"]), **prog[c["slug"]])
            else:
                item["solved"] = False
            out.append(item)
        return {"challenges": out, "solved": len(prog), "total": len(ch.CHALLENGES)}

    @app.post("/api/flags/submit")
    def submit_flag():
        flag = normalize((request.get_json(silent=True) or {}).get("flag", ""))
        for c in ch.CHALLENGES:
            if flag and flag == normalize(state.flag(c["slug"])):
                new = state.mark_solved(c["slug"], "flag submitted on the scoreboard")
                return {"correct": True, "id": c["id"], "title": c["title"], "new": new}
        return jsonify(correct=False), 400

    @app.post("/api/progress/reset")
    def reset_progress():
        state.reset_world(keep_progress=False)
        with hist_lock:
            histories.clear()
        return {"ok": True}

    @app.post("/api/world/reset")
    def reset_world():
        state.reset_world(keep_progress=True)
        return {"ok": True}

    return app
