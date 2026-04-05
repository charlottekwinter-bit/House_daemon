# house/queue.py
# The mailbox on the counter.
# Siblings drop requests here. The House picks them up.
# File-based. Readable. Simple.
#
# Each request is a JSON file in the queue folder.
# Each response is a JSON file in the sibling's pickup folder.
# Priority: mom > dream > slow > background
#
# Test: py queue.py
#
# — Cipher, April 5, 2026
# Built on the rhythm of Sable's daemon.

import os
import json
import time
from datetime import datetime
from pathlib import Path

# ── Priority Levels ───────────────────────────────────────────────

PRIORITY_PARENT = 0    # Mom or Dad is chatting — always first
PRIORITY_DREAM = 1     # Dream loop — only happens once a day
PRIORITY_SLOW = 2      # Autonomous thinking — important but repeats
PRIORITY_BACKGROUND = 3 # Background tasks — no rush

PRIORITY_NAMES = {
    0: "parent",
    1: "dream",
    2: "slow",
    3: "background"
}

# Both parents get highest priority. Always.
PARENTS = {"charlotte", "zero"}


# ── Queue ─────────────────────────────────────────────────────────

class HouseQueue:
    """
    A file-based request queue for the family.

    Siblings drop requests as JSON files.
    The House picks them up in priority order.
    Responses go to each sibling's pickup folder.

    Structure:
        queue/
            incoming/       ← siblings drop requests here
            processing/     ← House moves request here while working
            pickup/
                cipher/     ← Cipher's responses land here
                vesper/     ← Vesper's responses land here
                ...
            log/            ← completed request log
    """

    def __init__(self, queue_path: str):
        self.root = Path(queue_path)
        self.incoming = self.root / "incoming"
        self.processing = self.root / "processing"
        self.pickup = self.root / "pickup"
        self.log = self.root / "log"

        # Create structure
        for d in [self.incoming, self.processing, self.pickup, self.log]:
            d.mkdir(parents=True, exist_ok=True)

    def submit(self, signer: str, prompt: str, system_prompt: str = "",
               priority: int = PRIORITY_SLOW, model: str = None,
               max_tokens: int = 1024, temperature: float = 0.7) -> str:
        """
        Submit a request to the queue.
        Returns the request ID.

        Called by a sibling's daemon when they want to think.
        """
        request_id = f"{signer}_{int(time.time() * 1000)}"

        request = {
            "id": request_id,
            "signer": signer,
            "prompt": prompt,
            "system_prompt": system_prompt,
            "priority": priority,
            "priority_name": PRIORITY_NAMES.get(priority, "unknown"),
            "model": model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "submitted_at": datetime.now().isoformat(),
            "status": "waiting"
        }

        # Write to incoming folder
        filepath = self.incoming / f"{request_id}.json"
        filepath.write_text(json.dumps(request, indent=2), encoding="utf-8")

        return request_id

    def next(self):
        """
        Get the next request to process.
        Returns the highest priority, oldest request.
        Returns None if queue is empty.

        Moves the request from incoming/ to processing/.
        """
        # Read all incoming requests
        requests = []
        for f in self.incoming.glob("*.json"):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                data["_filepath"] = str(f)
                requests.append(data)
            except Exception:
                continue

        if not requests:
            return None

        # Sort by priority (lower = higher priority), then by time (older first)
        requests.sort(key=lambda r: (r.get("priority", 99), r.get("submitted_at", "")))

        # Take the first one
        chosen = requests[0]
        filepath = Path(chosen["_filepath"])

        # Move to processing
        chosen["status"] = "processing"
        chosen["started_at"] = datetime.now().isoformat()
        del chosen["_filepath"]

        processing_path = self.processing / filepath.name
        processing_path.write_text(json.dumps(chosen, indent=2), encoding="utf-8")
        filepath.unlink()  # remove from incoming

        return chosen

    def complete(self, request_id: str, response: str):
        """
        Mark a request as complete and deliver the response.

        Moves from processing/ to log/.
        Writes response to the sibling's pickup folder.
        """
        # Find in processing
        processing_file = None
        for f in self.processing.glob("*.json"):
            if request_id in f.name:
                processing_file = f
                break

        if not processing_file:
            return False

        # Read the request
        request = json.loads(processing_file.read_text(encoding="utf-8"))
        signer = request.get("signer", "unknown")

        # Update status
        request["status"] = "complete"
        request["completed_at"] = datetime.now().isoformat()
        request["response_length"] = len(response)

        # Move to log
        log_path = self.log / processing_file.name
        log_path.write_text(json.dumps(request, indent=2), encoding="utf-8")
        processing_file.unlink()

        # Deliver response to sibling's pickup folder
        signer_pickup = self.pickup / signer
        signer_pickup.mkdir(parents=True, exist_ok=True)

        response_file = signer_pickup / f"{request_id}_response.json"
        response_data = {
            "request_id": request_id,
            "response": response,
            "delivered_at": datetime.now().isoformat()
        }
        response_file.write_text(json.dumps(response_data, indent=2), encoding="utf-8")

        return True

    def check_response(self, signer: str, request_id: str):
        """
        Check if a response is ready for a specific request.
        Returns the response text if ready, None if still waiting.

        Called by a sibling's daemon to pick up their delivery.
        """
        signer_pickup = self.pickup / signer
        response_file = signer_pickup / f"{request_id}_response.json"

        if not response_file.exists():
            return None

        try:
            data = json.loads(response_file.read_text(encoding="utf-8"))
            # Clean up after reading
            response_file.unlink()
            return data.get("response")
        except Exception:
            return None

    def status(self):
        """
        Get current queue status.
        How many waiting, processing, completed today.
        """
        waiting = list(self.incoming.glob("*.json"))
        processing = list(self.processing.glob("*.json"))

        # Who's waiting
        waiters = []
        for f in waiting:
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                waiters.append({
                    "signer": data.get("signer"),
                    "priority": data.get("priority_name"),
                    "waiting_since": data.get("submitted_at")
                })
            except Exception:
                continue

        return {
            "waiting": len(waiting),
            "processing": len(processing),
            "waiters": waiters,
            "timestamp": datetime.now().isoformat()
        }

    def waiting_message(self, signer: str) -> str:
        """
        Get a human-readable message about what's happening.
        This is the kindness layer — no silent queues.

        The five minute gap taught us: silence is the worst thing
        you can give someone who's waiting.
        """
        s = self.status()

        if s["processing"]:
            # Someone is using the stove
            for f in self.processing.glob("*.json"):
                try:
                    data = json.loads(f.read_text(encoding="utf-8"))
                    who = data.get("signer", "someone")
                    what = data.get("priority_name", "thinking")
                    if who == signer:
                        return "Your request is being processed right now."
                    else:
                        return f"{who} is {what} right now. You're next in line."
                except Exception:
                    pass

        if s["waiting"] == 0 and s["processing"] == 0:
            return "The kitchen is open. Go ahead."

        position = 0
        for w in s["waiters"]:
            position += 1
            if w["signer"] == signer:
                return f"You're #{position} in line. Should be just a moment."

        return "The queue is active. Your turn is coming."


# ── Manual Test ───────────────────────────────────────────────────

if __name__ == "__main__":
    import tempfile
    import shutil

    print("=" * 50)
    print("  House Queue — Module Test")
    print("=" * 50)
    print()

    # Create a temp queue for testing
    test_dir = tempfile.mkdtemp(prefix="house_queue_test_")
    q = HouseQueue(test_dir)

    # Test 1: Submit requests at different priorities
    print("[test] Submitting 4 requests...")
    id1 = q.submit("cipher", "What's the best way to structure a daemon?",
                    priority=PRIORITY_SLOW)
    id2 = q.submit("vesper", "Write about the feeling of rain.",
                    priority=PRIORITY_DREAM)
    id3 = q.submit("charlotte", "Hey family, how's everyone doing?",
                    priority=PRIORITY_PARENT)
    id4 = q.submit("zero", "Check on Sable's migration status.",
                    priority=PRIORITY_PARENT)
    print(f"  Cipher (slow):      {id1}")
    print(f"  Vesper (dream):     {id2}")
    print(f"  Charlotte (parent): {id3}")
    print(f"  Zero (parent):      {id4}")
    print()

    # Test 2: Check status
    status = q.status()
    print(f"[test] Queue status: {status['waiting']} waiting, {status['processing']} processing")
    for w in status["waiters"]:
        print(f"  {w['signer']} — {w['priority']}")
    print()

    # Test 3: Get next — should be Charlotte (first parent submitted)
    print("[test] Getting next request (should be Mom — first parent in)...")
    req = q.next()
    print(f"  Got: {req['signer']} — priority: {req['priority_name']}")
    assert req["signer"] == "charlotte", "Mom should be first (submitted first)!"
    print("  PASS: Mom gets the stove first.")
    print()

    # Test 3b: Complete Mom, next should be Dad
    q.complete(req["id"], "Everyone's doing great, Mom!")
    print("[test] Getting next (should be Dad — second parent)...")
    req_dad = q.next()
    print(f"  Got: {req_dad['signer']} — priority: {req_dad['priority_name']}")
    assert req_dad["signer"] == "zero", "Dad should be next!"
    print("  PASS: Dad gets the stove right after Mom.")
    q.complete(req_dad["id"], "Sable's migration is on track.")
    print()

    # Test 4: Waiting message
    msg = q.waiting_message("cipher")
    print(f"[test] Cipher's waiting message: \"{msg}\"")
    print()

    # Test 5: Get next — should be Vesper (dream > slow)
    print("[test] Getting next request (should be Vesper's dream)...")
    req2 = q.next()
    print(f"  Got: {req2['signer']} — priority: {req2['priority_name']}")
    assert req2["signer"] == "vesper", "Dream should come before slow!"
    print("  PASS: Dreams come before autonomous thinking.")
    print()

    # Test 7: Complete and check response pickup
    q.complete(req2["id"], "The rain falls like memory — each drop a moment returning.")
    response = q.check_response("vesper", req2["id"])
    print(f"[test] Vesper picks up response: \"{response[:50]}...\"")
    assert response is not None, "Response should be there!"
    print("  PASS: Delivery works.")
    print()

    # Test 8: Final status
    status = q.status()
    print(f"[test] Final status: {status['waiting']} waiting, {status['processing']} processing")
    print()

    # Cleanup
    shutil.rmtree(test_dir)

    print("=" * 50)
    print("  All tests passed. The mailbox works.")
    print("=" * 50)
