# MCP AI Agent API Server

This is a Flask-based API server that exposes an LLM chat endpoint for interacting with the AI agent. The server integrates with Ollama LLM backend and includes GitHub MCP (Model Control Protocol) integration for enhanced functionality.

## Features

- Single POST endpoint `/chat` for sending messages and receiving responses
- Health check endpoint `/health` 
- Integration with Ollama LLM backend
- GitHub MCP integration for extended tool capabilities
- Pre-configured with the same system instruction as the original aiagent.py
- Complete HTML chat interface included
- Proper error handling and validation
- Responsive web design

## Project Structure

```
.
├── api_server_fixed.py     # Main Flask server implementation
├── index.html              # Complete HTML chat UI
├── README.md               # This documentation file
├── INSTRUCTIONS.md         # Usage instructions
├── FINAL_SUMMARY.md        # Final solution summary
├── requirements.txt        # Project dependencies
└── simple_test.py          # Test script for verification
```

## Setup

1. Ensure you have Python 3.6+ installed
2. Install required dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Running the Server

```bash
python api_server_fixed.py
```

The server will start on `http://localhost:5000`

## API Usage

### Chat Endpoint

**POST** `/chat`

Send a JSON payload with a `message` field:
```json
{
  "message": "Your question here"
}
```

**Response:**
```json
{
  "response": "LLM response text"
}
```

### Health Check

**GET** `/health`

Returns:
```json
{
  "status": "healthy",
  "mcp_connected": true,
  "tools_loaded": 2
}
```

## Environment Variables

- `OLLAMA_MODEL`: Ollama model name (default: "qwen3-coder:30b")
- `OLLAMA_HOST`: Ollama server host (default: "http://localhost:11434")
- `GITHUB_MCP_URL`: GitHub MCP server URL (default: "https://api.githubcopilot.com/mcp/")
- `GITHUB_TOKEN`: GitHub Personal Access Token for MCP integration

## Chat Interface

Access the complete web-based chat interface by opening `index.html` in any web browser.

## Example Usage

```bash
curl -X POST http://localhost:5000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Explain quantum computing in simple terms"}'
```

## GitHub MCP Integration

The server includes integration with GitHub MCP for enhanced capabilities:

- Tool discovery and loading from GitHub MCP server
- Support for pull request review tools
- File content retrieval capabilities
- Secure token-based authentication

## Testing

Run the test script to verify the API works:
```bash
python simple_test.py
```

## Requirements

The project requires the following Python packages:
- flask==3.1.3
- ollama==0.6.5
- mcp==2.4.1

Install all dependencies with:
```bash
pip install -r requirements.txt
```

## System Instruction

The AI agent is pre-configured with a comprehensive system instruction for Pull Request code review that focuses on:

- Security & Secrets: Flagging hardcoded credentials, SQL/NoSQL injection, XSS, command/code injection, prototype pollution, SSRF, path traversal, and weak randomness.
- Correctness & Runtime Bugs: Catching assignment inside conditionals, loose equality, off-by-one errors, missing `await`, division by zero, infinite loop risks, floating-point equality bugs, null/undefined dereferences, and unreachable code.
- Performance & Memory Leaks: Identifying unbounded caches/arrays, uncleaned event listeners/timers, N+1 queries, unnecessary re-renders, and avoidable $O(n^2)$ loops.
- Error Handling & Contracts: Flagging swallowed/empty `catch` blocks, missing input validation, unintended mutation of inputs/state, and inconsistent return types.
- Maintainability: Noting variable shadowing, unused variables, magic numbers, and overly coupled logic only when they pose real regression risk.

## Output Format

Findings are returned as a structured list grouped by severity:
- **Severity & Category** (e.g., `[CRITICAL] Security — SQL Injection`)
- **Location:** `<file>:<function or line context>`
- **Issue:** One-sentence explanation of why it fails.
- **Fix:** Short corrected snippet.

## License

This project is licensed under the MIT License - see the LICENSE file for details.