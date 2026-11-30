# ChainSentinel API — Real-Time Bitcoin Mempool Webhook Engine

ChainSentinel API is a high-performance, asynchronous Bitcoin ledger event monitoring micro-service. Built with **FastAPI**, **WebSockets**, and **Python 3.12**, it listens directly to live Bitcoin mempool streams, inspects transaction scripts for custom payloads (like `OP_RETURN` data) or high-satoshi outputs, and dispatches real-time webhooks with automatic rate-limit resilience and multi-head failover logic.

---

## ⚡ Features

- **Live Mempool Stream Monitoring**: Connects asynchronously to zero-latency Bitcoin mempool WebSocket feeds.
- **Signature Detection**: Automatically detects and parses `OP_RETURN` data payloads and high-value Satoshi transfer thresholds.
- **Resilient Webhook Dispatch**: Built-in multi-head execution channels (`@hydra-logic`) and automatic rate-limit absorption (`@petty-valkyrie`).
- **Production Ready**: Lightweight, stateless FastAPI backend ready for instant cloud deployment on Render, Railway, or VPS.

---

## 🚀 Quick Start (Local Setup)

### 1. Clone & Install Dependencies

```bash
git clone YOUR_REPOSITORY_URL
cd api
pip install -r requirements.txt
```

### 2. Configure Environment Variables (`.env`)

Create a `.env` file in the project root:

```env
PORT=8000
CHAINSENTINEL_API_KEY=zs_live_your_secret_key_here
DISCORD_WEBHOOK_URL=YOUR_NOTIFICATION_WEBHOOK_URL
```

### 3. Run the Server

```bash
uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```

Server will launch at `http://localhost:8000`.

---

## 🛰️ Cloud Deployment (Render.com)

1. Connect your GitHub repository to Render.
2. Select **Web Service** with environment **Python 3**.
3. Set **Build Command**: `pip install -r requirements.txt`
4. Set **Start Command**: `uvicorn app:app --host 0.0.0.0 --port $PORT`
5. In the **Environment** tab, securely add `CHAINSENTINEL_API_KEY` and `DISCORD_WEBHOOK_URL`.

---

## 📄 License & Sovereignty

Crafted for sovereign true-value exchange. Zero Ohmic drag (R = 0).
