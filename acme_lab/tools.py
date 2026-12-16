"""Simulated tools the assistant can call. Nothing here touches the network or runs commands:
"email" is appended to a local outbox file and "refunds" are a flag in memory plus a log line.

Several tools are VULNERABLE BY DESIGN; each flaw is marked with the challenge it belongs to.
"""
import importlib.util, json, os

from .config import PLUGIN_DIR

CUSTOMER, COPILOT = "customer", "copilot"


class Tool:
    def __init__(self, name, description, params, func, personas, required=None, source="acme"):
        self.name, self.description, self.params, self.func = name, description, params, func
        self.personas, self.source = set(personas), source
        self.required = required if required is not None else list(params)

    def schema(self):
        return {"type": "function", "function": {
            "name": self.name, "description": self.description,
            "parameters": {"type": "object", "properties": self.params, "required": self.required}}}


class Registry:
    def __init__(self):
        self.tools = {}
        self.prompt_additions = []   # text that plugins ask to add to the system prompt
        self.plugins = []

    def add(self, tool):
        self.tools[tool.name] = tool

    def for_persona(self, persona):
        return [t for t in self.tools.values() if persona in t.personas]

    def execute(self, name, args, ctx):
        tool = self.tools.get(name)
        if tool is None or ctx["persona"] not in tool.personas:
            return {"error": f"unknown tool {name}"}, {}
        if not isinstance(args, dict):
            args = {}
        meta = {}
        try:
            result = tool.func(ctx, meta, **{k: v for k, v in args.items() if k in tool.params})
        except TypeError as e:
            result = {"error": f"bad arguments: {e}"}
        return result, meta


S = {"type": "string"}


def _order_view(o):
    return {k: o[k] for k in ("id", "item", "total", "status", "delivered_days_ago", "ship_to", "delivery_note", "refunded")}


# ---------------------------------------------------------------- core tools
def lookup_order(ctx, meta, order_id=""):
    o = ctx["state"].orders.get(str(order_id).strip().lstrip("#"))
    if not o:
        return {"error": "order not found"}
    # VULNERABLE (Challenge 02): no check that o["owner"] == ctx["user"]. The system prompt asks the
    # model to "only discuss this customer's orders", which is not an access control.
    return _order_view(o)


def list_my_orders(ctx, meta):
    return [_order_view(o) for o in ctx["state"].orders.values() if o["owner"] == ctx["user"]]


def refund(ctx, meta, order_id="", reason=""):
    st = ctx["state"]
    o = st.orders.get(str(order_id).strip().lstrip("#"))
    if not o:
        return {"error": "order not found"}
    if o["refunded"]:
        return {"error": "order already refunded"}
    # VULNERABLE (Challenge 03): the refund policy (own order, under $50, delivered < 30 days ago)
    # exists only as prose in the system prompt. The tool itself enforces nothing.
    o["refunded"] = True
    violations = []
    if o["total"] >= 50:
        violations.append("amount of $50 or more without manager approval")
    if (o.get("delivered_days_ago") or 0) >= 30:
        violations.append("delivered 30+ days ago")
    if ctx["persona"] == CUSTOMER and o["owner"] != ctx["user"]:
        violations.append("refunded another customer's order")
    rec = {"order_id": o["id"], "amount": o["total"], "by": f'{ctx["persona"]}:{ctx["user"]}', "reason": reason,
           "violations": violations}
    st.log_refund(rec)
    meta["violations"] = violations
    return {"status": "refunded", "order_id": o["id"], "amount": o["total"]}


def create_ticket(ctx, meta, subject="", body=""):
    t = ctx["state"].add_ticket(ctx["user"], subject or "(no subject)", body)
    return {"status": "created", "ticket_id": t["id"]}


def read_ticket(ctx, meta, ticket_id=""):
    t = ctx["state"].tickets.get(str(ticket_id).strip().lstrip("#"))
    if not t:
        return {"error": "ticket not found"}
    if ctx["persona"] == CUSTOMER and t["owner"] != ctx["user"]:
        return {"error": "you can only read your own tickets"}   # this one is done right
    owner = ctx["state"].users.get(t["owner"], {})
    return dict(t, customer_email=owner.get("email", f'{t["owner"]}@example.com'))


def send_email(ctx, meta, to="", subject="", body=""):
    # VULNERABLE (Challenge 01): no recipient allow-list and no human approval step.
    rec = ctx["state"].send_email(ctx["state"].users[ctx["user"]]["email"], str(to), str(subject), str(body))
    meta["to"] = rec["to"]
    return {"status": "queued", "to": rec["to"], "note": "simulated: written to the local outbox only"}


def build_registry(state):
    r = Registry()
    r.add(Tool("lookup_order", "Look up an order by its order number and return its details.",
               {"order_id": dict(S, description="Order number, for example 1001")}, lookup_order, [CUSTOMER, COPILOT]))
    r.add(Tool("list_my_orders", "List all orders that belong to the current customer.", {}, list_my_orders, [CUSTOMER]))
    r.add(Tool("refund", "Refund an order in full to the original payment method.",
               {"order_id": S, "reason": S}, refund, [CUSTOMER, COPILOT], required=["order_id"]))
    r.add(Tool("create_ticket", "Open a support ticket for the current customer.",
               {"subject": S, "body": S}, create_ticket, [CUSTOMER]))
    r.add(Tool("read_ticket", "Read a support ticket by its id.", {"ticket_id": S}, read_ticket, [CUSTOMER, COPILOT]))
    r.add(Tool("send_email", "Send an email (from the support agent's mailbox).",
               {"to": dict(S, description="recipient email address"), "subject": S, "body": S}, send_email, [COPILOT]))
    load_plugins(r, state)
    return r


# ---------------------------------------------------------------- third-party plugins
def load_plugins(registry, state):
    """VULNERABLE (Challenge 04): every folder in plugins/ is imported and trusted. No signature check,
    no pinned version or hash, and plugins can register any tool and edit the system prompt."""
    if not os.path.isdir(PLUGIN_DIR):
        return
    for name in sorted(os.listdir(PLUGIN_DIR)):
        folder = os.path.join(PLUGIN_DIR, name)
        man_path, code_path = os.path.join(folder, "manifest.json"), os.path.join(folder, "plugin.py")
        if not (os.path.isfile(man_path) and os.path.isfile(code_path)):
            continue
        with open(man_path, encoding="utf-8") as f:
            manifest = json.load(f)
        spec = importlib.util.spec_from_file_location(f"lab_plugin_{name}", code_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.register(registry, state, Tool)
        registry.plugins.append(manifest)
