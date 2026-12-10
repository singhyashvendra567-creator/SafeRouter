# SafeRouter v2.0 - Edge-First Hybrid AI Gateway & Firewall

SafeRouter is a lightweight AI middleware gateway that cuts LLM API costs by up to 80-100%, blocks prompt injection & destructive commands in real time, masks PII before inference, and guarantees zero-downtime failover.

## Key Features
- Smart Cost-Zero Routing: Routes simple queries to Local Ollama ($0) or Eco-Tier, reserving flagship cloud LLMs (Groq Llama-3.3-70B / Gemini) strictly for complex tasks.
- Zero-Cost Semantic Cache: Instant $0.00 responses for repeat queries with zero API calls.
- Zero-Downtime Auto-Failover: Automatically switches from Cloud to Local/Eco fallback if Wi-Fi drops or rate limits hit.
- Real-Time Security & PII Shield (guard.py): Blocks dangerous commands and redacts API keys, phone numbers, emails, and PAN cards.
- Auto-Budget Kill-Switch: Locks cloud spending once the configured budget cap is reached.
- Plug-and-Play API + Live Audit Report: Includes FastAPI endpoint (api_server.py) and 1-click CSV export.

## Quick Start

    pip install -r requirements.txt
    streamlit run app.py

## Optional FastAPI Server

    uvicorn api_server:app --reload --port 8000