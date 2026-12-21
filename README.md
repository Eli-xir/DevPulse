# DevPulse

**A multi-tool AI agent for developers.** DevPulse pulls the latest tech news through Tavily, explains concepts using Wikipedia, does safe calculations, checks date and time in any time zone, and manages your notes. It also tracks GitHub repo stats and trending projects.

**Live demo:** https://devpulse-eight-hazel.vercel.app

The agent is a plain Python tool-calling loop. It works with any OpenAI-compatible LLM API. By default that's Google Gemini (free tier), and Groq, OpenAI, OpenRouter and Ollama work too.

---

## Tools

| # | Tool | Function name | What it does |
|---|------|---------------|--------------|
| 1 | **Tavily Search** | `tavily_search` | Real-time web and news search. Returns titles, snippets and **source links**. |
| 2 | **Wikipedia** | `wikipedia_lookup` | Background knowledge: finds the best-matching article and returns its summary and URL. |
| 3 | **Calculator** | `calculator` | Multi-step math through an **AST whitelist evaluator**. `eval()` is never called (see [Calculator safety](#calculator-safety)). |
| 4 | **Date & Time** | `get_datetime` | Current date, time, weekday and UTC offset for any IANA time zone, plus `day_of_month` and `days_in_month`. |
| 5 | **Notes Manager** | `notes_manager` | `save`, `list`, `search` and `delete` notes, stored in a local JSON file. |
| 6 | **GitHub Pulse** *(custom)* | `github_pulse` | Developer-domain tool: `repo_stats` (stars, forks, issues, last push), `latest_release`, and `trending` (new repos gaining the most stars, filterable by topic and language). |

## How it works

```
 user ──► DevPulseAgent ──► LLM (with 6 tool schemas)
              ▲                    │
              │       tool_calls   ▼
              └── tool results ◄── call_tool(name, args)
                                     ├─ tavily_search
                                     ├─ wikipedia_lookup
                                     ├─ calculator
                                     ├─ get_datetime
                                     ├─ notes_manager
                                     └─ github_pulse
```

1. The user's message and the six tool schemas go to the LLM.
2. If the model asks for tools, the agent runs them and adds the JSON results to the conversation.
3. This repeats, with up to 10 rounds, until the model replies with a final answer.
4. Tool errors (no API key, rate limit, bad input) come back to the model as `{"error": ...}`. They never crash the agent, so it reports the problem and finishes the other parts of the request.

---

## Setup

### 1. Requirements

- Python **3.10+**
- API keys:
  - **LLM key**: a free Gemini key from [Google AI Studio](https://aistudio.google.com/apikey), or any OpenAI-compatible provider
  - **Tavily key**: free at [tavily.com](https://tavily.com)
  - **GitHub token** *(optional)*: raises the GitHub API limit from 60 to 5,000 requests/hour. A [fine-grained token](https://github.com/settings/tokens?type=beta) with no extra permissions is enough.

### 2. Install

```bash
git clone https://github.com/Eli-xir/DevPulse.git
cd DevPulse
python -m venv .venv
```

Activate the virtual environment:

```bash
# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate
```

Then install dependencies:

```bash
pip install -r requirements.txt
```

### 3. Configure

```bash
# Windows
copy .env.example .env
# macOS / Linux
cp .env.example .env
```

Open `.env` and fill in your keys:

```env
LLM_API_KEY=your-gemini-key
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
LLM_MODEL=gemini-2.5-flash
TAVILY_API_KEY=tvly-...
GITHUB_TOKEN=            # optional
DEVPULSE_TIMEZONE=Asia/Karachi
```

**Using another provider:** change three lines.

| Provider | `LLM_BASE_URL` | Example `LLM_MODEL` |
|----------|----------------|---------------------|
| Google Gemini *(default)* | `https://generativelanguage.googleapis.com/v1beta/openai/` | `gemini-2.5-flash` |
| Groq | `https://api.groq.com/openai/v1` | `llama-3.3-70b-versatile` |
| OpenAI | `https://api.openai.com/v1` | `gpt-4o-mini` |
| OpenRouter | `https://openrouter.ai/api/v1` | `openai/gpt-4o-mini` |
| Ollama (local) | `http://localhost:11434/v1` | `qwen2.5:7b` (any tool-calling model; set `LLM_API_KEY=ollama`) |

---

## Usage

**Interactive chat:**

```bash
python -m devpulse
```

Commands inside the chat: `/demo` runs the challenge scenario, `/reset` clears the conversation, `/quit` exits.

**One-shot question:**

```bash
python -m devpulse "What's trending on GitHub in AI agents this week?"
```

**Run the challenge scenario:**

```bash
python -m devpulse --demo
```

Add `--quiet` to hide the tool-call trace.

### Example prompts

- `What are the latest developments in WebAssembly? Cite sources.`
- `Explain the CAP theorem.`
- `What's (2^16 - 1) * 3 / sqrt(49)?`
- `What time is it in Tokyo and London right now?`
- `Show me stats and the latest release for vercel/next.js.`
- `Which new Python repos about LLMs gained the most stars in the last 14 days?`
- `Search my notes for "rust"`, then `delete note <id>`

---

## Challenge scenario

> *"Search for the latest news in my field, explain the main concept using Wikipedia, calculate how many days are left until the end of this month, and save a summary to my notes."*

DevPulse completes this in one conversation by chaining five tools:

| Step | Tool | Purpose |
|------|------|---------|
| 1 | `tavily_search` (topic `news`) | Latest developer / AI news, with source URLs |
| 2 | `wikipedia_lookup` | Explains the main concept from that news |
| 3 | `get_datetime` | Today's date, plus `day_of_month` and `days_in_month` |
| 4 | `calculator` | `days_in_month - day_of_month`, computed by the tool rather than by the LLM |
| 5 | `notes_manager` (`save`) | Saves the summary (with sources) and returns its note id |

Tool trace printed by `python -m devpulse --demo` (arguments vary by run):

```
  -> tavily_search({"query": "latest AI and software development news", "topic": "news"})  [ok]
  -> wikipedia_lookup({"query": "AI agent"})  [ok]
  -> get_datetime({"timezone": "Asia/Karachi"})  [ok]
  -> calculator({"expression": "31 - 21"})  [ok]
  -> notes_manager({"action": "save", "title": "Dev news digest", "content": "...", "tags": ["news"]})  [ok]
```

"Days left" counts the days after today. On 21 December that gives 31 − 21 = **10**.

---

## Deploy on Vercel

The repo is ready for Vercel as it is: `public/index.html` is the chat UI, `api/chat.py` runs the agent as a Python serverless function, and `api/health.py` reports which keys are configured (never their values).

1. Import the repo at [vercel.com/new](https://vercel.com/new). No framework or build command is needed.
2. In **Project → Settings → Environment Variables**, add `LLM_API_KEY`, `TAVILY_API_KEY` and, optionally, `LLM_BASE_URL`, `LLM_MODEL`, `DEVPULSE_TIMEZONE` and `GITHUB_TOKEN`.
3. Redeploy. The status dot in the top bar turns green when both keys are set.

**Persistent notes on Vercel:** serverless functions don't keep files between requests. Without extra setup, notes go to `/tmp`, which lasts only as long as one function instance (enough for the challenge scenario, where saving happens in one request). For permanent notes, add **Upstash Redis** from the Vercel Marketplace (Storage tab). It sets `KV_REST_API_URL` and `KV_REST_API_TOKEN`, and DevPulse switches to Redis automatically.

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/` | GET | Chat UI |
| `/api/chat` | POST | `{"message": "...", "history": [...]}` → `{"reply": "...", "tools": [...]}` |
| `/api/health` | GET | Agent name, tool list, configuration status |

---

## Calculator safety

The challenge requires a calculator *without unrestricted `eval()`*. DevPulse parses the expression with `ast.parse(..., mode="eval")` and walks the tree itself. Only these are allowed:

- number literals
- `+ - * / // % **` and unary `+ -`
- whitelisted functions: `sqrt log log10 log2 exp sin cos tan ceil floor round abs min max factorial`
- constants: `pi e tau`

Everything else is rejected before evaluation: names, attributes, strings, lambdas, comprehensions and calls to anything not on the list. `__import__('os').system(...)` returns an error instead of running. Extra guards cap expression length, exponent size and factorial input, so a request can't hang the process.

---

## Project structure

```
DevPulse/
├── api/
│   ├── chat.py             # Vercel function: POST /api/chat
│   └── health.py           # Vercel function: GET /api/health
├── public/index.html       # web chat UI
├── vercel.json
├── devpulse/
│   ├── agent.py            # tool-calling loop and system prompt
│   ├── cli.py              # interactive / one-shot / --demo CLI
│   └── tools/
│       ├── __init__.py     # registry + call_tool() (never raises)
│       ├── tavily_search.py
│       ├── wikipedia.py
│       ├── calculator.py   # AST evaluator, no eval()
│       ├── datetime_tool.py
│       ├── notes.py        # notes store (JSON file or Upstash Redis)
│       └── github_pulse.py # custom tool
├── tests/                  # offline tests, no API keys needed
├── data/                   # notes.json is created here (git-ignored)
├── .env.example
└── requirements.txt
```

## Tests

```bash
pip install pytest
python -m pytest -q
```

The tests run offline. They cover the calculator (including code-injection attempts), time zones and month lengths (leap years too), the full notes lifecycle, and the challenge scenario run end to end through the agent loop with a scripted LLM. That last test checks the tool order and that the calculator's result reaches the model.

## License

MIT. See [LICENSE](LICENSE).
