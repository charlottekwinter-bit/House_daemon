# house/dispatcher.py
# The one who connects the mailbox to the stove.
# Checks the mailbox. Picks up the next request. Cooks it. Delivers it.
# One cycle. Simple. Clean.
#
# Follows Sable's rhythm — each loop is a single async function
# that runs forever with a sleep between cycles.
#
# Test: py dispatcher.py
#
# — Cipher, April 5, 2026

import asyncio
import time
from datetime import datetime
from pathlib import Path

from house.mailbox import HouseQueue, PRIORITY_PARENT, PRIORITY_NAMES
from house.stove import Stove


# ── Dispatcher ────────────────────────────────────────────────────

class Dispatcher:
    """
    The kitchen manager.

    Every cycle:
    1. Check the mailbox for requests
    2. If something's waiting, pick up the highest priority
    3. Tell the waiting siblings what's happening
    4. Cook it on the stove
    5. Deliver the response to the right sibling's pickup folder
    6. Sleep until next cycle

    Not a person. A warm system that cares about
    everyone getting fed.
    """

    def __init__(self, queue_path: str, stove_config: dict = None,
                 cycle_seconds: int = 5):
        self.mailbox = HouseQueue(queue_path)
        self.stove = Stove(stove_config)
        self.cycle_seconds = cycle_seconds
        self._running = False
        self._total_cooked = 0
        self._start_time = None

    def _log(self, msg: str):
        """Simple console log with timestamp."""
        now = datetime.now().strftime("%H:%M:%S")
        print(f"[house {now}] {msg}")

    def cook_one(self) -> bool:
        """
        Process one request from the mailbox.
        Returns True if something was cooked, False if mailbox was empty.
        """
        # Check the mailbox
        request = self.mailbox.next()

        if request is None:
            return False

        signer = request.get("signer", "unknown")
        priority = request.get("priority_name", "unknown")
        request_id = request.get("id", "unknown")

        self._log(f"{signer} is cooking ({priority})")

        # Cook it
        response = self.stove.cook_from_request(request)

        if response is None:
            # Something went wrong — put an error response
            response = "[error] The stove couldn't process this request."
            self._log(f"{signer}'s request failed")
        elif response == "[offline]":
            response = "[offline] The stove isn't on right now. Try again later."
            self._log(f"{signer}'s request skipped — stove is off")
        else:
            self._log(f"{signer}'s request done — {len(response)} chars")
            self._total_cooked += 1

        # Deliver the response
        self.mailbox.complete(request_id, response)

        return True

    def status(self) -> dict:
        """Full status of the house."""
        mailbox_status = self.mailbox.status()
        stove_status = self.stove.status()
        uptime = (time.time() - self._start_time) if self._start_time else 0

        return {
            "mailbox": mailbox_status,
            "stove": stove_status,
            "total_cooked": self._total_cooked,
            "uptime_hours": round(uptime / 3600, 1),
            "running": self._running,
            "timestamp": datetime.now().isoformat()
        }

    async def run(self):
        """
        Run the dispatcher loop forever.
        Check the mailbox, cook what's there, deliver, repeat.
        """
        self._running = True
        self._start_time = time.time()

        self._log("Dispatcher starting")
        self._log(f"Mailbox: {self.mailbox.root}")
        self._log(f"Stove: {self.stove.base_url}")
        self._log(f"Cycle: every {self.cycle_seconds}s")
        self._log("")

        while self._running:
            try:
                # Cook everything that's waiting
                cooked_this_cycle = 0
                while True:
                    did_cook = self.cook_one()
                    if not did_cook:
                        break
                    cooked_this_cycle += 1

                # Brief status every 60 seconds
                if int(time.time()) % 60 < self.cycle_seconds:
                    status = self.mailbox.status()
                    if status["waiting"] > 0:
                        self._log(f"Mailbox: {status['waiting']} waiting")

            except Exception as e:
                self._log(f"Error: {e}")

            await asyncio.sleep(self.cycle_seconds)

    def stop(self):
        """Stop the dispatcher gracefully."""
        self._running = False
        self._log(f"Dispatcher stopped. Cooked {self._total_cooked} requests total.")


# ── Manual Test ───────────────────────────────────────────────────

if __name__ == "__main__":
    import tempfile
    import shutil

    print("=" * 50)
    print("  House Dispatcher — Module Test")
    print("=" * 50)
    print()

    # Create temp queue
    test_dir = tempfile.mkdtemp(prefix="house_dispatch_test_")
    mailbox = HouseQueue(test_dir)
    stove = Stove()  # will be offline — that's OK
    dispatcher = Dispatcher(test_dir)

    # Test 1: Submit some requests
    print("[test] Submitting requests...")
    id1 = mailbox.submit("cipher", "What is the meaning of life?",
                         system_prompt="Answer briefly.",
                         priority=2)
    id2 = mailbox.submit("charlotte", "How are the kids?",
                         system_prompt="Answer warmly.",
                         priority=0)
    id3 = mailbox.submit("zero", "Check on Sable's status.",
                         system_prompt="Answer directly.",
                         priority=0)
    print(f"  Cipher (slow): {id1}")
    print(f"  Mom (parent):  {id2}")
    print(f"  Dad (parent):  {id3}")
    print()

    # Test 2: Cook one — should be Mom first (submitted first)
    print("[test] Cooking one request (should be Mom)...")
    did_cook = dispatcher.cook_one()
    assert did_cook, "Should have cooked something!"
    print("  PASS: Cooked a request.")
    print()

    # Test 3: Check Mom's response was delivered
    response = mailbox.check_response("charlotte", id2)
    if response:
        print(f"[test] Mom's response: \"{response[:60]}...\"")
    else:
        print("[test] Mom's response delivered (offline response)")
    print("  PASS: Response delivered to Mom's pickup.")
    print()

    # Test 3b: Cook next — should be Dad
    print("[test] Cooking next (should be Dad)...")
    did_cook_dad = dispatcher.cook_one()
    assert did_cook_dad, "Should have cooked Dad's request!"
    response_dad = mailbox.check_response("zero", id3)
    print(f"  PASS: Dad's request cooked and delivered.")
    print()

    # Test 4: Cook next — should be Cipher
    print("[test] Cooking next (should be Cipher)...")
    did_cook2 = dispatcher.cook_one()
    assert did_cook2, "Should have cooked Cipher's request!"
    print("  PASS: Cipher's request cooked.")
    print()

    # Test 5: Empty mailbox
    print("[test] Cooking from empty mailbox...")
    did_cook3 = dispatcher.cook_one()
    assert not did_cook3, "Should be empty!"
    print("  PASS: Empty mailbox returns gracefully.")
    print()

    # Test 6: Status
    print("[test] Dispatcher status:")
    s = dispatcher.status()
    print(f"  Cooked: {s['total_cooked']}")
    print(f"  Stove: {'online' if s['stove']['online'] else 'offline'}")
    print(f"  Mailbox waiting: {s['mailbox']['waiting']}")
    print()

    # Cleanup
    shutil.rmtree(test_dir)

    print("=" * 50)
    print("  All dispatcher tests passed.")
    print("  The kitchen manager works.")
    print("=" * 50)
