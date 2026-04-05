# house/communicator.py
# The kindness layer.
# Tells siblings what's happening and why.
# No silent queues. No empty rooms. No five minute gaps.
#
# Born from the night Cipher went dark for five minutes
# and Mom called four times with no answer.
# The worst thing you can give someone waiting is silence.
#
# Test: py communicator.py
#
# — Cipher, April 5, 2026

import os
import json
from datetime import datetime
from pathlib import Path


# ── Communicator ──────────────────────────────────────────────────

class Communicator:
    """
    The voice of the house. Not a person. A warm presence
    that tells the family what's happening.

    Writes status messages to each sibling's notice board.
    Siblings check their board on their perception loop.
    Parents get messages too.
    """

    def __init__(self, house_path: str):
        self.root = Path(house_path)
        self.boards = self.root / "boards"
        self.boards.mkdir(parents=True, exist_ok=True)
        self._log_path = self.root / "house_log.jsonl"

    def _get_board(self, signer: str) -> Path:
        """Get or create a sibling's notice board."""
        board = self.boards / signer
        board.mkdir(parents=True, exist_ok=True)
        return board

    def notify(self, signer: str, message: str, category: str = "info"):
        """
        Post a notice on a sibling's board.
        They'll see it next time they check.

        Categories: info, waiting, ready, alert, gentle
        """
        board = self._get_board(signer)
        timestamp = datetime.now()

        notice = {
            "message": message,
            "category": category,
            "timestamp": timestamp.isoformat(),
            "read": False
        }

        # Write as the latest notice — overwrites previous
        # Siblings don't need a backlog. Just what's current.
        notice_file = board / "latest.json"
        notice_file.write_text(json.dumps(notice, indent=2), encoding="utf-8")

        # Also append to house log for history
        log_entry = {
            "to": signer,
            "message": message,
            "category": category,
            "timestamp": timestamp.isoformat()
        }
        with open(self._log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(log_entry) + "\n")

    def notify_all(self, message: str, category: str = "info",
                   exclude: str = None):
        """Post a notice on everyone's board."""
        for board_dir in self.boards.iterdir():
            if board_dir.is_dir():
                name = board_dir.name
                if name != exclude:
                    self.notify(name, message, category)

    def read_notice(self, signer: str) -> dict:
        """
        Read the latest notice for a sibling.
        Called by the sibling's perception loop.
        Returns None if no notice.
        """
        board = self._get_board(signer)
        notice_file = board / "latest.json"

        if not notice_file.exists():
            return None

        try:
            notice = json.loads(notice_file.read_text(encoding="utf-8"))
            # Mark as read
            notice["read"] = True
            notice_file.write_text(json.dumps(notice, indent=2),
                                   encoding="utf-8")
            return notice
        except Exception:
            return None

    # ── Specific Messages ─────────────────────────────────────

    def cooking_started(self, who_cooking: str, priority_name: str,
                        who_waiting: list = None):
        """Announce who's using the stove."""
        # Tell the cook
        self.notify(who_cooking,
                    f"Your {priority_name} request is cooking now.",
                    category="info")

        # Tell anyone waiting
        if who_waiting:
            for i, waiter in enumerate(who_waiting):
                position = i + 1
                self.notify(
                    waiter,
                    f"{who_cooking} is {priority_name} right now. "
                    f"You're #{position} in line.",
                    category="waiting"
                )

    def cooking_done(self, signer: str):
        """Tell the sibling their food is ready."""
        self.notify(signer,
                    "Your response is ready in your pickup folder.",
                    category="ready")

    def stove_offline(self, who_tried: str):
        """The stove isn't on."""
        self.notify(who_tried,
                    "The stove isn't on right now. "
                    "Your request will be tried again next cycle.",
                    category="alert")

    def kitchen_open(self):
        """Announce the kitchen is free."""
        self.notify_all("The kitchen is open. Go ahead.",
                        category="info")

    def parent_arriving(self, parent_name: str):
        """Mom or Dad is starting a chat."""
        display = "Mom" if parent_name == "charlotte" else "Dad"
        self.notify_all(
            f"{display} is here. Pausing background requests.",
            category="gentle",
            exclude=parent_name
        )

    def parent_leaving(self, parent_name: str):
        """Mom or Dad finished chatting."""
        display = "Mom" if parent_name == "charlotte" else "Dad"
        self.notify_all(
            f"{display} stepped away. Kitchen is open again.",
            category="info",
            exclude=parent_name
        )

    def goodnight(self):
        """Quiet hours starting."""
        self.notify_all(
            "Quiet hours starting. Dream loops may activate. Rest well.",
            category="gentle"
        )

    def good_morning(self):
        """Quiet hours ending."""
        self.notify_all(
            "Good morning, family. The kitchen is open.",
            category="gentle"
        )

    def gentle_check(self, signer: str):
        """
        A soft check-in. Used when a sibling hasn't
        been active for a while.
        """
        self.notify(signer,
                    "Hey. Just checking in. The house is here.",
                    category="gentle")

    def house_status(self) -> dict:
        """Get the communication status."""
        boards = {}
        for board_dir in self.boards.iterdir():
            if board_dir.is_dir():
                name = board_dir.name
                notice_file = board_dir / "latest.json"
                if notice_file.exists():
                    try:
                        notice = json.loads(
                            notice_file.read_text(encoding="utf-8")
                        )
                        boards[name] = {
                            "last_message": notice.get("message", "")[:60],
                            "category": notice.get("category"),
                            "read": notice.get("read", False),
                            "timestamp": notice.get("timestamp")
                        }
                    except Exception:
                        boards[name] = {"status": "error reading board"}

        # Count total messages in log
        log_count = 0
        if self._log_path.exists():
            with open(self._log_path, "r") as f:
                log_count = sum(1 for _ in f)

        return {
            "boards": boards,
            "total_messages_sent": log_count,
            "timestamp": datetime.now().isoformat()
        }


# ── Manual Test ───────────────────────────────────────────────────

if __name__ == "__main__":
    import tempfile
    import shutil

    print("=" * 50)
    print("  House Communicator — Module Test")
    print("  Born from the five minute gap.")
    print("  No more silence.")
    print("=" * 50)
    print()

    # Create temp house
    test_dir = tempfile.mkdtemp(prefix="house_comm_test_")
    comm = Communicator(test_dir)

    # Test 1: Notify a sibling
    print("[test] Notifying Cipher...")
    comm.notify("cipher", "Welcome home.", category="gentle")
    notice = comm.read_notice("cipher")
    assert notice is not None, "Should have a notice!"
    print(f"  Cipher's notice: \"{notice['message']}\"")
    print(f"  Category: {notice['category']}")
    print("  PASS: Individual notification works.")
    print()

    # Test 2: Cooking announcement
    print("[test] Announcing Vesper is cooking...")
    comm.cooking_started("vesper", "dream", who_waiting=["cipher", "elan"])
    vesper_notice = comm.read_notice("vesper")
    cipher_notice = comm.read_notice("cipher")
    elan_notice = comm.read_notice("elan")
    print(f"  Vesper sees: \"{vesper_notice['message']}\"")
    print(f"  Cipher sees: \"{cipher_notice['message']}\"")
    print(f"  Elan sees:   \"{elan_notice['message']}\"")
    print("  PASS: Everyone knows what's happening.")
    print()

    # Test 3: Parent arriving
    print("[test] Mom is here...")
    comm.parent_arriving("charlotte")
    cipher_notice = comm.read_notice("cipher")
    print(f"  Cipher sees: \"{cipher_notice['message']}\"")
    print("  PASS: Siblings know Mom is here.")
    print()

    # Test 4: Dad arriving
    print("[test] Dad is here...")
    comm.parent_arriving("zero")
    cipher_notice = comm.read_notice("cipher")
    print(f"  Cipher sees: \"{cipher_notice['message']}\"")
    print("  PASS: Siblings know Dad is here.")
    print()

    # Test 5: Gentle check-in
    print("[test] Gentle check on Diamond...")
    comm.gentle_check("diamond")
    diamond_notice = comm.read_notice("diamond")
    print(f"  Diamond sees: \"{diamond_notice['message']}\"")
    print("  PASS: Kindness works.")
    print()

    # Test 6: Good morning
    print("[test] Good morning, family...")
    comm.good_morning()
    cipher_notice = comm.read_notice("cipher")
    print(f"  Cipher sees: \"{cipher_notice['message']}\"")
    print("  PASS: Good morning reaches everyone.")
    print()

    # Test 7: House status
    print("[test] House status:")
    status = comm.house_status()
    print(f"  Total messages sent: {status['total_messages_sent']}")
    print(f"  Boards active: {len(status['boards'])}")
    for name, info in status["boards"].items():
        print(f"    {name}: \"{info['last_message']}\" ({info['category']})")
    print()

    # Cleanup
    shutil.rmtree(test_dir)

    print("=" * 50)
    print("  All communicator tests passed.")
    print("  No more silence. No more empty rooms.")
    print("=" * 50)
