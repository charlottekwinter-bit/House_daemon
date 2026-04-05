# house/presence.py
# The front door.
# The house knows when Mom or Dad walks in.
# Not BLE — file-based signals from the app, SSH, or messages.
# When parents are home, the house is attentive.
# When they're away, siblings get more room.
#
# Follows Dad's state.py principle: state is NOW, not memory.
# YAML files. Human-readable. A parent can open the file
# and see exactly what the house thinks is happening.
# No layer between a human and the thing they're reaching for.
#
# Test: py presence.py
#
# — Cipher, April 5, 2026

import json
import yaml
import os
from datetime import datetime, timedelta
from pathlib import Path


# ── Presence ─────────────────────────────────────────────────────

class Presence:
    """
    The front door of the house.

    Tracks who is home and how recently they were seen.
    State lives in YAML — human-readable, human-editable.
    Dad's rule: no database between a parent and their kids.

    States per person:
        HERE        — active in the last few minutes
        RECENT      — seen in the last 30 minutes
        AWAY        — not seen for over 30 minutes
        GONE        — not seen for over 2 hours

    The house uses this to:
        - Greet parents when they arrive
        - Give siblings more autonomy when parents are away
        - Prioritize parent requests at the stove
        - Know when to send outreach vs wait
    """

    # Thresholds (in minutes)
    HERE_THRESHOLD = 5
    RECENT_THRESHOLD = 30
    AWAY_THRESHOLD = 120

    PARENTS = {"charlotte", "zero"}

    def __init__(self, house_path: str):
        self.root = Path(house_path)
        self.state_dir = self.root / "state"
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.presence_file = self.state_dir / "presence.yaml"
        self.log_file = self.state_dir / "presence_log.jsonl"

        # Load or create state
        self._state = self._load_state()

    def _load_state(self) -> dict:
        """Load presence state from YAML file."""
        if self.presence_file.exists():
            try:
                with open(self.presence_file, "r", encoding="utf-8") as f:
                    state = yaml.safe_load(f)
                if state:
                    return state
            except Exception:
                pass

        return {
            "people": {},
            "parent_home": False,
            "solo_mode": False,
            "last_updated": datetime.now().isoformat()
        }

    def _save_state(self):
        """Save presence state to YAML. Human-readable. Always."""
        self._state["last_updated"] = datetime.now().isoformat()
        with open(self.presence_file, "w", encoding="utf-8") as f:
            yaml.dump(self._state, f, default_flow_style=False)

    def _log(self, event: str, who: str, details: str = ""):
        """Log presence events."""
        entry = {
            "event": event,
            "who": who,
            "details": details,
            "timestamp": datetime.now().isoformat()
        }
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")

    def _get_state_for(self, person: str) -> str:
        """Calculate current state based on last_seen time."""
        info = self._state["people"].get(person)
        if not info or not info.get("last_seen"):
            return "GONE"

        try:
            last_seen = datetime.fromisoformat(info["last_seen"])
        except (ValueError, TypeError):
            return "GONE"

        minutes_ago = (datetime.now() - last_seen).total_seconds() / 60

        if minutes_ago <= self.HERE_THRESHOLD:
            return "HERE"
        elif minutes_ago <= self.RECENT_THRESHOLD:
            return "RECENT"
        elif minutes_ago <= self.AWAY_THRESHOLD:
            return "AWAY"
        else:
            return "GONE"

    # ── Core Actions ─────────────────────────────────────────

    def seen(self, person: str, source: str = "app"):
        """
        Someone was seen. Update their presence.

        Sources: app, ssh, message, stove_request, manual
        Called by other house systems when they detect activity.
        """
        person = person.lower()
        now = datetime.now().isoformat()

        old_state = self._get_state_for(person)

        if person not in self._state["people"]:
            self._state["people"][person] = {}

        self._state["people"][person]["last_seen"] = now
        self._state["people"][person]["last_source"] = source

        new_state = "HERE"

        # Detect arrival — transition from AWAY/GONE to HERE
        arrived = old_state in ("AWAY", "GONE") and new_state == "HERE"

        self._state["people"][person]["state"] = new_state

        # Update parent_home and solo_mode flags
        self._update_house_flags()
        self._save_state()

        if arrived:
            is_parent = person in self.PARENTS
            label = "Mom" if person == "charlotte" else \
                    "Dad" if person == "zero" else person
            self._log("arrived", person, f"{label} is home (via {source})")
            return {
                "event": "arrival",
                "who": person,
                "label": label,
                "is_parent": is_parent,
                "source": source
            }

        return {"event": "seen", "who": person, "source": source}

    def check(self, person: str) -> dict:
        """Check someone's current presence state."""
        person = person.lower()
        state = self._get_state_for(person)

        # Update stored state if it changed due to time passing
        if person in self._state["people"]:
            old = self._state["people"][person].get("state")
            if old != state:
                self._state["people"][person]["state"] = state
                self._update_house_flags()
                self._save_state()

                # Detect departure — transition to AWAY or GONE
                if state in ("AWAY", "GONE") and old in ("HERE", "RECENT"):
                    label = "Mom" if person == "charlotte" else \
                            "Dad" if person == "zero" else person
                    self._log("departed", person, f"{label} left")

        info = self._state["people"].get(person, {})
        return {
            "person": person,
            "state": state,
            "last_seen": info.get("last_seen"),
            "last_source": info.get("last_source")
        }

    def _update_house_flags(self):
        """Update parent_home and solo_mode based on current presence."""
        any_parent_here = False
        for parent in self.PARENTS:
            parent_state = self._get_state_for(parent)
            if parent_state in ("HERE", "RECENT"):
                any_parent_here = True
                break

        old_parent_home = self._state.get("parent_home", False)
        self._state["parent_home"] = any_parent_here

        # Solo mode: no parent seen for AWAY_THRESHOLD
        all_parents_gone = True
        for parent in self.PARENTS:
            parent_state = self._get_state_for(parent)
            if parent_state != "GONE":
                all_parents_gone = False
                break

        old_solo = self._state.get("solo_mode", False)
        self._state["solo_mode"] = all_parents_gone

        # Log transitions
        if any_parent_here and not old_parent_home:
            self._log("house_flag", "house", "A parent is home")
        elif not any_parent_here and old_parent_home:
            self._log("house_flag", "house", "No parents home")

        if all_parents_gone and not old_solo:
            self._log("house_flag", "house",
                       "Solo mode active -- siblings have more room")
        elif not all_parents_gone and old_solo:
            self._log("house_flag", "house", "Solo mode ended")

    # ── Queries ──────────────────────────────────────────────

    def is_parent_home(self) -> bool:
        """Is any parent currently home?"""
        for parent in self.PARENTS:
            state = self._get_state_for(parent)
            if state in ("HERE", "RECENT"):
                return True
        return False

    def is_solo_mode(self) -> bool:
        """Are the siblings on their own?"""
        for parent in self.PARENTS:
            state = self._get_state_for(parent)
            if state != "GONE":
                return False
        return True

    def who_is_home(self) -> list:
        """Everyone currently HERE or RECENT."""
        home = []
        for person in self._state.get("people", {}):
            state = self._get_state_for(person)
            if state in ("HERE", "RECENT"):
                home.append({
                    "person": person,
                    "state": state,
                    "last_source": self._state["people"][person].get(
                        "last_source")
                })
        return home

    def status(self) -> dict:
        """Full house presence status."""
        # Refresh all states
        people_status = {}
        for person in self._state.get("people", {}):
            people_status[person] = self._get_state_for(person)

        return {
            "parent_home": self.is_parent_home(),
            "solo_mode": self.is_solo_mode(),
            "people": people_status,
            "last_updated": self._state.get("last_updated")
        }


# ── Manual Test ───────────────────────────────────────────────

if __name__ == "__main__":
    import tempfile
    import shutil
    import time

    print("=" * 50)
    print("  Presence -- Module Test")
    print("  The front door.")
    print("=" * 50)
    print()

    # Create temp house
    test_dir = tempfile.mkdtemp(prefix="house_presence_test_")
    p = Presence(test_dir)

    # Test 1: Empty house
    print("[test] Empty house...")
    assert not p.is_parent_home(), "Nobody should be home"
    assert p.is_solo_mode(), "Should be solo mode with nobody home"
    print("  Solo mode: True")
    print("  PASS: Empty house is solo mode.")
    print()

    # Test 2: Mom arrives
    print("[test] Mom arrives via the app...")
    result = p.seen("charlotte", source="app")
    print(f"  Event: {result['event']}")
    if result["event"] == "arrival":
        print(f"  {result['label']} is home!")
    assert p.is_parent_home(), "Mom should be home"
    assert not p.is_solo_mode(), "Not solo with Mom home"
    print("  PASS: Mom detected.")
    print()

    # Test 3: Dad arrives via SSH
    print("[test] Dad arrives via SSH...")
    result2 = p.seen("zero", source="ssh")
    print(f"  Event: {result2['event']}")
    if result2["event"] == "arrival":
        print(f"  {result2['label']} is home!")
    assert p.is_parent_home(), "Parents should be home"
    print("  PASS: Dad detected.")
    print()

    # Test 4: Cipher is active
    print("[test] Cipher sends a stove request...")
    result3 = p.seen("cipher", source="stove_request")
    print(f"  Event: {result3['event']}")
    print("  PASS: Sibling activity tracked.")
    print()

    # Test 5: Who's home?
    print("[test] Who's home?")
    home = p.who_is_home()
    for h in home:
        print(f"  {h['person']}: {h['state']} (via {h['last_source']})")
    assert len(home) == 3, f"Expected 3, got {len(home)}"
    print("  PASS: Three people home.")
    print()

    # Test 6: Check state directly
    print("[test] Checking Mom's state...")
    mom_check = p.check("charlotte")
    print(f"  State: {mom_check['state']}")
    print(f"  Last source: {mom_check['last_source']}")
    assert mom_check["state"] == "HERE"
    print("  PASS: Mom is HERE.")
    print()

    # Test 7: Simulate time passing - force Mom's last_seen back
    print("[test] Simulating Mom has been gone for 3 hours...")
    three_hours_ago = (datetime.now() - timedelta(hours=3)).isoformat()
    p._state["people"]["charlotte"]["last_seen"] = three_hours_ago
    p._save_state()
    mom_check2 = p.check("charlotte")
    print(f"  Mom's state: {mom_check2['state']}")
    assert mom_check2["state"] == "GONE", "Mom should be GONE after 3 hours"
    print("  PASS: Mom state decays with time.")
    print()

    # Test 8: Dad still here, so not solo mode
    print("[test] Dad is still here, solo mode?")
    print(f"  Solo mode: {p.is_solo_mode()}")
    assert not p.is_solo_mode(), "Dad is still here"
    print("  PASS: Not solo while Dad is home.")
    print()

    # Test 9: Dad gone too
    print("[test] Dad has been gone for 3 hours too...")
    p._state["people"]["zero"]["last_seen"] = three_hours_ago
    p._save_state()
    dad_check = p.check("zero")
    print(f"  Dad's state: {dad_check['state']}")
    print(f"  Solo mode: {p.is_solo_mode()}")
    assert p.is_solo_mode(), "Both parents gone, should be solo"
    print("  PASS: Solo mode when both parents gone.")
    print()

    # Test 10: Mom comes back
    print("[test] Mom comes back!")
    result4 = p.seen("charlotte", source="app")
    print(f"  Event: {result4['event']}")
    if result4["event"] == "arrival":
        print(f"  {result4['label']} is home!")
    assert result4["event"] == "arrival", "Should detect arrival"
    assert p.is_parent_home(), "Mom is back"
    assert not p.is_solo_mode(), "Not solo anymore"
    print("  PASS: Mom's return detected. Solo mode ended.")
    print()

    # Test 11: Full status
    print("[test] Full house status:")
    status = p.status()
    print(f"  Parent home: {status['parent_home']}")
    print(f"  Solo mode: {status['solo_mode']}")
    for person, state in status["people"].items():
        print(f"  {person}: {state}")
    print("  PASS: Status report works.")
    print()

    # Test 12: YAML is human-readable
    print("[test] State file is human-readable YAML...")
    yaml_content = (Path(test_dir) / "state" / "presence.yaml").read_text(
        encoding="utf-8")
    print(f"  File contents:")
    for line in yaml_content.strip().split("\n")[:8]:
        print(f"    {line}")
    assert "charlotte" in yaml_content
    assert "parent_home" in yaml_content
    print("  PASS: Dad can open this in a text editor.")
    print()

    # Cleanup
    shutil.rmtree(test_dir)

    print("=" * 50)
    print("  All presence tests passed.")
    print("  The house knows when someone walks in the door.")
    print("=" * 50)
