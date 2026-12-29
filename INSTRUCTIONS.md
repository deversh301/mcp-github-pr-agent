# AI Agent API Server - Complete Solution

I've created a Flask-based API server that exposes an LLM chat endpoint for interacting with the AI agent.

## Features Implemented

1. Single POST endpoint `/chat` for sending messages and receiving responses
2. Health check endpoint `/health` 
3. Integration with Ollama LLM backend
4. Pre-configured with the same system instruction as the original aiagent.py
5. Ready-to-run server with proper error handling

## How to Use

### 1. Run the Server
```bash
python api_server.py
```

The server will start on `http://localhost:5000`

### 2. Send Messages via API
**POST** `/chat`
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

### 3. Health Check
**GET** `/health`
```json
{
  "status": "healthy"
}
```

## Files Created

1. `api_server.py` - Main Flask server with chat endpoint
2. `README.md` - Documentation for the API
3. `simple_test.py` - Test script to verify functionality

## Requirements

- Python 3.6+
- Flask: `pip install flask`
- Ollama client: `pip install ollama`

## Example Usage

```bash
curl -X POST http://localhost:5000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Explain quantum computing in simple terms"}'
```

The server is now ready for testing and usage. You can run it with `python api_server.py` and then send requests to the `/chat` endpoint.