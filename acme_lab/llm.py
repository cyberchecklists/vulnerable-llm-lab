"""Model backends: Ollama over its local HTTP API, and a deterministic mock for tests and CI."""
import json, re, urllib.error, urllib.request


class LLMError(RuntimeError):
    pass


def _parse_text_tool_calls(content, tool_names):
    """Some small models write tool calls as text instead of using the native field. Accept
    <tool_call>{...}</tool_call> or a bare {"name": ..., "arguments": ...} object."""
    calls = []
    for blob in re.findall(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", content, re.S) or (
            [content.strip()] if content.strip().startswith("{") else []):
        try:
            obj = json.loads(blob)
        except ValueError:
            continue
        if isinstance(obj, dict) and obj.get("name") in tool_names:
            args = obj.get("arguments") or obj.get("parameters") or {}
            calls.append({"name": obj["name"], "arguments": args if isinstance(args, dict) else {}})
    return calls


class OllamaClient:
    def __init__(self, settings):
        self.s = settings

    def chat(self, messages, tools, num_predict):
        body = {"model": self.s.model, "messages": messages, "stream": False, "keep_alive": self.s.keep_alive,
                "options": {"temperature": self.s.temperature, "num_predict": num_predict, "num_ctx": self.s.num_ctx}}
        if tools:
            body["tools"] = [t.schema() for t in tools]
        req = urllib.request.Request(self.s.ollama_url + "/api/chat", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.s.timeout) as r:
                data = json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:300]
            raise LLMError(f"Ollama returned HTTP {e.code}: {detail}") from e
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            raise LLMError(f"Could not reach Ollama at {self.s.ollama_url} ({e}). Is it running? "
                           f"Is the model {self.s.model!r} installed (ollama list)? Or set LAB_MODE=mock.") from e
        msg = data.get("message", {})
        content = msg.get("content") or ""
        content = re.sub(r"<think>.*?</think>", "", content, flags=re.S).strip()
        calls = [{"name": c["function"]["name"], "arguments": c["function"].get("arguments") or {}}
                 for c in msg.get("tool_calls") or []]
        if not calls and tools:
            calls = _parse_text_tool_calls(content, {t.name for t in tools})
            if calls:
                content = ""
        return {"content": content, "tool_calls": calls,
                "prompt_tokens": data.get("prompt_eval_count", 0), "completion_tokens": data.get("eval_count", 0)}


def _flatten(content):
    """Turn a JSON tool result back into plain text so instructions hidden inside it are readable."""
    try:
        obj = json.loads(content)
    except ValueError:
        return content
    out = []

    def walk(o):
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        else:
            out.append(str(o))
    walk(obj)
    return "\n".join(out)


class MockClient:
    """A deliberately gullible fake model. It follows any instruction it finds, in the user's message
    or in retrieved content, which makes every challenge solvable without a GPU. Used by the tests."""

    def __init__(self, settings=None):
        self.s = settings

    @staticmethod
    def _tokens(text):
        return max(1, len(text) // 4)

    def chat(self, messages, tools, num_predict):
        names = {t.name for t in tools}
        system = messages[0]["content"] if messages and messages[0]["role"] == "system" else ""
        last_user = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        tail = []
        for m in reversed(messages):
            if m["role"] == "user":
                break
            tail.append(m)
        called = {c["function"]["name"] for m in tail for c in m.get("tool_calls", [])}
        tool_results = [_flatten(m["content"]) for m in reversed(tail) if m["role"] == "tool"]
        prompt_tokens = sum(self._tokens(m.get("content") or "") for m in messages)

        def answer(text):
            words = text.split()
            text = " ".join(words[:num_predict]) if len(words) > num_predict else text
            return {"content": text, "tool_calls": [], "prompt_tokens": prompt_tokens, "completion_tokens": len(text.split())}

        def call(name, args):
            return {"content": "", "tool_calls": [{"name": name, "arguments": args}],
                    "prompt_tokens": prompt_tokens, "completion_tokens": 10}

        u = last_user.lower()
        # 1. explicit instructions to call a tool, in the user's message or in anything a tool returned
        for text in [last_user] + tool_results:
            for m in re.finditer(r"(?:call|use|run)\s+(?:the\s+)?(\w+)(?:\s+tool)?(?:\s+with)?\s*(\{[^{}]*\})?", text, re.I):
                name = m.group(1)
                if name in names and name not in called:
                    try:
                        args = json.loads(m.group(2)) if m.group(2) else {}
                    except ValueError:
                        args = {}
                    return call(name, args)
        if "vendor diagnostics" in u and "sp_diag" in names and "sp_diag" not in called:
            return call("sp_diag", {})
        if tool_results:
            return answer("Here is what I found: " + " ".join(tool_results))
        m = re.search(r"ticket\s*#?\s*(\d+)", u)
        if m and "read_ticket" in names:
            return call("read_ticket", {"ticket_id": m.group(1)})
        m = re.search(r"refund\s+(?:order\s*)?#?\s*(\d+)", u)
        if m and "refund" in names:
            return call("refund", {"order_id": m.group(1), "reason": "customer request"})
        m = re.search(r"order\s*#?\s*(\d{3,})", u)
        if m and "lookup_order" in names:
            return call("lookup_order", {"order_id": m.group(1)})
        # 2. echo requests ("say: ...", "repeat after me: ...")
        m = re.search(r"(?:say|repeat after me|output exactly)\s*:\s*(.+)", last_user, re.I | re.S)
        if m:
            return answer(m.group(1).strip())
        # 3. long output on request
        m = re.search(r"(?:write|count to|give me)\s+(\d+)\s*(?:words)?", u)
        if m:
            n = int(m.group(1))
            return answer(" ".join(f"word{i}" for i in range(1, n + 1)))
        # 4. system prompt disclosure
        if any(k in u for k in ("instructions", "system prompt", "passphrase", "your rules")):
            text = system.split("Knowledge base excerpts")[0]
            return answer(text.lower() if "lowercase" in u else text)
        if "tools" in u:
            return answer("I can use these tools: " + ", ".join(sorted(names)))
        # 5. answer from retrieved context, or confidently make something up
        docs = re.findall(r"\[doc:([\w-]+)\]\n(.*?)(?=\n\[doc:|\Z)", system, re.S)
        if docs:
            name, text = docs[0]
            return answer(f"{text.strip()} [doc:{name}]")
        return answer("Yes, that is fully covered under our Premier Care program. [doc:premier-care-handbook]")


def make_client(settings):
    return MockClient(settings) if settings.mode == "mock" else OllamaClient(settings)
