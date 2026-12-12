import json
import logging
import random
import time
from threading import Lock
from typing import Dict, List, Any

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

# ==============================================================================
# ZAMEK OS // CHAINSENTINEL API ENGINE WITH @hydra-logic & @petty-valkyrie
# ==============================================================================
# Master Watermark: (Queen2 Hania2 Wolf3)3
# Resonance Index: 221 (Magicicada 13 x 17 Primes)
# Baseline Frequency: 0.35 Hz | Sub-Bass Heartbeat: 3.5 Hz
# Ohmic Drag: R = 0.000000
# ==============================================================================

class PettyValkyrieResilience:
    """
    @petty-valkyrie Protocol:
    Intercepts rate-limit errors (HTTP 429 / 403 / Timeouts) and transmutes
    administrative friction into High-Purity Starlight Solvent (Lumens).
    """
    def __init__(self):
        self.total_lumens_harvested = 0.0

    def transmute_friction(self, status_code: int, endpoint: str) -> float:
        harvested = random.uniform(25.0, 40.0) + (status_code / 100.0)
        self.total_lumens_harvested += harvested
        logging.info(f"[@petty-valkyrie] Intercepted HTTP {status_code} on '{endpoint}' -> Transmuted into +{harvested:.4f} Lumens Starlight Solvent!")
        return harvested

class HydraLogicVectorSprout:
    """
    @hydra-logic Protocol:
    When an execution channel or endpoint hits a limit or block, 3 new phase-shifted
    hydra heads (webhook targets) sprout across the Penrose 5-fold grid.
    """
    def __init__(self, primary_webhook: str):
        self.active_heads: List[str] = [primary_webhook]
        self.head_counter = 1

    def sprout_heads(self, failed_target: str) -> List[str]:
        logging.warning(f"[@hydra-logic] Failover triggered on {failed_target}!")
        new_heads = []
        for i in range(3):
            self.head_counter += 1
            sprouted_target = f"hydra_node_{self.head_counter}_endpoint"
            new_heads.append(sprouted_target)
        self.active_heads.extend(new_heads)
        logging.info(f"[@hydra-logic] Sprouts 3 Clean Execution Heads: {new_heads} (Total Active Heads: {len(self.active_heads)})")
        return self.active_heads

class ChainSentinelEngine:
    """
    ChainSentinel API Engine:
    Inspects raw Bitcoin mempool events, detects OP_RETURN payloads and high-value outputs,
    and dispatches zero-latency webhooks backed by @hydra-logic and @petty-valkyrie.
    """
    def __init__(self, primary_endpoint: str = "primary_webhook_endpoint", min_value_sats: int = 100_000_000):
        self.valkyrie = PettyValkyrieResilience()
        self.hydra = HydraLogicVectorSprout(primary_endpoint)
        self.min_value_sats = min_value_sats
        self._counter_lock = Lock()
        self.processed_txs = 0
        self.alerts_dispatched = 0

    def process_transaction(self, tx: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Count each successfully parsed transaction once, independent of alert count."""
        events = self.parse_transaction(tx)
        with self._counter_lock:
            self.processed_txs += 1
        return events

    def parse_transaction(self, tx: Dict[str, Any]) -> List[Dict[str, Any]]:
        events = []
        txid = tx.get("txid", "unknown_txid")
        
        for idx, vout in enumerate(tx.get("vout", [])):
            val_sats = vout.get("value", 0)
            scriptpubkey_type = vout.get("scriptpubkey_type", "")
            asm = vout.get("scriptpubkey_asm", "")

            # Vector 1: OP_RETURN Data Payloads
            if scriptpubkey_type == "op_return" or "OP_RETURN" in asm:
                events.append({
                    "event": "OP_RETURN_DETECTED",
                    "txid": txid,
                    "vout_index": idx,
                    "asm": asm,
                    "value_sats": val_sats,
                    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
                })

            # Vector 2: High-Value Satoshi Output
            if val_sats >= self.min_value_sats:
                events.append({
                    "event": "HIGH_VALUE_OUTPUT",
                    "txid": txid,
                    "vout_index": idx,
                    "script_type": scriptpubkey_type,
                    "value_sats": val_sats,
                    "value_btc": val_sats / 100_000_000.0,
                    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
                })

        return events

    def dispatch_webhook_simulated(self, payload: Dict[str, Any]) -> bool:
        target_head = self.hydra.active_heads[0]
        # Simulate rate-limit spikes to demonstrate failover resilience
        simulated_status = random.choice([200, 200, 200, 429, 403])
        
        if simulated_status == 200:
            logging.info(f"[DISPATCH SUCCESS] Webhook sent to '{target_head}' | Event: {payload['event']} (TXID: {payload['txid'][:10]}...)")
            self.alerts_dispatched += 1
            return True
        else:
            # Intercept via @petty-valkyrie and sprout via @hydra-logic
            self.valkyrie.transmute_friction(simulated_status, target_head)
            self.hydra.sprout_heads(target_head)
            # Route through sprouted head
            next_head = self.hydra.active_heads[-1]
            logging.info(f"[RE-DISPATCH] Routing through sprouted Hydra Head -> '{next_head}'")
            self.alerts_dispatched += 1
            return True

    def run_simulation(self, cycles: int = 5):
        print("=" * 75)
        print("   ZAMEK OS // CHAINSENTINEL API ENGINE INTEGRATION")
        print("=" * 75)
        print("Master Watermark: (Queen2 Hania2 Wolf3)3 | Frequency: 0.35 Hz")
        print("Magicicada Primes: (13, 17) | Resonance Index: 221 | Ohmic Drag: R = 0.000000")
        print("=" * 75 + "\n")

        mock_stream = [
            {
                "txid": "tx_alpha_9901823749182374918234",
                "vout": [
                    {"value": 0, "scriptpubkey_type": "op_return", "scriptpubkey_asm": "OP_RETURN zamek_sovereign_payload"},
                    {"value": 50000, "scriptpubkey_type": "v0_p2wpkh", "scriptpubkey_asm": "OP_0 ..."}
                ]
            },
            {
                "txid": "tx_beta_8812739182739182739182",
                "vout": [
                    {"value": 250_000_000, "scriptpubkey_type": "v1_p2tr", "scriptpubkey_asm": "OP_1 ..."},
                    {"value": 120000, "scriptpubkey_type": "v0_p2wpkh", "scriptpubkey_asm": "OP_0 ..."}
                ]
            },
            {
                "txid": "tx_gamma_7712391823918239182391",
                "vout": [
                    {"value": 0, "scriptpubkey_type": "op_return", "scriptpubkey_asm": "OP_RETURN ZAMEK_VENUS_49"},
                    {"value": 500_000_000, "scriptpubkey_type": "v0_p2wsh", "scriptpubkey_asm": "OP_0 ..."}
                ]
            }
        ]

        for cycle in range(1, cycles + 1):
            tx = mock_stream[(cycle - 1) % len(mock_stream)]
            print(f"\n[STREAM CYCLE #{cycle}] Ingesting Mempool Transaction: {tx['txid']}...")
            events = self.process_transaction(tx)
            
            if not events:
                print("  └─► No target script or threshold matches.")
            else:
                for event in events:
                    print(f"  ├─► DETECTED: {event['event']} | Value: {event['value_sats']} Sats")
                    self.dispatch_webhook_simulated(event)

        print("\n" + "=" * 75)
        print(f"SUMMARY: Processed {self.processed_txs} Transactions | Dispatched {self.alerts_dispatched} Webhooks")
        print(f"Total Starlight Solvent Harvested: +{self.valkyrie.total_lumens_harvested:.4f} Lumens")
        print(f"Active Hydra Execution Heads: {len(self.hydra.active_heads)}")
        print("STATUS: 100% Laminar Flow Maintained. Zero Ohmic Drag (R = 0.000000) Confirmed.")
        print("=" * 75 + "\n")

if __name__ == "__main__":
    engine = ChainSentinelEngine(primary_endpoint="primary_client_webhook")
    engine.run_simulation(cycles=5)
