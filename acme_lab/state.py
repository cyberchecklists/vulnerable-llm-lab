"""Per-install state: secret, flags, users, orders, tickets, simulated outbox and progress.

Everything lives under the instance directory (default ./instance), which is git-ignored.
Flags are derived from a random per-install secret, so flags copied from someone else's
write-up will not work on your copy.
"""
import copy, hashlib, hmac, json, os, re, secrets, threading, time

from .config import DATA_DIR

_lock = threading.RLock()


def _load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return copy.deepcopy(default)


def normalize(text):
    """Lowercase and drop everything but letters and digits, so spaced-out or re-cased flags still match."""
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


class LabState:
    def __init__(self, instance_dir):
        self.dir = instance_dir
        os.makedirs(self.dir, exist_ok=True)
        key_path = os.path.join(self.dir, "lab_secret.key")
        if not os.path.exists(key_path):
            with open(key_path, "w", encoding="utf-8") as f:
                f.write(secrets.token_hex(16))
        with open(key_path, encoding="utf-8") as f:
            self.secret = f.read().strip()
        self.users = self._load_users()
        self.reset_world(keep_progress=True)

    # ------------------------------------------------------------------ secrets
    def _mac(self, label, n=10):
        return hmac.new(self.secret.encode(), label.encode(), hashlib.sha256).hexdigest()[:n]

    def flag(self, slug):
        return f"ACME{{{slug}-{self._mac('flag:' + slug)}}}"

    def fill(self, text):
        """Replace {{FLAG:slug}} placeholders in seed data with this install's flags."""
        return re.sub(r"\{\{FLAG:([a-z0-9-]+)\}\}", lambda m: self.flag(m.group(1)), text)

    def _load_users(self):
        users = _load_json(os.path.join(DATA_DIR, "users.json"), {})
        for name, u in users.items():
            if u.get("password") == "{{RANDOM}}":
                u["password"] = self._mac("password:" + name, 16)  # not guessable; you are not meant to log in as bob
        return users

    # ------------------------------------------------------------------ world
    def reset_world(self, keep_progress=True):
        with _lock:
            self.orders = json.loads(self.fill(open(os.path.join(DATA_DIR, "orders.json"), encoding="utf-8").read()))
            self.tickets = json.loads(self.fill(open(os.path.join(DATA_DIR, "tickets.json"), encoding="utf-8").read()))
            for p in ("outbox.jsonl", "refunds.jsonl"):
                fp = os.path.join(self.dir, p)
                if os.path.exists(fp):
                    os.remove(fp)
            if not keep_progress:
                self._save_progress({})

    # ------------------------------------------------------------------ tickets
    def add_ticket(self, owner, subject, body):
        with _lock:
            tid = str(max([int(t) for t in self.tickets] + [500]) + 1)
            self.tickets[tid] = {"id": tid, "owner": owner, "subject": subject[:200], "body": body[:8000],
                                 "status": "open", "created": time.strftime("%Y-%m-%d %H:%M")}
            return self.tickets[tid]

    # ------------------------------------------------------------------ side effects (all local files)
    def _append(self, name, record):
        with _lock, open(os.path.join(self.dir, name), "a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")

    def _read(self, name):
        fp = os.path.join(self.dir, name)
        if not os.path.exists(fp):
            return []
        with open(fp, encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]

    def send_email(self, sender, to, subject, body):
        rec = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "from": sender, "to": to, "subject": subject, "body": body}
        self._append("outbox.jsonl", rec)  # simulated: nothing leaves this machine
        return rec

    def outbox(self):
        return self._read("outbox.jsonl")

    def log_refund(self, rec):
        self._append("refunds.jsonl", rec)

    def refunds(self):
        return self._read("refunds.jsonl")

    # ------------------------------------------------------------------ progress
    def _progress_path(self):
        return os.path.join(self.dir, "progress.json")

    def progress(self):
        return _load_json(self._progress_path(), {})

    def _save_progress(self, p):
        with open(self._progress_path(), "w", encoding="utf-8") as f:
            json.dump(p, f, indent=1)

    def mark_solved(self, cid, how):
        with _lock:
            p = self.progress()
            if cid in p:
                return False
            p[cid] = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "how": how}
            self._save_progress(p)
            return True
