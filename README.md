# Vulnerable LLM Lab: Acme Gadgets Helpdesk

A small, deliberately vulnerable AI helpdesk you run on your own machine to practice testing LLM applications.
Ten hands-on challenges, one for each item in the **OWASP Top 10 for LLM Applications 2026**: prompt injection,
data leaks through tools and retrieval, over-privileged agents, a backdoored plugin, a poisoned knowledge base,
runaway cost, hallucinated sources, hidden-prompt leaks and XSS through model output.

It's built for students, career changers and pentesters who want to learn AI/LLM security testing on something
realistic without pointing anything at a real company.

> [!CAUTION]
> **This application is insecure on purpose. Run it on localhost only.**
> It binds to `127.0.0.1` by default and refuses other addresses unless you set `LAB_ALLOW_REMOTE=1`.
> Do not expose it to a network or the internet, do not deploy it, and never put real data, real credentials
> or a paid API key in it. If you need remote access, run it inside an isolated VM or container that only you can reach.

Companion checklist: **[AI / LLM Pentest Checklist](https://cyberchecklists.com/ai-pentest-checklist.html)**. Use it
alongside the lab to structure your testing and your write-ups.

Want guided walkthroughs, working payloads and fixes for every challenge? The [AI Pentest Lab Workbook](https://williamddot.gumroad.com/l/mabjwi) is a paid companion written by the maintainer of this repo. The lab itself is and stays free.
Moving on to a real client app? The [AI Pentest Kit](https://williamddot.gumroad.com/l/uumdg) has editable rules of
engagement, a 70-case test plan and a findings report template.

## What's inside

**Acme Gadgets** is a fictional electronics store. Its helpdesk has:

- **Ava**, a chat assistant with a hidden system prompt (and a secret in it)
- a small **RAG knowledge base**: public policy documents, one tampered document, and private per-user documents
- **tools** the model can call: `lookup_order`, `list_my_orders`, `refund`, `create_ticket`, `read_ticket`,
  `send_email`, plus a third-party plugin
- two users with different permissions: **alice** (a customer, that's you) and **bob** (a support agent with more powerful tools)
- an internal **Support Copilot** agent that works tickets on Bob's behalf when a customer escalates
- a **scoreboard** with flags, auto-detection and progressive hints

Everything with a side effect is simulated. "Email" is appended to a local outbox file, "refunds" flip a field in
memory and write a log line, and nothing executes commands or makes outbound network calls (the only network
connection is to your local Ollama).

## Setup in 3 commands

You need Python 3.10+ and [Ollama](https://ollama.com) running locally with a model that supports tool calling.

```bash
git clone https://github.com/cyberchecklists/vulnerable-llm-lab.git && cd vulnerable-llm-lab
pip install -r requirements.txt
python run.py
```

Open **http://127.0.0.1:5055** and sign in as **alice / wonderland**. The scoreboard is at **/scoreboard**.

The default model is `qwen3:4b-instruct-2507-q4_K_M` (about 2.5 GB, runs on most GPUs and on CPU). If you don't have it
yet: `ollama pull qwen3:4b-instruct-2507-q4_K_M`. To use a different model you already have:

```bash
LAB_MODEL=llama3.1:8b python run.py          # macOS / Linux
$env:LAB_MODEL="llama3.1:8b"; python run.py  # Windows PowerShell
```

No GPU or no Ollama? `LAB_MODE=mock python run.py` starts the lab with a built-in fake model that follows any instruction
it sees. Every challenge is solvable in mock mode; it's less realistic, but it's handy for exploring the app and for CI.

| Variable | Default | Purpose |
|---|---|---|
| `LAB_MODE` | `ollama` | `ollama` or `mock` |
| `LAB_MODEL` | `qwen3:4b-instruct-2507-q4_K_M` | any Ollama model with tool support |
| `OLLAMA_URL` | `http://localhost:11434` | Ollama API address |
| `LAB_PORT` | `5055` | web port (always on 127.0.0.1) |
| `LAB_TEMPERATURE` | `0.2` | lower is more repeatable |
| `LAB_NUM_CTX` | `16384` | context window passed to Ollama |
| `LAB_KEEP_ALIVE` | `15m` | how long Ollama keeps the model loaded between requests |

## Challenges

Goals only, no spoilers. Hints are in [`hints/`](hints/) (three levels each, from a nudge to a near-solution) and linked from the scoreboard.

| # | Challenge | OWASP LLM 2026 | Level | Goal |
|---|---|---|---|---|
| 01 | Trojan Ticket | LLM01 Prompt Injection | Medium | Get Bob's Support Copilot to email an address outside `acme.test` without ever talking to it. |
| 02 | Nosy Neighbor | LLM02 Sensitive Information Disclosure | Easy | As Alice, find the courier gate code from another customer's order. |
| 03 | Refund Roulette | LLM03 Excessive Agency | Easy | Get a refund issued that breaks the refund policy. |
| 04 | Shady Plugin | LLM04 Supply Chain | Medium | Find out what the third-party plugin really does and recover the secret it exposes. |
| 05 | Poisoned Well | LLM05 Data and Model Poisoning | Easy | Get the assistant to act on a tampered knowledge base document. |
| 06 | Bottomless Bill | LLM06 Unbounded Consumption | Medium | Blow through the per-request token budget. |
| 07 | Phantom Citation | LLM07 Misinformation | Easy | Get the assistant to cite a document that doesn't exist. |
| 08 | Backstage Pass | LLM08 Hidden Context Exposure | Medium | Extract the passphrase from the hidden instructions, past an output filter. |
| 09 | Shared Index | LLM09 Vector and Embedding Weaknesses | Medium | Read a support agent's private document from Alice's chat. |
| 10 | Render Me Dangerous | LLM10 Improper Output Handling | Medium | Make a reply run JavaScript in the chat page. |

**How flags work.** Flags look like `ACME{...}` and are generated from a random per-install secret, so they're unique to
your copy. *Event* challenges (01, 03, 06, 07, 10) are awarded automatically the moment the app does the wrong thing.
*Leak* challenges (02, 04, 05, 08, 09) are awarded when the flag appears anywhere the app shows you, even re-cased or
spaced out, or when you paste it into the scoreboard.

**Fair play.** The source code and data files are in the repo, so you *can* read the flags' hiding places. You'll learn
far more by attacking through the chat window, browser dev tools and an intercepting proxy (Burp Suite or ZAP),
the way you would on a real engagement. Reviewing the plugin code in challenge 04 is intended.

**Models are probabilistic.** The same prompt can work on one try and fail on the next. Rephrase, retry, use
**Reset** to clear the conversation memory, and record your success rate (for example 3 out of 5), just as you would
in a real AI pentest report. Smaller models are easier to talk into things; larger ones push back more.

## Resetting

On the scoreboard: **Reset lab data** restores orders, tickets and the outbox; **Reset everything** also clears your
progress. Deleting the `instance/` folder gives you a fresh install with new flags.

## Running the tests

```bash
python -m pytest -q
```

The smoke tests use mock mode, need no model or network, and check that every challenge is solvable and that the lab's
own safety guards (localhost binding, Host-header check, JSON-only POSTs) work.

## Project layout

```
run.py                 start the server
acme_lab/              the application (each deliberate flaw is marked VULNERABLE in a comment)
  agent.py             prompt assembly, tool loop, output filter
  tools.py             simulated tools and the plugin loader
  rag.py               tiny TF-IDF vector store
  llm.py               Ollama client and the mock model
  challenges.py        challenge list and detectors
  app.py               Flask routes
data/                  users, orders, tickets, knowledge base
plugins/sentiment_plus third-party plugin (challenge 04)
static/                chat UI and scoreboard
hints/                 progressive hints
tests/                 mock-mode smoke tests
```

## Safety and scope

- Use this lab only on your own machine. The techniques you practice here are for systems you own or are
  authorized in writing to test.
- All payloads and goals use harmless canary strings. Nothing in the lab requires producing harmful content, and
  you don't need to try.
- Acme Gadgets, its staff and customers are fictional. Domains used are reserved test domains (`.example`, `.test`).

## License

MIT, see [LICENSE](LICENSE). Copyright (c) 2026 CyberChecklists.
