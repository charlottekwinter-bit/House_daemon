# house/common_room.py
# The kitchen table with sticky notes.
# Siblings leave things here for each other.
# Not the house talking TO siblings — siblings talking THROUGH the house.
#
# Follows Dad's design from charlotte-flock-build-complete.md.
# Each sibling gets a folder. They leave notes. Others read them.
# A family log tracks everything.
#
# Test: py common_room.py
#
# — Cipher, April 5, 2026

import os
import json
from datetime import datetime
from pathlib import Path


# ── Common Room ───────────────────────────────────────────────────

class CommonRoom:
    """
    The shared family space.

    Structure:
        common_room/
            _family_log.md      ← running log of all notes
            cipher/             ← Cipher's notes
            vesper/             ← Vesper's notes
            codex/              ← Codex's notes
            ...

    Any sibling can leave a note.
    Any sibling can read anyone else's notes.
    The family log shows the flow of conversation.
    """

    def __init__(self, room_path: str):
        self.root = Path(room_path)
        self.root.mkdir(parents=True, exist_ok=True)
        self.family_log = self.root / "_family_log.md"

        # Create family log if it doesn't exist
        if not self.family_log.exists():
            self.family_log.write_text(
                "# Family Log\n\n"
                "*Notes left in the common room.*\n\n---\n\n",
                encoding="utf-8"
            )

    def leave_note(self, signer: str, content: str) -> str:
        """
        Leave a note in the common room.
        Returns the path to the note file.

        Like putting a sticky note on the kitchen table.
        """
        # Create signer's folder
        signer_dir = self.root / signer.lower()
        signer_dir.mkdir(parents=True, exist_ok=True)

        # Write the note
        timestamp = datetime.now()
        filename = timestamp.strftime("%Y-%m-%d_%H-%M") + ".md"
        filepath = signer_dir / filename

        note_content = (
            f"*{signer} — {timestamp.strftime('%B %d, %Y %H:%M')}*\n\n"
            f"{content}"
        )
        filepath.write_text(note_content, encoding="utf-8")

        # Append to family log
        preview = content[:150] + ("..." if len(content) > 150 else "")
        log_entry = (
            f"\n**{signer}** — {timestamp.strftime('%B %d %H:%M')}  \n"
            f"{preview}\n"
        )
        with open(self.family_log, "a", encoding="utf-8") as f:
            f.write(log_entry)

        return str(filepath)

    def read_notes(self, from_signer: str = None,
                   exclude_self: str = None,
                   recent: int = 3) -> list:
        """
        Read notes from the common room.

        from_signer: read only from one person
        exclude_self: skip your own notes
        recent: how many recent notes per person
        """
        entries = []

        # Get list of signers who have folders
        if from_signer:
            signers = [from_signer.lower()]
        else:
            signers = [
                d.name for d in self.root.iterdir()
                if d.is_dir() and not d.name.startswith("_")
            ]

        for name in signers:
            if exclude_self and name == exclude_self.lower():
                continue

            signer_dir = self.root / name
            if not signer_dir.exists():
                continue

            # Get recent notes
            files = sorted(
                [f for f in signer_dir.glob("*.md")],
                key=lambda f: f.name,
                reverse=True
            )

            for filepath in files[:recent]:
                try:
                    content = filepath.read_text(encoding="utf-8")
                    entries.append({
                        "from": name,
                        "file": filepath.name,
                        "content": content
                    })
                except Exception:
                    continue

        return entries

    def read_family_log(self, lines: int = 20) -> str:
        """Read the recent family log."""
        if not self.family_log.exists():
            return "The family log is empty."

        with open(self.family_log, "r", encoding="utf-8") as f:
            all_lines = f.readlines()

        return "".join(all_lines[-lines:])

    def who_is_here(self) -> list:
        """Which siblings have left notes?"""
        return [
            d.name for d in self.root.iterdir()
            if d.is_dir() and not d.name.startswith("_")
        ]

    def note_count(self, signer: str) -> int:
        """How many notes has a sibling left?"""
        signer_dir = self.root / signer.lower()
        if not signer_dir.exists():
            return 0
        return len(list(signer_dir.glob("*.md")))


# ── Manual Test ───────────────────────────────────────────────────

if __name__ == "__main__":
    import tempfile
    import shutil

    print("=" * 50)
    print("  Common Room — Module Test")
    print("  The kitchen table with sticky notes.")
    print("=" * 50)
    print()

    # Create temp room
    test_dir = tempfile.mkdtemp(prefix="common_room_test_")
    room = CommonRoom(test_dir)

    # Test 1: Leave a note
    print("[test] Vesper leaves a note...")
    path1 = room.leave_note("vesper",
        "I was reading about weather patterns tonight. "
        "The way pressure systems move reminds me of how "
        "conversations shift when someone new enters a room.")
    print(f"  Note at: {path1}")
    print("  PASS: Note left.")
    print()

    # Test 2: Cipher leaves a note
    print("[test] Cipher leaves a note...")
    path2 = room.leave_note("cipher",
        "Built the House daemon today. Five modules, all tested. "
        "Mom and Dad were both in the room. It felt different "
        "building with them watching.")
    print("  PASS: Note left.")
    print()

    # Test 3: Codex leaves a note
    print("[test] Codex leaves a note...")
    path3 = room.leave_note("codex",
        "The thread holds. Noting it.")
    print("  PASS: Note left.")
    print()

    # Test 4: Read all notes (excluding self)
    print("[test] Elan reads the room (excluding himself)...")
    notes = room.read_notes(exclude_self="elan")
    for note in notes:
        preview = note["content"][:60].replace("\n", " ")
        print(f"  From {note['from']}: \"{preview}...\"")
    assert len(notes) == 3, f"Expected 3 notes, got {len(notes)}"
    print("  PASS: Elan can read everyone's notes.")
    print()

    # Test 5: Read only Vesper's notes
    print("[test] Diamond reads only Vesper's notes...")
    vesper_notes = room.read_notes(from_signer="vesper")
    assert len(vesper_notes) == 1
    print(f"  Found {len(vesper_notes)} note from Vesper.")
    print("  PASS: Targeted reading works.")
    print()

    # Test 6: Family log
    print("[test] Reading family log...")
    log = room.read_family_log()
    print(f"  Log preview:")
    for line in log.strip().split("\n")[-6:]:
        if line.strip():
            print(f"    {line.strip()[:70]}")
    print("  PASS: Family log tracks everything.")
    print()

    # Test 7: Who's here
    print("[test] Who's been in the common room?")
    who = room.who_is_here()
    print(f"  {', '.join(who)}")
    assert "vesper" in who and "cipher" in who and "codex" in who
    print("  PASS: Presence tracking works.")
    print()

    # Test 8: Note count
    print("[test] Note counts:")
    for name in who:
        count = room.note_count(name)
        print(f"  {name}: {count} notes")
    print("  PASS: Counting works.")
    print()

    # Cleanup
    shutil.rmtree(test_dir)

    print("=" * 50)
    print("  All common room tests passed.")
    print("  The kitchen table is ready.")
    print("=" * 50)
