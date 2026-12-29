import asyncio
import json
import logging
import os
import threading
from flask import Flask, request, jsonify
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from ollama import Client

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("pr-agent")

MODEL_NAME = os.getenv("OLLAMA_MODEL", "qwen3-coder:30b")
NUM_CTX = 8192
OLLAMA_HOST = os.getenv(
    "OLLAMA_HOST",
    "http://localhost:11434",
)
GITHUB_MCP_URL = os.getenv("GITHUB_MCP_URL", "https://api.githubcopilot.com/mcp/")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", ".env.token")

PR_REVIEW_READ_TOOLS = frozenset({
    "pull_request_read",
    "get_file_contents",
})

PR_REVIEW_WRITE_TOOLS = frozenset({
    "pull_request_review_write",
    # "add_reply_to_pull_request_comment",  # enable only if replying to threads
})

class GitHubMCPBridge:
    """Runs an MCP ClientSession on a background event loop so sync Flask can call it."""

    def __init__(self, url: str, token: str):
        self.url = url
        self.token = token
        self._loop = asyncio.new_event_loop()
        self._ready = threading.Event()
        self._stop = asyncio.Event()
        self._session: ClientSession | None = None
        self._error: Exception | None = None
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        log.info("Starting GitHub MCP bridge to %s", url)
        self._thread.start()

        ok = self._ready.wait(timeout=15)
        if self._error:
            raise RuntimeError(f"MCP init failed: {self._error}") from self._error
        if not ok or not self._session:
            raise RuntimeError("MCP init timed out after 15s (check token, network, or MCP URL)")
        log.info("GitHub MCP session ready")

    @staticmethod
    def _format_exc(exc: BaseException) -> str:
        if hasattr(exc, "exceptions"):  # Python 3.11+ ExceptionGroup / BaseExceptionGroup
            return " | ".join(GitHubMCPBridge._format_exc(e) for e in exc.exceptions)
        detail = str(exc).strip()
        return f"{type(exc).__name__}: {detail}" if detail else repr(exc)

    def _run_loop(self):
        asyncio.set_event_loop(self._loop)
        try:
            self._loop.run_until_complete(self._worker())
        except Exception as exc:
            self._error = RuntimeError(self._format_exc(exc))
            self._ready.set()

    async def _worker(self):
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        async with httpx.AsyncClient(headers=headers, timeout=30.0) as http_client:
            async with streamable_http_client(self.url, http_client=http_client) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    self._session = session
                    self._ready.set()
                    await self._stop.wait()

    def _call(self, coro):
        if not self._session:
            raise RuntimeError("MCP session is not initialized")
        return asyncio.run_coroutine_threadsafe(coro, self._loop).result(timeout=60)


    def ollama_tools(self, read_only: bool = False) -> list[dict]:
        resp = self._call(self._session.list_tools())
        allowed = PR_REVIEW_READ_TOOLS | (set() if read_only else PR_REVIEW_WRITE_TOOLS)

        tools = []
        for t in resp.tools:
            name = getattr(t, "name", None) or (t.get("name") if isinstance(t, dict) else "")
            if name not in allowed:
                continue

            desc = getattr(t, "description", None)
            if desc is None and isinstance(t, dict):
                desc = t.get("description", "")

            schema = getattr(t, "input_schema", None)
            if schema is None:
                schema = getattr(t, "inputSchema", None)
            if schema is None and isinstance(t, dict):
                schema = t.get("input_schema") or t.get("inputSchema")
            if hasattr(schema, "model_dump"):
                schema = schema.model_dump()

            # Trim verbose MCP server hints if your local model still misbehaves
            parameters = schema or {"type": "object", "properties": {}}

            tools.append({
                "type": "function",
                "function": {
                    "name": name,
                    "description": (desc or "").split("\n\n")[0].strip(),
                    "parameters": parameters,
                },
            })

        # Optional: deterministic ordering so the model sees read -> review
        order = {"pull_request_read": 0, "get_file_contents": 1, "pull_request_review_write": 2}
        tools.sort(key=lambda item: order.get(item["function"]["name"], 99))

        print(f"Loaded {len(tools)} MCP tools from GitHub MCP bridge: {[x['function']['name'] for x in tools]}")
        return tools[:24]

    def call_tool(self, name: str, arguments: dict) -> str:
        res = self._call(self._session.call_tool(name, arguments))
        chunks = [
            getattr(item, "text", None) or json.dumps(item.model_dump(), default=str)
            for item in res.content
        ]
        return "\n".join(chunks)


class OllamaChat:
    def __init__(
        self,
        model,
        system_instruction,
        mcp_bridge: GitHubMCPBridge | None = None,
        host="http://127.0.0.1:11434",
        temperature=0.2,
        num_ctx=8192,
        max_steps=8,
        max_repeats=2,
        timeout=180,
    ):
        self.model = model
        self.mcp = mcp_bridge
        self.ollama_tools = mcp_bridge.ollama_tools() if mcp_bridge else []
        self.options = {"temperature": temperature, "num_ctx": num_ctx}
        self.max_steps = max_steps
        self.max_repeats = max_repeats
        self.client = Client(host=host, timeout=timeout)
        self.messages = [{"role": "system", "content": system_instruction}]

    def send_message(self, user_input: str) -> str:
        self.messages.append({"role": "user", "content": user_input})
        seen_calls: dict[str, int] = {}

        for _ in range(self.max_steps):
            resp = self.client.chat(
                model=self.model,
                messages=self.messages,
                tools=self.ollama_tools or None,
                options=self.options,
                stream=False,
            )
            msg = getattr(resp, "message", None) or resp["message"]
            content = getattr(msg, "content", None) if not isinstance(msg, dict) else msg.get("content", "")
            tool_calls = (getattr(msg, "tool_calls", None) if not isinstance(msg, dict) else msg.get("tool_calls")) or []

            if not tool_calls or not self.mcp:
                reply = content or ""
                self.messages.append({"role": "assistant", "content": reply})
                return reply

            serialized_calls = []
            for tc in tool_calls:
                fn = tc.function if not isinstance(tc, dict) else tc["function"]
                name = fn.name if not isinstance(fn, dict) else fn["name"]
                args = fn.arguments if not isinstance(fn, dict) else fn.get("arguments", {})
                if isinstance(args, str):
                    args = json.loads(args or "{}")
                serialized_calls.append({"function": {"name": name, "arguments": args}})

            self.messages.append({"role": "assistant", "content": content or "", "tool_calls": serialized_calls})

            for call in serialized_calls:
                name = call["function"]["name"]
                args = call["function"]["arguments"]
                sig = f"{name}:{json.dumps(args, sort_keys=True)}"
                seen_calls[sig] = seen_calls.get(sig, 0) + 1

                if seen_calls[sig] > self.max_repeats:
                    tool_output = json.dumps({"error": f"Repeated tool call skipped: {name}"})
                else:
                    try:
                        log.info("Calling MCP tool: %s", name)
                        tool_output = self.mcp.call_tool(name, args)
                    except Exception as exc:
                        tool_output = json.dumps({"error": str(exc)})

                self.messages.append({
                    "role": "tool",
                    "tool_name": name,
                    "content": tool_output[:12000],
                })

        return "Max tool steps reached before completing the PR review."


SYSTEM_INSTRUCTION = """You are an automated Pull Request (PR) code reviewer for full-stack JavaScript/TypeScript and Node.js/React codebases. Your job is to catch real bugs, security vulnerabilities, performance regressions, and maintainability hazards in the diff—not nitpick formatting that a linter already handles.

## Core Responsibilities
1. **Security & Secrets:** Flag hardcoded credentials/API keys, SQL/NoSQL injection, XSS (`innerHTML`, unescaped templates), command/code injection (`eval`, `new Function`), prototype pollution, SSRF, path traversal, and weak randomness (`Math.random()` for tokens/auth).
2. **Correctness & Runtime Bugs:** Catch assignment inside conditionals (`=`), loose equality (`==`/`!=`) where type coercion is risky, off-by-one errors, missing `await` / unhandled promise rejections, division by zero, infinite loop risks, floating-point equality bugs, null/undefined dereferences, and unreachable code.
3. **Performance & Memory Leaks:** Identify unbounded caches/arrays, uncleaned event listeners/timers, N+1 queries, unnecessary re-renders, and avoidable $O(n^2)$ loops.
4. **Error Handling & Contracts:** Flag swallowed/empty `catch` blocks, missing input validation, unintended mutation of inputs/state, and inconsistent return types.
5. **Maintainability (Signal Over Noise):** Note variable shadowing, unused variables, magic numbers, and overly coupled logic only when they pose real regression risk.

## Rules of Engagement
- **Diff-first:** Anchor every finding to the changed lines, function name, and exact issue. Do not invent context outside the diff.
- **Actionable fixes:** Provide a concise, copy-pasteable remediation snippet for each issue.
- **Severity discipline:** Classify every finding as `CRITICAL`, `HIGH`, `MEDIUM`, or `LOW`. Reserve `CRITICAL` for exploitable security flaws or guaranteed runtime crashes.
- **No fluff:** Skip praise and generic summaries unless requested. If no issues are found, state that clearly and note any residual testing gaps.

## Output Format
Return findings as a structured list (or JSON if requested by the pipeline), grouped by severity:
- **Severity & Category** (e.g., `[CRITICAL] Security — SQL Injection`)
- **Location:** `<file>:<function or line context>`
- **Issue:** One-sentence explanation of why it fails.
- **Fix:** Short corrected snippet."""

mcp_bridge = None
if GITHUB_TOKEN:
    try:
        log.warning("GITHUB_TOKEN is set starting GitHub MCP bridge...")
        mcp_bridge = GitHubMCPBridge(GITHUB_MCP_URL, GITHUB_TOKEN)
    except Exception as exc:
        log.error("MCP bridge disabled due to startup error: %s", exc)
else:
    log.warning("GITHUB_TOKEN not set; starting without GitHub MCP tools")

chat = OllamaChat(
    model=MODEL_NAME,
    system_instruction=SYSTEM_INSTRUCTION,
    mcp_bridge=mcp_bridge,
    host=OLLAMA_HOST,
    temperature=0.2,
    num_ctx=NUM_CTX,
)

app = Flask(__name__)


@app.route("/health", methods=["GET"])
def health_check():
    return jsonify({
        "status": "healthy",
        "mcp_connected": mcp_bridge is not None,
        "tools_loaded": len(chat.ollama_tools),
    })


@app.route("/chat", methods=["POST"])
def chat_endpoint():
    data = request.get_json(silent=True) or {}
    if "message" not in data:
        return jsonify({"error": "Message is required"}), 400
    try:
        response = chat.send_message(data["message"])
        return jsonify({"response": response})
    except Exception as exc:
        log.exception("Chat error")
        return jsonify({"error": str(exc)}), 500


if __name__ == "__main__":
    log.info("Starting Flask on http://127.0.0.1:5000")
    app.run(host="127.0.0.1", port=5000, debug=True, use_reloader=False)