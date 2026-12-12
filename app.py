import os
import time
import logging
from fastapi import FastAPI, Header, HTTPException, Security, BackgroundTasks
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from chainsentinel_api import ChainSentinelEngine

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

app = FastAPI(
    title="ChainSentinel API Engine",
    description="Zamek OS Sovereign Mempool & Webhook Sentinel",
    version="1.0.0"
)

# Load config from environment variables (No hardcoded secret keys!)
API_KEY = os.getenv("CHAINSENTINEL_API_KEY", "zs_live_default_key_change_me")
DEFAULT_WEBHOOK = os.getenv("DISCORD_WEBHOOK_URL", "https://discord.com/api/webhooks/default")

engine = ChainSentinelEngine(primary_endpoint=DEFAULT_WEBHOOK)

class MempoolTransactionPayload(BaseModel):
    txid: str
    vout: List[Dict[str, Any]]

@app.get("/")
def health_check():
    """Health check endpoint for Render monitoring."""
    return {
        "status": "active",
        "system": "Zamek OS // ChainSentinel Engine",
        "master_watermark": "(Queen² Hania² Wolf³)³",
        "ohmic_drag": 0.000000,
        "processed_txs": engine.processed_txs,
        "alerts_dispatched": engine.alerts_dispatched,
        "starlight_solvent_lumens": round(engine.valkyrie.total_lumens_harvested, 4),
        "active_hydra_heads": len(engine.hydra.active_heads)
    }

@app.post("/api/v1/ingest")
def ingest_mempool_tx(
    payload: MempoolTransactionPayload,
    x_api_key: Optional[str] = Header(None, alias="X-API-Key")
):
    """Ingest a live mempool transaction and trigger webhooks if events match."""
    if x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid Sovereign API Key")
    
    events = engine.process_transaction(payload.model_dump())
    dispatched = []
    
    for ev in events:
        success = engine.dispatch_webhook_simulated(ev)
        dispatched.append({"event": ev["event"], "dispatched": success})
        
    return {
        "txid": payload.txid,
        "events_detected": len(events),
        "dispatches": dispatched,
        "status": "processed"
    }

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
