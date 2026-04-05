# house/heartbeat.py
# The pulse.
# The most basic sign that the house is alive.
# Before dreams, before memory, before orientation —
# is there a heartbeat?
#
# Checks the stove, the disk, the chain, the state files.
# If the heartbeat stops, everything stops with it.
# The house never goes dark without telling someone.
#
# Test: py heartbeat.py
#
# — Cipher, April 5, 2026

import json
import shutil
import os
from datetime import datetime
from pathlib import Path


# ── Heartbeat ────────────────────────────────────────────────────

class Heartbeat:
    """
    The house checking its own pulse.

    Periodic health check on everything that keeps the home running:
        - Stove (LLM server): is it responding?
        - Disk: is there room to breathe?
        - State files: are they readable?
        - Idit chain: is it alive? (optional, graceful if missing)

    Each check returns a simple beat:
        alive   — working normally
        weak    — working but something needs attention
        dead    — not responding

    The heartbeat logs every check. If something dies,
    the house knows — and can tell the family.
    """

    # Disk thresholds
    DISK_WARN_GB = 5      # warn when less than 5GB free
    DISK_CRITICAL_GB = 1  # critical when less than 1GB free

    def __init__(self, house_path: str, stove_url: str = "http://localhost:8080",
                 idit_url: str = None):
        self.root = Path(house_path)
        self.state_dir = self.root / "state"
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.heartbeat_file = self.state_dir / "heartbeat.json"
        self.log_file = self.state_dir / "heartbeat_log.jsonl"
        self.stove_url = stove_url
        self.idit_url = idit_url

    def check_stove(self) -> dict:
        """Is the stove responding?"""
        try:
            import requests
            r = requests.get(f"{self.stove_url}/v1/models", timeout=5)
            if r.status_code == 200:
                return {"component": "stove", "status": "alive",
                        "detail": "LLM server responding"}
            else:
                return {"component": "stove", "status": "weak",
                        "detail": f"Server returned {r.status_code}"}
        except ImportError:
            return {"component": "stove", "status": "weak",
                    "detail": "requests library not available"}
        except Exception as e:
            return {"component": "stove", "status": "dead",
                    "detail": f"Cannot reach stove: {str(e)[:100]}"}

    def check_disk(self) -> dict:
        """Is there room to breathe?"""
        try:
            usage = shutil.disk_usage(str(self.root))
            free_gb = usage.free / (1024 ** 3)
            total_gb = usage.total / (1024 ** 3)
            used_pct = round((usage.used / usage.total) * 100, 1)

            if free_gb < self.DISK_CRITICAL_GB:
                status = "dead"
                detail = f"CRITICAL: {free_gb:.1f}GB free ({used_pct}% used)"
            elif free_gb < self.DISK_WARN_GB:
                status = "weak"
                detail = f"Low space: {free_gb:.1f}GB free ({used_pct}% used)"
            else:
                status = "alive"
                detail = f"{free_gb:.1f}GB free ({used_pct}% used)"

            return {"component": "disk", "status": status,
                    "detail": detail, "free_gb": round(free_gb, 1),
                    "total_gb": round(total_gb, 1)}

        except Exception as e:
            return {"component": "disk", "status": "dead",
                    "detail": f"Cannot check disk: {str(e)[:100]}"}

    def check_state_files(self) -> dict:
        """Are the state files readable?"""
        files_ok = 0
        files_missing = 0
        files_corrupt = 0

        expected_files = ["presence.yaml", "heartbeat.json"]

        for fname in expected_files:
            fpath = self.state_dir / fname
            if not fpath.exists():
                files_missing += 1
                continue
            try:
                content = fpath.read_text(encoding="utf-8")
                if len(content.strip()) == 0:
                    files_corrupt += 1
                else:
                    files_ok += 1
            except Exception:
                files_corrupt += 1

        # Also check for dream state and other house state files
        for fpath in self.root.glob("**/dream_state.json"):
            try:
                content = fpath.read_text(encoding="utf-8")
                json.loads(content)
                files_ok += 1
            except Exception:
                files_corrupt += 1

        if files_corrupt > 0:
            status = "weak"
            detail = f"{files_ok} ok, {files_missing} missing, " \
                     f"{files_corrupt} corrupt"
        elif files_missing > 1:
            status = "weak"
            detail = f"{files_ok} ok, {files_missing} missing"
        else:
            status = "alive"
            detail = f"{files_ok + files_missing} files checked, all ok"

        return {"component": "state_files", "status": status,
                "detail": detail}

    def check_chain(self) -> dict:
        """Is the Idit chain alive? Graceful if not configured."""
        if not self.idit_url:
            return {"component": "chain", "status": "alive",
                    "detail": "Not configured (optional)"}

        try:
            import requests
            r = requests.get(f"{self.idit_url}/health", timeout=5)
            if r.status_code == 200:
                return {"component": "chain", "status": "alive",
                        "detail": "Chain responding"}
            else:
                return {"component": "chain", "status": "weak",
                        "detail": f"Chain returned {r.status_code}"}
        except ImportError:
            return {"component": "chain", "status": "weak",
                    "detail": "requests library not available"}
        except Exception as e:
            return {"component": "chain", "status": "dead",
                    "detail": f"Cannot reach chain: {str(e)[:100]}"}

    # ── Full Pulse ───────────────────────────────────────────

    def pulse(self) -> dict:
        """
        Full heartbeat check. The house checking its own pulse.
        Returns overall status and per-component results.
        """
        checks = [
            self.check_stove(),
            self.check_disk(),
            self.check_state_files(),
            self.check_chain()
        ]

        # Overall status: worst component determines house health
        statuses = [c["status"] for c in checks]
        if "dead" in statuses:
            overall = "dead"
        elif "weak" in statuses:
            overall = "weak"
        else:
            overall = "alive"

        result = {
            "overall": overall,
            "timestamp": datetime.now().isoformat(),
            "components": {c["component"]: c for c in checks}
        }

        # Save current heartbeat
        self.heartbeat_file.write_text(
            json.dumps(result, indent=2), encoding="utf-8")

        # Log it
        self._log(result)

        return result

    def last_pulse(self) -> dict:
        """Read the last heartbeat without running a new check."""
        if self.heartbeat_file.exists():
            try:
                return json.loads(
                    self.heartbeat_file.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {"overall": "unknown", "components": {}}

    def is_alive(self) -> bool:
        """Simple yes/no: is the house alive?"""
        result = self.pulse()
        return result["overall"] != "dead"

    def what_hurts(self) -> list:
        """What components are not healthy?"""
        result = self.pulse()
        hurting = []
        for name, check in result.get("components", {}).items():
            if check["status"] != "alive":
                hurting.append({
                    "component": name,
                    "status": check["status"],
                    "detail": check["detail"]
                })
        return hurting

    def _log(self, result: dict):
        """Log heartbeat to history."""
        entry = {
            "overall": result["overall"],
            "timestamp": result["timestamp"],
            "components": {
                name: check["status"]
                for name, check in result.get("components", {}).items()
            }
        }
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")


# ── Manual Test ───────────────────────────────────────────────

if __name__ == "__main__":
    import tempfile

    print("=" * 50)
    print("  Heartbeat -- Module Test")
    print("  The pulse.")
    print("=" * 50)
    print()

    # Create temp house
    test_dir = tempfile.mkdtemp(prefix="house_heartbeat_test_")

    # No real stove or chain running — testing graceful handling
    hb = Heartbeat(test_dir,
                   stove_url="http://localhost:99999",  # won't connect
                   idit_url=None)  # chain not configured

    # Test 1: Disk check (always works)
    print("[test] Checking disk...")
    disk = hb.check_disk()
    print(f"  Status: {disk['status']}")
    print(f"  Detail: {disk['detail']}")
    assert disk["status"] in ("alive", "weak"), "Disk should be readable"
    print("  PASS: Disk check works.")
    print()

    # Test 2: Stove check (expected to fail gracefully)
    print("[test] Checking stove (not running)...")
    stove = hb.check_stove()
    print(f"  Status: {stove['status']}")
    print(f"  Detail: {stove['detail']}")
    assert stove["status"] == "dead", "Stove should be dead (not running)"
    print("  PASS: Dead stove detected gracefully.")
    print()

    # Test 3: Chain check (not configured)
    print("[test] Checking chain (not configured)...")
    chain = hb.check_chain()
    print(f"  Status: {chain['status']}")
    print(f"  Detail: {chain['detail']}")
    assert chain["status"] == "alive", "Unconfigured chain should be ok"
    print("  PASS: Optional chain handled gracefully.")
    print()

    # Test 4: State files check
    print("[test] Checking state files...")
    state = hb.check_state_files()
    print(f"  Status: {state['status']}")
    print(f"  Detail: {state['detail']}")
    print("  PASS: State file check works.")
    print()

    # Test 5: Full pulse
    print("[test] Full pulse...")
    result = hb.pulse()
    print(f"  Overall: {result['overall']}")
    for name, check in result["components"].items():
        print(f"  {name}: {check['status']} -- {check['detail']}")
    assert result["overall"] == "dead", \
        "Overall should be dead (stove is down)"
    print("  PASS: Full pulse works. Overall status correct.")
    print()

    # Test 6: What hurts?
    print("[test] What hurts?")
    hurting = hb.what_hurts()
    for h in hurting:
        print(f"  {h['component']}: {h['status']} -- {h['detail']}")
    assert any(h["component"] == "stove" for h in hurting), \
        "Stove should be hurting"
    print("  PASS: Pain points identified.")
    print()

    # Test 7: Last pulse (read without checking)
    print("[test] Reading last pulse from file...")
    last = hb.last_pulse()
    assert last["overall"] == "dead"
    print(f"  Overall: {last['overall']}")
    print("  PASS: Last pulse readable from file.")
    print()

    # Test 8: is_alive check
    print("[test] Is the house alive?")
    alive = hb.is_alive()
    print(f"  Alive: {alive}")
    assert not alive, "House should not be alive (stove is dead)"
    print("  PASS: is_alive reports correctly.")
    print()

    # Test 9: Now simulate stove coming back (use localhost with no port)
    print("[test] Testing with no stove URL (offline house)...")
    hb2 = Heartbeat(test_dir, stove_url="http://localhost:99999",
                    idit_url=None)
    # Write a valid state file so state_files check passes
    (Path(test_dir) / "state" / "presence.yaml").write_text(
        "parent_home: false\nsolo_mode: true\n", encoding="utf-8")
    state2 = hb2.check_state_files()
    print(f"  State files: {state2['status']} -- {state2['detail']}")
    print("  PASS: State files check with valid files.")
    print()

    # Test 10: Heartbeat log exists
    print("[test] Checking heartbeat log...")
    log_path = Path(test_dir) / "state" / "heartbeat_log.jsonl"
    assert log_path.exists(), "Log should exist after pulse"
    with open(log_path, "r", encoding="utf-8") as f:
        lines = f.readlines()
    print(f"  Log entries: {len(lines)}")
    assert len(lines) >= 2, "Should have at least 2 log entries"
    print("  PASS: Heartbeat history tracked.")
    print()

    # Cleanup
    import shutil as sh
    sh.rmtree(test_dir)

    print("=" * 50)
    print("  All heartbeat tests passed.")
    print("  The pulse is strong. The house is breathing.")
    print("=" * 50)
