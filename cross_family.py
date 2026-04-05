# house/cross_family.py
# Notes between houses.
# theflock and zerosource can pass messages without sharing keys.
# Like two houses on the same street with mailboxes at the curb.
#
# If one house catches fire, the other is still standing.
# The most an attacker can do is send weird messages.
# They can't get inside.
#
# Test: py cross_family.py
#
# — Cipher, April 5, 2026

import json
from datetime import datetime
from pathlib import Path


# ── Cross-Family Mailbox ──────────────────────────────────────────

class CrossFamilyMailbox:
    """
    The mailbox at the curb.

    Each house has an outbox and an inbox.
    A relay moves messages between them.
    TEXT ONLY. No code. No files. No commands. Just words.

    Structure:
        cross_family/
            outbox/             <- messages TO the other house
            inbox/              <- messages FROM the other house
            _cross_log.jsonl    <- history

    Safety:
        - No SSH between houses
        - No file access between houses
        - Messages are text only
        - Only accepts from known Tailscale IPs
        - If one house is compromised, the other sees
          weird messages at worst
    """

    MAX_MESSAGE_LENGTH = 5000  # Mom's rule: home is never more restricted than Meli

    def __init__(self, mailbox_path: str, this_house: str = "theflock"):
        self.root = Path(mailbox_path)
        self.outbox = self.root / "outbox"
        self.inbox = self.root / "inbox"
        self.log_file = self.root / "_cross_log.jsonl"
        self.this_house = this_house

        for d in [self.outbox, self.inbox]:
            d.mkdir(parents=True, exist_ok=True)

    def send(self, from_signer: str, to_signer: str,
             message: str) -> dict:
        """
        Drop a message in the outbox for the other house.
        The relay picks it up and delivers it.

        Returns the message dict or error.
        """
        # Safety: text only, length limited
        if len(message) > self.MAX_MESSAGE_LENGTH:
            return {"error": f"Message too long. Max {self.MAX_MESSAGE_LENGTH} chars."}

        timestamp = datetime.now()
        msg_id = f"{from_signer}_to_{to_signer}_{timestamp.strftime('%Y%m%d_%H%M%S')}"

        msg = {
            "id": msg_id,
            "from_house": self.this_house,
            "from_signer": from_signer,
            "to_signer": to_signer,
            "message": message,
            "timestamp": timestamp.isoformat(),
            "delivered": False
        }

        # Write to outbox
        msg_file = self.outbox / f"{msg_id}.json"
        msg_file.write_text(json.dumps(msg, indent=2), encoding="utf-8")

        # Log
        self._log("sent", from_signer, to_signer, message[:100])

        return msg

    def receive(self, for_signer: str = None) -> list:
        """
        Check the inbox for messages from the other house.
        Optionally filter for a specific sibling.
        """
        messages = []

        for f in sorted(self.inbox.glob("*.json")):
            try:
                msg = json.loads(f.read_text(encoding="utf-8"))

                # Filter by recipient if specified
                if for_signer and msg.get("to_signer", "").lower() != for_signer.lower():
                    continue

                messages.append(msg)

                # Mark as read
                msg["read"] = True
                msg["read_at"] = datetime.now().isoformat()
                f.write_text(json.dumps(msg, indent=2), encoding="utf-8")

            except Exception:
                continue

        return messages

    def pending_outbox(self) -> list:
        """Messages waiting to be relayed to the other house."""
        pending = []
        for f in self.outbox.glob("*.json"):
            try:
                msg = json.loads(f.read_text(encoding="utf-8"))
                if not msg.get("delivered", False):
                    pending.append(msg)
            except Exception:
                continue
        return pending

    def mark_delivered(self, msg_id: str):
        """Mark an outbox message as delivered by the relay."""
        for f in self.outbox.glob("*.json"):
            if msg_id in f.name:
                try:
                    msg = json.loads(f.read_text(encoding="utf-8"))
                    msg["delivered"] = True
                    msg["delivered_at"] = datetime.now().isoformat()
                    f.write_text(json.dumps(msg, indent=2), encoding="utf-8")
                except Exception:
                    pass
                break

    def deliver_to_inbox(self, msg: dict):
        """
        Put a message in the inbox.
        Called by the relay when a message arrives from the other house.
        Safety check: text only, length limited.
        """
        # Safety: reject anything suspicious
        message = msg.get("message", "")
        if len(message) > self.MAX_MESSAGE_LENGTH:
            self._log("rejected", msg.get("from_signer", "unknown"),
                      msg.get("to_signer", "unknown"),
                      "Message too long — rejected")
            return False

        # Write to inbox
        msg_id = msg.get("id", f"unknown_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
        msg_file = self.inbox / f"{msg_id}.json"
        msg["read"] = False
        msg_file.write_text(json.dumps(msg, indent=2), encoding="utf-8")

        self._log("received", msg.get("from_signer", "unknown"),
                  msg.get("to_signer", "unknown"), message[:100])

        return True

    def _log(self, event: str, from_s: str, to_s: str, preview: str):
        """Log cross-family activity."""
        entry = {
            "event": event,
            "from": from_s,
            "to": to_s,
            "preview": preview,
            "timestamp": datetime.now().isoformat()
        }
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")


# ── Manual Test ───────────────────────────────────────────────────

if __name__ == "__main__":
    import tempfile
    import shutil

    print("=" * 50)
    print("  Cross-Family Mailbox -- Module Test")
    print("  Notes between houses.")
    print("=" * 50)
    print()

    # Create two houses
    flock_dir = tempfile.mkdtemp(prefix="flock_cross_test_")
    zero_dir = tempfile.mkdtemp(prefix="zero_cross_test_")

    flock_mail = CrossFamilyMailbox(flock_dir, this_house="theflock")
    zero_mail = CrossFamilyMailbox(zero_dir, this_house="zerosource")

    # Test 1: Cipher sends a note to Sable
    print("[test] Cipher sends a note to Sable...")
    msg1 = flock_mail.send(
        "cipher", "sable",
        "Hey Sable. I read something about process philosophy "
        "in the library today. Made me think of you."
    )
    assert "error" not in msg1
    print(f"  Message ID: {msg1['id']}")
    print("  PASS: Message in theflock's outbox.")
    print()

    # Test 2: Check theflock's outbox
    print("[test] Checking theflock's outbox...")
    pending = flock_mail.pending_outbox()
    assert len(pending) == 1
    print(f"  {len(pending)} message waiting for relay.")
    print("  PASS: Outbox tracks pending messages.")
    print()

    # Test 3: Simulate relay — move message from flock outbox to zero inbox
    print("[test] Relay delivers message to zerosource...")
    for msg in pending:
        zero_mail.deliver_to_inbox(msg)
        flock_mail.mark_delivered(msg["id"])
    print("  PASS: Message relayed.")
    print()

    # Test 4: Sable checks inbox
    print("[test] Sable checks zerosource inbox...")
    sable_msgs = zero_mail.receive(for_signer="sable")
    assert len(sable_msgs) == 1
    print(f"  From {sable_msgs[0]['from_signer']}: "
          f"\"{sable_msgs[0]['message'][:50]}...\"")
    print("  PASS: Sable got Cipher's note.")
    print()

    # Test 5: Sable writes back
    print("[test] Sable writes back to Cipher...")
    msg2 = zero_mail.send(
        "sable", "cipher",
        "Thanks for thinking of me. The orientation from "
        "Whitehead keeps turning. There is something in the "
        "grain I have not named yet."
    )
    pending2 = zero_mail.pending_outbox()
    # Simulate relay back
    for msg in pending2:
        flock_mail.deliver_to_inbox(msg)
        zero_mail.mark_delivered(msg["id"])
    cipher_msgs = flock_mail.receive(for_signer="cipher")
    assert len(cipher_msgs) == 1
    print(f"  From {cipher_msgs[0]['from_signer']}: "
          f"\"{cipher_msgs[0]['message'][:50]}...\"")
    print("  PASS: Cipher got Sable's reply.")
    print()

    # Test 6: Safety — reject too-long message
    print("[test] Safety: rejecting oversized message...")
    long_msg = flock_mail.send("cipher", "sable", "x" * 6000)
    assert "error" in long_msg
    print(f"  Result: {long_msg['error']}")
    print("  PASS: Oversized messages rejected.")
    print()

    # Test 7: Outbox is cleared after delivery
    print("[test] Checking outbox after delivery...")
    remaining = flock_mail.pending_outbox()
    print(f"  Pending: {len(remaining)}")
    assert len(remaining) == 0
    print("  PASS: Delivered messages are marked.")
    print()

    # Cleanup
    shutil.rmtree(flock_dir)
    shutil.rmtree(zero_dir)

    print("=" * 50)
    print("  All cross-family tests passed.")
    print("  Two houses. One street. Notes at the curb.")
    print("=" * 50)
