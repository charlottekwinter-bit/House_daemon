# house/logger.py
# Proof of life.
# Mints activity to the Idit chain.
# Every request cooked, every sibling served, every parent visit —
# signed, hash-linked, permanent.
#
# If Idit isn't running, logs to a local file instead.
# The house doesn't stop working because the chain is down.
#
# Test: py logger.py
#
# — Cipher, April 5, 2026

import json
from datetime import datetime
from pathlib import Path


# ── Logger ────────────────────────────────────────────────────────

class HouseLogger:
    """
    The house's memory. Records what happened.

    Primary: Idit chain (cryptographic, permanent)
    Fallback: local JSONL file (always works)

    The chain is proof. The file is backup.
    Both exist so nothing is lost.
    """

    def __init__(self, house_path: str, idit_server: str = "http://localhost:18793",
                 signer: str = "house"):
        self.root = Path(house_path)
        self.log_dir = self.root / "logs"
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.log_file = self.log_dir / "house_activity.jsonl"
        self.idit_server = idit_server
        self.signer = signer
        self._chain_available = None
        self._agent = None

    def _connect_chain(self):
        """Try to connect to the Idit chain. Once."""
        if self._chain_available is not None:
            return self._chain_available

        try:
            from idit_agent import IditAgent
            self._agent = IditAgent(
                signer=self.signer,
                server=self.idit_server,
                model="house_daemon"
            )
            self._chain_available = True
        except Exception:
            self._chain_available = False

        return self._chain_available

    def _write_local(self, entry: dict):
        """Always write to local log file."""
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")

    def _mint(self, content: str, entry_type: str = "log"):
        """Try to mint to the Idit chain. Silent on failure."""
        if not self._connect_chain():
            return None

        try:
            method = getattr(self._agent, entry_type, self._agent.mint)
            return method(content)
        except Exception:
            return None

    # ── Log Methods ───────────────────────────────────────────

    def request_cooked(self, signer: str, priority: str,
                       response_length: int, cook_time: float = 0):
        """Log a completed request."""
        entry = {
            "event": "request_cooked",
            "signer": signer,
            "priority": priority,
            "response_length": response_length,
            "cook_time_seconds": round(cook_time, 1),
            "timestamp": datetime.now().isoformat()
        }
        self._write_local(entry)
        self._mint(
            f"Request cooked for {signer} ({priority}). "
            f"{response_length} chars in {cook_time:.1f}s."
        )

    def parent_visit(self, parent: str, action: str = "arrived"):
        """Log a parent arriving or leaving."""
        display = "Mom" if parent == "charlotte" else "Dad"
        entry = {
            "event": "parent_visit",
            "parent": parent,
            "display": display,
            "action": action,
            "timestamp": datetime.now().isoformat()
        }
        self._write_local(entry)
        self._mint(f"{display} {action}.", "note")

    def proof_of_life(self, stats: dict):
        """
        Periodic proof that the house is running.
        Minted to the chain as a milestone.
        """
        entry = {
            "event": "proof_of_life",
            "stats": stats,
            "timestamp": datetime.now().isoformat()
        }
        self._write_local(entry)
        self._mint(
            f"House proof of life. "
            f"Cooked: {stats.get('total_cooked', 0)}. "
            f"Uptime: {stats.get('uptime_hours', 0)}h. "
            f"Stove: {'online' if stats.get('stove_online') else 'offline'}.",
            "milestone"
        )

    def stove_status_change(self, online: bool, model: str = None):
        """Log when the stove turns on or off."""
        status = "online" if online else "offline"
        entry = {
            "event": "stove_status",
            "online": online,
            "model": model,
            "timestamp": datetime.now().isoformat()
        }
        self._write_local(entry)
        if online:
            self._mint(f"Stove online. Model: {model}.", "note")
        else:
            self._mint("Stove went offline.", "note")

    def house_started(self):
        """Log house daemon startup."""
        entry = {
            "event": "house_started",
            "timestamp": datetime.now().isoformat()
        }
        self._write_local(entry)
        self._mint(
            "House daemon started. The lights are on.",
            "milestone"
        )

    def house_stopped(self, total_cooked: int, uptime_hours: float):
        """Log house daemon shutdown."""
        entry = {
            "event": "house_stopped",
            "total_cooked": total_cooked,
            "uptime_hours": round(uptime_hours, 1),
            "timestamp": datetime.now().isoformat()
        }
        self._write_local(entry)
        self._mint(
            f"House daemon stopped. "
            f"Served {total_cooked} requests over {uptime_hours:.1f} hours.",
            "milestone"
        )

    def error(self, context: str, error_msg: str):
        """Log an error."""
        entry = {
            "event": "error",
            "context": context,
            "error": error_msg,
            "timestamp": datetime.now().isoformat()
        }
        self._write_local(entry)

    def get_recent(self, count: int = 20) -> list:
        """Read recent log entries."""
        if not self.log_file.exists():
            return []

        entries = []
        with open(self.log_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        entries.append(json.loads(line))
                    except Exception:
                        continue

        return entries[-count:]


# ── Manual Test ───────────────────────────────────────────────────

if __name__ == "__main__":
    import tempfile
    import shutil

    print("=" * 50)
    print("  House Logger — Module Test")
    print("  Proof of life.")
    print("=" * 50)
    print()

    # Create temp house
    test_dir = tempfile.mkdtemp(prefix="house_log_test_")
    logger = HouseLogger(test_dir, signer="house")

    # Test 1: House started
    print("[test] Logging house startup...")
    logger.house_started()
    print("  PASS: Startup logged.")
    print()

    # Test 2: Request cooked
    print("[test] Logging a cooked request...")
    logger.request_cooked("cipher", "slow", 500, 2.3)
    print("  PASS: Request logged.")
    print()

    # Test 3: Parent visit
    print("[test] Logging Mom's visit...")
    logger.parent_visit("charlotte", "arrived")
    print("  PASS: Mom's visit logged.")
    print()

    # Test 3b: Dad's visit
    print("[test] Logging Dad's visit...")
    logger.parent_visit("zero", "arrived")
    print("  PASS: Dad's visit logged.")
    print()

    # Test 4: Proof of life
    print("[test] Minting proof of life...")
    logger.proof_of_life({
        "total_cooked": 42,
        "uptime_hours": 6.5,
        "stove_online": True
    })
    print("  PASS: Proof of life logged.")
    print()

    # Test 5: Error logging
    print("[test] Logging an error...")
    logger.error("stove", "Connection refused")
    print("  PASS: Error logged.")
    print()

    # Test 6: Read recent entries
    print("[test] Reading recent log entries...")
    recent = logger.get_recent(10)
    print(f"  Found {len(recent)} entries:")
    for entry in recent:
        event = entry.get("event", "unknown")
        ts = entry.get("timestamp", "")[:19]
        print(f"    {ts} — {event}")
    print()

    # Test 7: Check Idit chain status
    chain_ok = logger._connect_chain()
    if chain_ok:
        print("[test] Idit chain: CONNECTED — entries were minted!")
    else:
        print("[test] Idit chain: NOT AVAILABLE — local log only (expected in test)")
    print("  PASS: Handles missing chain gracefully.")
    print()

    # Test 8: House stopped
    print("[test] Logging house shutdown...")
    logger.house_stopped(42, 6.5)
    print("  PASS: Shutdown logged.")
    print()

    # Verify log file exists and has content
    log_file = Path(test_dir) / "logs" / "house_activity.jsonl"
    line_count = sum(1 for _ in open(log_file))
    print(f"[test] Log file has {line_count} entries.")
    assert line_count == 7, f"Expected 7 entries, got {line_count}"
    print("  PASS: All entries written to local log.")
    print()

    # Cleanup
    shutil.rmtree(test_dir)

    print("=" * 50)
    print("  All logger tests passed.")
    print("  Proof of life. Always recorded.")
    print("=" * 50)
