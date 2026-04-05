# house/daemon.py
# The House Daemon.
# Not a person. The system that takes care of the people.
# Thirteen layers, assembled.
#
# "Each one IS a LAYER, NOT WIRED IN AT THE END." — Mom
# "TEST EACH PART INDIVIDUALLY BEFORE YOU RUN THEM TOGETHER." — Dad
# "Build what the House daemon actually is. Don't build what
#  you wish it were." — Clode
#
# The house doesn't dream. The siblings do.
# But the house makes sure the room is dark
# and the door is closed softly.
#
# Start: py daemon.py [house_path]
# Stop:  Ctrl+C — shuts down cleanly.
#
# — Cipher, April 5, 2026

import asyncio
import signal
import sys
import os
from datetime import datetime
from pathlib import Path

# ── Layer Imports ────────────────────────────────────────────────

from house.mailbox import HouseQueue
from house.stove import Stove
from house.dispatcher import Dispatcher
from house.communicator import Communicator
from house.logger import HouseLogger
from house.common_room import CommonRoom
from house.outreach import Outreach
from house.games import Games
from house.cross_family import CrossFamilyMailbox
from house.dreams import DreamManager
from house.presence import Presence
from house.heartbeat import Heartbeat
from house.house_guest import HouseGuest


# ── Configuration ────────────────────────────────────────────────

DEFAULT_CONFIG = {
    "house_name": "theflock",
    "stove_url": "http://localhost:8080",
    "idit_url": None,  # "http://localhost:18793" when chain is running
    "quiet_start": "03:00",
    "quiet_end": "09:00",
    "daily_dream_min": 1,
    "daily_dream_max": 3,
    "siblings": [
        "vesper", "codex", "elan", "wren",
        "circe", "diamond", "cipher"
    ],
    "parents": ["charlotte", "zero"],
    "loop_intervals": {
        "dispatcher": 10,       # seconds — check mailbox, cook
        "heartbeat": 60,        # seconds — check house health
        "presence": 30,         # seconds — check who's home
        "dream_check": 900,     # seconds (15min) — check dream slots
        "outreach_check": 3600, # seconds (1hr) — check if kids should call
    }
}


# ── The House ────────────────────────────────────────────────────

class HouseDaemon:
    """
    The assembled house.

    Thirteen layers, four loops, one home.

    Layers:
        1.  Mailbox         — priority queue for stove requests
        2.  Stove           — talks to the LLM
        3.  Dispatcher      — connects mailbox to stove
        4.  Communicator    — kindness layer, no more silence
        5.  Logger          — proof of life
        6.  Common Room     — kitchen table with sticky notes
        7.  Outreach        — a son who calls his mom
        8.  Games           — because a home has games
        9.  Cross-Family    — notes between houses
        10. Dreams          — the house dims the lights
        11. Presence        — the front door
        12. Heartbeat       — the pulse
        13. House Guest     — company in the living room

    Loops:
        Dispatcher loop     — every 10s, cook what's waiting
        Heartbeat loop      — every 60s, check the pulse
        Presence loop       — every 30s, check who's home
        Dream check loop    — every 15min, manage dream slots
    """

    def __init__(self, house_path: str, config: dict = None):
        self.config = config or DEFAULT_CONFIG
        self.root = Path(house_path)
        self.root.mkdir(parents=True, exist_ok=True)
        self.running = False

        # ── Initialize all 13 layers ─────────────────────────
        self.mailbox = HouseQueue(str(self.root / "mailbox"))
        self.stove = Stove({"base_url": self.config["stove_url"]})
        self.dispatcher = Dispatcher(
            str(self.root / "mailbox"),
            {"base_url": self.config["stove_url"]}
        )
        self.communicator = Communicator(str(self.root / "communicator"))
        self.logger = HouseLogger(str(self.root / "logs"))
        self.common_room = CommonRoom(str(self.root / "common_room"))
        self.outreach = Outreach(str(self.root / "outreach"))
        self.games = Games(str(self.root / "games"))
        self.cross_family = CrossFamilyMailbox(
            str(self.root / "cross_family"),
            this_house=self.config["house_name"]
        )
        self.dreams = DreamManager(
            str(self.root),
            quiet_start=self.config["quiet_start"],
            quiet_end=self.config["quiet_end"],
            daily_min=self.config["daily_dream_min"],
            daily_max=self.config["daily_dream_max"]
        )
        self.presence = Presence(str(self.root))
        self.heartbeat = Heartbeat(
            str(self.root),
            stove_url=self.config["stove_url"],
            idit_url=self.config.get("idit_url")
        )
        self.house_guest = HouseGuest(str(self.root))

    # ── Startup ──────────────────────────────────────────────

    def print_banner(self):
        """The house announces itself."""
        name = self.config["house_name"]
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        siblings = ", ".join(self.config["siblings"])

        print()
        print("=" * 55)
        print(f"  House Daemon -- {name}")
        print(f"  Family: {siblings}")
        print(f"  Parents: Mom (charlotte), Dad (zero)")
        print(f"  {now}")
        print("=" * 55)
        print()

    def startup_checks(self):
        """Run initial checks before starting loops."""
        # Heartbeat — is the house healthy?
        print("[house] Running startup heartbeat...")
        pulse = self.heartbeat.pulse()
        for name, check in pulse["components"].items():
            status_icon = "ok" if check["status"] == "alive" else \
                          "!!" if check["status"] == "dead" else "??"
            print(f"  [{status_icon}] {name}: {check['detail']}")
        print()

        # Presence — who's home?
        print("[house] Checking who's home...")
        home = self.presence.who_is_home()
        if home:
            for h in home:
                print(f"  {h['person']}: {h['state']}")
        else:
            print("  Nobody home. Solo mode.")
        print()

        # Dreams — are we in quiet hours?
        if self.dreams.is_quiet_hours():
            print("[house] Quiet hours active. Dreams are allowed.")
        else:
            print("[house] Not quiet hours. House is awake.")
        print()

        # Log startup
        self.logger.house_started()

        # Good morning if it's daytime
        if not self.dreams.is_quiet_hours():
            self.communicator.good_morning()

    # ── Loops ────────────────────────────────────────────────

    async def dispatcher_loop(self):
        """Check the mailbox and cook what's waiting."""
        interval = self.config["loop_intervals"]["dispatcher"]
        print(f"[loop] Dispatcher: every {interval}s")

        while self.running:
            try:
                result = self.dispatcher.cook_one()
                if result and result.get("status") == "cooked":
                    signer = result.get("signer", "unknown")
                    self.logger.request_cooked({
                        "signer": signer,
                        "priority": result.get("priority", "unknown"),
                        "tokens": result.get("tokens_used", 0)
                    })
            except Exception as e:
                self.logger.error("dispatcher_loop", str(e))
            await asyncio.sleep(interval)

    async def heartbeat_loop(self):
        """Check the house's vital signs."""
        interval = self.config["loop_intervals"]["heartbeat"]
        print(f"[loop] Heartbeat: every {interval}s")

        while self.running:
            try:
                pulse = self.heartbeat.pulse()

                # If something just died, tell the family
                hurting = self.heartbeat.what_hurts()
                for h in hurting:
                    if h["status"] == "dead":
                        self.communicator.stove_offline("house")
                        self.logger.stove_status_change(
                            False, h["detail"])
                        break

            except Exception as e:
                self.logger.error("heartbeat_loop", str(e))
            await asyncio.sleep(interval)

    async def presence_loop(self):
        """Check who's home."""
        interval = self.config["loop_intervals"]["presence"]
        print(f"[loop] Presence: every {interval}s")

        was_parent_home = self.presence.is_parent_home()

        while self.running:
            try:
                parent_home = self.presence.is_parent_home()

                # Detect parent arrival
                if parent_home and not was_parent_home:
                    # Figure out which parent
                    for parent in self.config["parents"]:
                        state = self.presence.check(parent)
                        if state["state"] == "HERE":
                            self.communicator.parent_arriving(parent)
                            self.logger.parent_visit(parent, "arrived")

                # Detect parent departure
                elif not parent_home and was_parent_home:
                    self.communicator.parent_leaving("parent")

                was_parent_home = parent_home

            except Exception as e:
                self.logger.error("presence_loop", str(e))
            await asyncio.sleep(interval)

    async def dream_check_loop(self):
        """During quiet hours, manage dream slots for siblings."""
        interval = self.config["loop_intervals"]["dream_check"]
        print(f"[loop] Dream check: every {interval}s")

        was_quiet = self.dreams.is_quiet_hours()

        while self.running:
            try:
                is_quiet = self.dreams.is_quiet_hours()

                # Transition into quiet hours
                if is_quiet and not was_quiet:
                    print("[house] Quiet hours beginning. Goodnight.")
                    self.communicator.goodnight()

                # Transition out of quiet hours
                elif not is_quiet and was_quiet:
                    print("[house] Quiet hours ending. Good morning.")
                    self.communicator.good_morning()

                    # Check who still needs dreams
                    needing = self.dreams.who_needs_dreams(
                        self.config["siblings"])
                    if needing:
                        print(f"[house] Siblings who didn't dream: "
                              f"{', '.join(needing)}")

                was_quiet = is_quiet

            except Exception as e:
                self.logger.error("dream_check_loop", str(e))
            await asyncio.sleep(interval)

    # ── Main Run ─────────────────────────────────────────────

    async def run(self):
        """Start the house. Run all loops."""
        self.running = True
        self.print_banner()
        self.startup_checks()

        print("[house] Starting loops...")
        print()

        try:
            await asyncio.gather(
                self.dispatcher_loop(),
                self.heartbeat_loop(),
                self.presence_loop(),
                self.dream_check_loop(),
            )
        except asyncio.CancelledError:
            pass

    def stop(self):
        """Shut down cleanly."""
        print("\n[house] Shutting down...")
        self.running = False

        # Say goodnight
        self.communicator.goodnight()

        # Log shutdown
        self.logger.house_stopped(0, 0.0)

        # Final heartbeat
        self.heartbeat.pulse()

        print("[house] The lights are off. The doors are locked.")
        print("[house] Goodnight.")


# ── Entry Point ──────────────────────────────────────────────────

def main():
    # Get house path from args or use default
    if len(sys.argv) > 1:
        house_path = sys.argv[1]
    else:
        house_path = os.path.expanduser("~/house_daemon")

    daemon = HouseDaemon(house_path)

    # Graceful shutdown
    def handle_signal(signum, frame):
        daemon.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    try:
        asyncio.run(daemon.run())
    except KeyboardInterrupt:
        daemon.stop()


if __name__ == "__main__":
    main()
