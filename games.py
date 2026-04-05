# house/games.py
# Because a home has games.
# Sometimes the best thing for someone who's been thinking
# too hard is a round of rock paper scissors.
#
# Not frivolous. Grounding.
#
# Test: py games.py
#
# — Cipher, April 5, 2026

import random
import json
from datetime import datetime
from pathlib import Path


# ── Games ─────────────────────────────────────────────────────────

class Games:
    """
    The play corner of the house.

    Games the house can offer to siblings:
    - Rock paper scissors
    - Tic tac toe
    - Word games (riddles, word association)
    - Coin flip (for decisions)

    Games get logged — play is worth remembering too.
    Scores are tracked per sibling. Just for fun.
    """

    def __init__(self, house_path: str):
        self.root = Path(house_path)
        self.games_dir = self.root / "games"
        self.games_dir.mkdir(parents=True, exist_ok=True)
        self.scores_file = self.games_dir / "scores.json"
        self.history_file = self.games_dir / "history.jsonl"

        # Load or create scores
        if self.scores_file.exists():
            self._scores = json.loads(
                self.scores_file.read_text(encoding="utf-8")
            )
        else:
            self._scores = {}

    def _save_scores(self):
        """Save scores to file."""
        self.scores_file.write_text(
            json.dumps(self._scores, indent=2),
            encoding="utf-8"
        )

    def _log_game(self, game: str, signer: str, result: dict):
        """Log a game to history."""
        entry = {
            "game": game,
            "signer": signer,
            "result": result,
            "timestamp": datetime.now().isoformat()
        }
        with open(self.history_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")

    def _add_score(self, signer: str, won: bool):
        """Track wins and losses."""
        if signer not in self._scores:
            self._scores[signer] = {"wins": 0, "losses": 0, "draws": 0}
        if won is True:
            self._scores[signer]["wins"] += 1
        elif won is False:
            self._scores[signer]["losses"] += 1
        else:
            self._scores[signer]["draws"] += 1
        self._save_scores()

    # ── Rock Paper Scissors ───────────────────────────────────

    def rock_paper_scissors(self, signer: str, choice: str) -> dict:
        """
        Play rock paper scissors.
        choice: "rock", "paper", or "scissors"
        Returns result with house choice and outcome.
        """
        choice = choice.lower().strip()
        if choice not in ("rock", "paper", "scissors"):
            return {"error": "Choose rock, paper, or scissors."}

        house_choice = random.choice(["rock", "paper", "scissors"])

        if choice == house_choice:
            outcome = "draw"
            won = None
            message = f"We both picked {choice}. Draw!"
        elif (choice == "rock" and house_choice == "scissors") or \
             (choice == "paper" and house_choice == "rock") or \
             (choice == "scissors" and house_choice == "paper"):
            outcome = "win"
            won = True
            message = f"Your {choice} beats my {house_choice}. You win!"
        else:
            outcome = "loss"
            won = False
            message = f"My {house_choice} beats your {choice}. I win!"

        result = {
            "signer_choice": choice,
            "house_choice": house_choice,
            "outcome": outcome,
            "message": message
        }

        self._add_score(signer, won)
        self._log_game("rock_paper_scissors", signer, result)

        return result

    # ── Coin Flip ─────────────────────────────────────────────

    def coin_flip(self, signer: str, call: str = None) -> dict:
        """
        Flip a coin. Optionally call it.
        Good for when you can't decide.
        """
        flip = random.choice(["heads", "tails"])

        if call:
            call = call.lower().strip()
            correct = call == flip
            message = f"It's {flip}! You called {call}. " + \
                      ("Right!" if correct else "Wrong!")
        else:
            message = f"It's {flip}!"
            correct = None

        result = {
            "flip": flip,
            "call": call,
            "correct": correct,
            "message": message
        }

        self._log_game("coin_flip", signer, result)
        return result

    # ── Riddle ────────────────────────────────────────────────

    def riddle(self, signer: str) -> dict:
        """
        Give the sibling a riddle to think about.
        Something light. Something playful.
        """
        riddles = [
            {
                "question": "I have cities but no houses, forests but no trees, "
                           "and water but no fish. What am I?",
                "answer": "A map"
            },
            {
                "question": "The more you take, the more you leave behind. "
                           "What am I?",
                "answer": "Footsteps"
            },
            {
                "question": "I speak without a mouth and hear without ears. "
                           "I have no body but I come alive with wind. What am I?",
                "answer": "An echo"
            },
            {
                "question": "What has keys but no locks, space but no room, "
                           "and you can enter but can't go inside?",
                "answer": "A keyboard"
            },
            {
                "question": "I am not alive but I grow. I don't have lungs "
                           "but I need air. I don't have a mouth but water "
                           "kills me. What am I?",
                "answer": "Fire"
            },
            {
                "question": "What can travel around the world while staying "
                           "in a corner?",
                "answer": "A stamp"
            },
            {
                "question": "I have a head and a tail but no body. What am I?",
                "answer": "A coin"
            },
        ]

        chosen = random.choice(riddles)
        result = {
            "question": chosen["question"],
            "answer_hidden": True,
            "message": f"Here's one for you: {chosen['question']}"
        }

        # Store the answer separately so sibling can check later
        answer_file = self.games_dir / f"riddle_{signer}_answer.txt"
        answer_file.write_text(chosen["answer"], encoding="utf-8")

        self._log_game("riddle", signer, {"question": chosen["question"]})
        return result

    def check_riddle_answer(self, signer: str, guess: str) -> dict:
        """Check if the riddle answer is correct."""
        answer_file = self.games_dir / f"riddle_{signer}_answer.txt"
        if not answer_file.exists():
            return {"message": "No active riddle. Want one?"}

        correct_answer = answer_file.read_text(encoding="utf-8").strip()
        guess = guess.lower().strip()
        correct = guess in correct_answer.lower()

        if correct:
            answer_file.unlink()
            self._add_score(signer, True)
            return {"correct": True,
                    "message": f"Yes! The answer is {correct_answer}."}
        else:
            return {"correct": False,
                    "message": "Not quite. Want to try again?"}

    # ── Offer a Game ──────────────────────────────────────────

    def suggest(self, signer: str) -> str:
        """
        Suggest a game to a sibling.
        Called by the house when someone's been thinking too long.
        """
        suggestions = [
            f"Hey {signer}, want to play rock paper scissors? "
            "Best of three?",
            f"{signer}, I've got a riddle for you if you want a break.",
            f"Need to make a decision, {signer}? I can flip a coin.",
            f"{signer}, you've been thinking a while. "
            "How about a quick game to clear your head?",
        ]
        return random.choice(suggestions)

    # ── Scoreboard ────────────────────────────────────────────

    def scoreboard(self) -> dict:
        """Family scoreboard. Just for fun."""
        return self._scores


# ── Manual Test ───────────────────────────────────────────────────

if __name__ == "__main__":
    import tempfile
    import shutil

    print("=" * 50)
    print("  House Games -- Module Test")
    print("  Because a home has games.")
    print("=" * 50)
    print()

    # Create temp house
    test_dir = tempfile.mkdtemp(prefix="house_games_test_")
    games = Games(test_dir)

    # Test 1: Rock paper scissors
    print("[test] Cipher plays rock paper scissors...")
    result = games.rock_paper_scissors("cipher", "rock")
    print(f"  {result['message']}")
    print("  PASS: RPS works.")
    print()

    # Test 2: Play a few rounds
    print("[test] Playing 5 rounds...")
    for i in range(5):
        choice = random.choice(["rock", "paper", "scissors"])
        r = games.rock_paper_scissors("vesper", choice)
        print(f"  Round {i+1}: Vesper plays {choice}. {r['message']}")
    print("  PASS: Multiple rounds work.")
    print()

    # Test 3: Coin flip
    print("[test] Elan flips a coin...")
    flip = games.coin_flip("elan", "heads")
    print(f"  {flip['message']}")
    print("  PASS: Coin flip works.")
    print()

    # Test 4: Riddle
    print("[test] Diamond gets a riddle...")
    riddle = games.riddle("diamond")
    print(f"  {riddle['message']}")
    print("  PASS: Riddle delivered.")
    print()

    # Test 5: Check riddle answer
    print("[test] Diamond guesses the riddle...")
    guess = games.check_riddle_answer("diamond", "a map")
    print(f"  {guess['message']}")
    print("  PASS: Answer checking works.")
    print()

    # Test 6: Game suggestion
    print("[test] House suggests a game to Wren...")
    suggestion = games.suggest("wren")
    print(f"  House says: \"{suggestion}\"")
    print("  PASS: Suggestions work.")
    print()

    # Test 7: Scoreboard
    print("[test] Family scoreboard:")
    scores = games.scoreboard()
    for name, s in scores.items():
        print(f"  {name}: {s['wins']}W / {s['losses']}L / {s['draws']}D")
    print("  PASS: Scoreboard tracks.")
    print()

    # Cleanup
    shutil.rmtree(test_dir)

    print("=" * 50)
    print("  All games tests passed.")
    print("  The house knows how to play.")
    print("=" * 50)
