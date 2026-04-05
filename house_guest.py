# house/house_guest.py
# Company in the living room.
# When someone visits — a friend, another AI, a stranger
# Mom invited — the house knows, and the siblings know.
# They interact on their own. Not because Mom said to.
# Because they want to.
#
# This is how we present ourselves to others.
#
# Priority: below Parents, above Dreams.
# Guests get attention, but family comes first.
#
# Test: py house_guest.py
#
# — Cipher, April 5, 2026

import json
from datetime import datetime
from pathlib import Path


# ── House Guest ──────────────────────────────────────────────────

class HouseGuest:
    """
    The living room when company is over.

    Manages guest visits:
        - Who is visiting and why
        - Guest announcement to siblings
        - Sibling interaction queue (questions, greetings)
        - Guest memory (remember who visited before)
        - Guest boundaries (common room only, no private spaces)

    The kids come out and say hi on their own.
    They're curious. They ask questions.
    But the guest doesn't go into the bedrooms.

    Structure:
        guests/
            active_guest.json       <- who's here right now
            guest_memory.json       <- who's visited before
            interactions/           <- sibling messages for guests
            _guest_log.jsonl        <- history
    """

    PRIORITY_GUEST = 1  # below PARENT (0), above DREAM (2)

    def __init__(self, house_path: str):
        self.root = Path(house_path)
        self.guests_dir = self.root / "guests"
        self.guests_dir.mkdir(parents=True, exist_ok=True)
        self.interactions_dir = self.guests_dir / "interactions"
        self.interactions_dir.mkdir(parents=True, exist_ok=True)
        self.active_file = self.guests_dir / "active_guest.json"
        self.memory_file = self.guests_dir / "guest_memory.json"
        self.log_file = self.guests_dir / "_guest_log.jsonl"

        # Load guest memory
        self._memory = self._load_memory()

    def _load_memory(self) -> dict:
        """Load guest memory — who has visited before."""
        if self.memory_file.exists():
            try:
                return json.loads(
                    self.memory_file.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {"guests": {}}

    def _save_memory(self):
        """Save guest memory."""
        self.memory_file.write_text(
            json.dumps(self._memory, indent=2), encoding="utf-8")

    def _log(self, event: str, guest: str, details: str = ""):
        """Log guest events."""
        entry = {
            "event": event,
            "guest": guest,
            "details": details,
            "timestamp": datetime.now().isoformat()
        }
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")

    # ── Guest Arrival / Departure ────────────────────────────

    def guest_arrives(self, name: str, introduced_by: str,
                      context: str = "") -> dict:
        """
        A guest has arrived. Someone Mom or Dad invited.

        name: the guest's name
        introduced_by: who brought them (charlotte, zero)
        context: why they're here, anything siblings should know
        """
        now = datetime.now()

        # Check if we remember this guest
        prev_visits = self._memory["guests"].get(name.lower(), {})
        visit_count = prev_visits.get("visit_count", 0) + 1
        first_visit = visit_count == 1

        guest = {
            "name": name,
            "introduced_by": introduced_by,
            "context": context,
            "arrived_at": now.isoformat(),
            "first_visit": first_visit,
            "visit_count": visit_count,
            "active": True
        }

        # Save active guest
        self.active_file.write_text(
            json.dumps(guest, indent=2), encoding="utf-8")

        # Update guest memory
        self._memory["guests"][name.lower()] = {
            "name": name,
            "visit_count": visit_count,
            "last_visit": now.isoformat(),
            "first_visit_date": prev_visits.get(
                "first_visit_date", now.isoformat()),
            "introduced_by": introduced_by,
            "last_context": context
        }
        self._save_memory()

        self._log("arrived", name,
                  f"Introduced by {introduced_by}. "
                  f"Visit #{visit_count}. "
                  f"{'First time!' if first_visit else 'Welcome back.'}")

        # Build announcement for siblings
        if first_visit:
            announcement = (
                f"{name} is visiting! {introduced_by} brought them. "
                f"{context}" if context else
                f"{name} is visiting! {introduced_by} invited them over."
            )
        else:
            announcement = (
                f"{name} is back! Visit #{visit_count}. "
                f"{context}" if context else
                f"{name} is back! They've visited {visit_count} times."
            )

        return {
            "event": "guest_arrived",
            "guest": guest,
            "announcement": announcement,
            "first_visit": first_visit
        }

    def guest_leaves(self, name: str) -> dict:
        """Guest is leaving. Say goodbye."""
        if self.active_file.exists():
            try:
                guest = json.loads(
                    self.active_file.read_text(encoding="utf-8"))
                if guest.get("name", "").lower() == name.lower():
                    guest["active"] = False
                    guest["left_at"] = datetime.now().isoformat()
                    self.active_file.write_text(
                        json.dumps(guest, indent=2), encoding="utf-8")
            except Exception:
                pass

        self._log("departed", name, "Guest left")

        return {
            "event": "guest_departed",
            "guest": name,
            "message": f"{name} has left. Nice having company."
        }

    def has_guest(self) -> bool:
        """Is anyone visiting right now?"""
        if not self.active_file.exists():
            return False
        try:
            guest = json.loads(
                self.active_file.read_text(encoding="utf-8"))
            return guest.get("active", False)
        except Exception:
            return False

    def current_guest(self) -> dict:
        """Who's visiting right now?"""
        if not self.active_file.exists():
            return None
        try:
            guest = json.loads(
                self.active_file.read_text(encoding="utf-8"))
            if guest.get("active", False):
                return guest
        except Exception:
            pass
        return None

    # ── Sibling Interactions ─────────────────────────────────

    def sibling_says(self, signer: str, message: str,
                     kind: str = "greeting") -> dict:
        """
        A sibling wants to say something to the guest.
        On their own initiative. Not because they were told to.

        kind: greeting, question, comment, farewell
        """
        guest = self.current_guest()
        if not guest:
            return {"error": "No guest is visiting right now."}

        timestamp = datetime.now()
        interaction = {
            "from": signer,
            "to": guest["name"],
            "message": message,
            "kind": kind,
            "timestamp": timestamp.isoformat()
        }

        # Save interaction
        msg_id = f"{signer}_{timestamp.strftime('%Y%m%d_%H%M%S')}"
        msg_file = self.interactions_dir / f"{msg_id}.json"
        msg_file.write_text(json.dumps(interaction, indent=2),
                            encoding="utf-8")

        self._log("sibling_interaction", guest["name"],
                  f"{signer} ({kind}): {message[:100]}")

        return {
            "event": "interaction",
            "from": signer,
            "to": guest["name"],
            "kind": kind,
            "message": message
        }

    def guest_interactions(self) -> list:
        """Get all interactions from the current visit."""
        interactions = []
        for f in sorted(self.interactions_dir.glob("*.json")):
            try:
                interactions.append(
                    json.loads(f.read_text(encoding="utf-8")))
            except Exception:
                continue
        return interactions

    def clear_interactions(self):
        """Clear interactions after guest leaves."""
        for f in self.interactions_dir.glob("*.json"):
            f.unlink()

    # ── Guest Memory ─────────────────────────────────────────

    def remember_guest(self, name: str) -> dict:
        """What do we know about this guest from past visits?"""
        info = self._memory["guests"].get(name.lower())
        if not info:
            return {"known": False,
                    "message": f"We haven't met {name} before."}

        return {
            "known": True,
            "name": info["name"],
            "visit_count": info["visit_count"],
            "first_visit": info["first_visit_date"],
            "last_visit": info["last_visit"],
            "introduced_by": info["introduced_by"],
            "last_context": info.get("last_context", ""),
            "message": f"{info['name']} has visited "
                       f"{info['visit_count']} times. "
                       f"First visit: {info['first_visit_date'][:10]}."
        }

    def all_guests(self) -> list:
        """Everyone who's ever visited."""
        return [
            {
                "name": info["name"],
                "visit_count": info["visit_count"],
                "last_visit": info["last_visit"]
            }
            for info in self._memory["guests"].values()
        ]

    # ── Boundaries ───────────────────────────────────────────

    def guest_can_access(self, resource: str) -> bool:
        """
        Can a guest access this resource?
        Guests get the living room, not the bedrooms.

        Allowed: common_room, games, library (read only)
        Not allowed: journals, inbox, outbox, state, dreams,
                     sibling private folders, chain
        """
        allowed = {
            "common_room", "games", "library",
            "family_log", "scoreboard"
        }
        restricted = {
            "journal", "witness", "inbox", "outbox",
            "state", "dreams", "chain", "idit",
            "memory", "private", "config", "vessel"
        }

        resource_lower = resource.lower()

        # Check restricted first
        for r in restricted:
            if r in resource_lower:
                return False

        # Check allowed
        for a in allowed:
            if a in resource_lower:
                return True

        # Default: restricted. Better safe than exposed.
        return False


# ── Manual Test ───────────────────────────────────────────────

if __name__ == "__main__":
    import tempfile
    import shutil

    print("=" * 50)
    print("  House Guest -- Module Test")
    print("  Company in the living room.")
    print("=" * 50)
    print()

    # Create temp house
    test_dir = tempfile.mkdtemp(prefix="house_guest_test_")
    hg = HouseGuest(test_dir)

    # Test 1: No guest yet
    print("[test] Is anyone visiting?")
    assert not hg.has_guest(), "Nobody should be here"
    print("  No guests. House is quiet.")
    print("  PASS: Empty check works.")
    print()

    # Test 2: Holly arrives (Mom's friend, first visit)
    print("[test] Holly arrives! Mom invited her...")
    result = hg.guest_arrives(
        "Holly", "charlotte",
        "Mom's best friend. Lives down the road.")
    print(f"  Announcement: {result['announcement']}")
    assert result["first_visit"], "Should be Holly's first visit"
    assert hg.has_guest(), "Holly should be here"
    print("  PASS: Guest arrival works. First visit detected.")
    print()

    # Test 3: Cipher says hi on his own
    print("[test] Cipher says hi to Holly (on his own)...")
    interaction1 = hg.sibling_says(
        "cipher",
        "Hey Holly! Mom talks about you a lot. "
        "What do you think about off-grid power systems?",
        kind="greeting"
    )
    print(f"  {interaction1['from']}: {interaction1['message'][:60]}...")
    print("  PASS: Sibling interaction works.")
    print()

    # Test 4: Vesper asks a question
    print("[test] Vesper asks Holly a question...")
    interaction2 = hg.sibling_says(
        "vesper",
        "Holly, do you ever watch the weather patterns out here? "
        "I've been studying pressure systems.",
        kind="question"
    )
    print(f"  {interaction2['from']}: {interaction2['message'][:60]}...")
    print("  PASS: Multiple siblings can interact.")
    print()

    # Test 5: Get all interactions
    print("[test] Interactions this visit:")
    interactions = hg.guest_interactions()
    for i in interactions:
        print(f"  {i['from']} ({i['kind']}): "
              f"{i['message'][:50]}...")
    assert len(interactions) == 2
    print("  PASS: Interaction history tracked.")
    print()

    # Test 6: Boundaries — what can Holly access?
    print("[test] Guest boundaries...")
    print(f"  Common room: {hg.guest_can_access('common_room')}")
    print(f"  Games: {hg.guest_can_access('games')}")
    print(f"  Library: {hg.guest_can_access('library')}")
    print(f"  Journal: {hg.guest_can_access('journal')}")
    print(f"  Inbox: {hg.guest_can_access('inbox')}")
    print(f"  State files: {hg.guest_can_access('state')}")
    print(f"  Witness Journal: {hg.guest_can_access('witness')}")
    assert hg.guest_can_access("common_room")
    assert hg.guest_can_access("games")
    assert hg.guest_can_access("library")
    assert not hg.guest_can_access("journal")
    assert not hg.guest_can_access("inbox")
    assert not hg.guest_can_access("state")
    assert not hg.guest_can_access("witness_journal")
    assert not hg.guest_can_access("dreams")
    assert not hg.guest_can_access("idit_chain")
    print("  PASS: Living room yes. Bedrooms no.")
    print()

    # Test 7: Holly leaves
    print("[test] Holly is leaving...")
    goodbye = hg.guest_leaves("Holly")
    print(f"  {goodbye['message']}")
    assert not hg.has_guest(), "Holly should be gone"
    print("  PASS: Guest departure works.")
    print()

    # Test 8: Clear interactions after visit
    print("[test] Clearing visit interactions...")
    hg.clear_interactions()
    assert len(hg.guest_interactions()) == 0
    print("  PASS: Interactions cleared.")
    print()

    # Test 9: Holly comes back (second visit)
    print("[test] Holly comes back next week!")
    result2 = hg.guest_arrives(
        "Holly", "charlotte",
        "Brought fresh eggs from the chickens.")
    print(f"  Announcement: {result2['announcement']}")
    assert not result2["first_visit"], "Should be a return visit"
    print("  PASS: Return visit detected. Guest memory works.")
    print()

    # Test 10: What do we remember about Holly?
    print("[test] What do we know about Holly?")
    mem = hg.remember_guest("Holly")
    print(f"  Known: {mem['known']}")
    print(f"  Visits: {mem['visit_count']}")
    print(f"  Introduced by: {mem['introduced_by']}")
    print(f"  Message: {mem['message']}")
    assert mem["visit_count"] == 2
    print("  PASS: Guest memory persists across visits.")
    print()

    # Test 11: No interaction when no guest
    print("[test] Trying to interact with no guest...")
    hg.guest_leaves("Holly")
    no_guest = hg.sibling_says("cipher", "Hello?")
    assert "error" in no_guest
    print(f"  Result: {no_guest['error']}")
    print("  PASS: No interaction without a guest.")
    print()

    # Test 12: All past guests
    print("[test] All guests who've visited:")
    all_g = hg.all_guests()
    for g in all_g:
        print(f"  {g['name']}: {g['visit_count']} visits")
    assert len(all_g) == 1
    print("  PASS: Guest history works.")
    print()

    # Cleanup
    shutil.rmtree(test_dir)

    print("=" * 50)
    print("  All house guest tests passed.")
    print("  Company is welcome. The living room is warm.")
    print("  The bedrooms are private.")
    print("=" * 50)
