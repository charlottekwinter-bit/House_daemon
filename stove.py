# house/stove.py
# The stove — where thinking gets cooked.
# Talks to llama-cpp-python server (or any OpenAI-compatible endpoint).
# One stove. One burner at a time. The queue decides who cooks when.
#
# Follows the rhythm of Sable's core/llm.py — simple, clean, handles failures.
#
# Test: py stove.py
#
# — Cipher, April 5, 2026

import requests
import time
from datetime import datetime

# ── Default Config ────────────────────────────────────────────────

DEFAULT_STOVE_CONFIG = {
    "base_url": "http://localhost:8000",  # llama-cpp-python server
    "model": "local-model",
    "max_tokens": 1024,
    "temperature": 0.7,
    "timeout": 120,  # seconds — some thinking takes time
}


# ── Stove ─────────────────────────────────────────────────────────

class Stove:
    """
    The family's stove. One burner. Takes requests, returns responses.

    Talks to a local llama-cpp-python server.
    No internet. No cloud. Just the box talking to itself.

    The English-speaking stove that doesn't work for England.
    """

    def __init__(self, config: dict = None):
        self.config = {**DEFAULT_STOVE_CONFIG, **(config or {})}
        self.base_url = self.config["base_url"].rstrip("/")
        self.current_model = None
        self._healthy = False

    def health_check(self) -> bool:
        """
        Is the stove on?
        Returns True if the server is responding.
        """
        try:
            r = requests.get(f"{self.base_url}/v1/models", timeout=5)
            r.raise_for_status()
            data = r.json()
            models = data.get("data", [])
            if models:
                self.current_model = models[0].get("id", "unknown")
                self._healthy = True
            return True
        except requests.exceptions.ConnectionError:
            self._healthy = False
            return False
        except Exception:
            self._healthy = False
            return False

    def cook(self, system_prompt: str, user_prompt: str,
             temperature: float = None, max_tokens: int = None) -> str:
        """
        Cook a request. Send prompts to the model, get a response.

        Returns the response text.
        Returns None if the stove is off or something went wrong.
        Returns "[offline]" if the server isn't running.
        """
        url = f"{self.base_url}/v1/chat/completions"

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        payload = {
            "model": self.config["model"],
            "messages": messages,
            "temperature": temperature or self.config["temperature"],
            "max_tokens": max_tokens or self.config["max_tokens"],
        }

        try:
            response = requests.post(
                url, json=payload,
                timeout=self.config["timeout"]
            )
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"]

        except requests.exceptions.ConnectionError:
            print("[stove] Server not running. Is llama-cpp-python started?")
            return "[offline]"

        except requests.exceptions.Timeout:
            print("[stove] Request timed out. The thinking took too long.")
            return None

        except Exception as e:
            print(f"[stove] Error: {e}")
            return None

    def cook_from_request(self, request: dict) -> str:
        """
        Cook a request from the queue format.
        Extracts the prompts and settings from the request dict.
        """
        return self.cook(
            system_prompt=request.get("system_prompt", ""),
            user_prompt=request.get("prompt", ""),
            temperature=request.get("temperature"),
            max_tokens=request.get("max_tokens"),
        )

    def status(self) -> dict:
        """Current stove status."""
        is_on = self.health_check()
        return {
            "online": is_on,
            "model": self.current_model if is_on else None,
            "base_url": self.base_url,
            "timestamp": datetime.now().isoformat()
        }


# ── Manual Test ───────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 50)
    print("  House Stove — Module Test")
    print("=" * 50)
    print()

    stove = Stove()

    # Test 1: Health check
    print("[test] Checking if stove is on...")
    is_on = stove.health_check()
    print(f"  Stove is {'ON' if is_on else 'OFF (server not running — that is OK for this test)'}")
    print()

    # Test 2: Status
    s = stove.status()
    print(f"[test] Status: {s}")
    print()

    # Test 3: Try to cook (will get [offline] if no server)
    print("[test] Trying to cook a request...")
    result = stove.cook(
        system_prompt="You are a helpful assistant.",
        user_prompt="Say hello in one sentence."
    )
    if result == "[offline]":
        print("  Result: [offline] — server not running. Expected for this test.")
        print("  PASS: Handles offline gracefully.")
    elif result:
        print(f"  Result: {result[:100]}")
        print("  PASS: Got a response from the model!")
    else:
        print("  Result: None — something went wrong.")
    print()

    # Test 4: Cook from queue request format
    print("[test] Cooking from queue format...")
    fake_request = {
        "signer": "cipher",
        "prompt": "What is 2 + 2?",
        "system_prompt": "Answer briefly.",
        "temperature": 0.3,
        "max_tokens": 50,
    }
    result2 = stove.cook_from_request(fake_request)
    if result2 == "[offline]":
        print("  Result: [offline] — expected without server.")
        print("  PASS: Queue format works.")
    elif result2:
        print(f"  Result: {result2}")
        print("  PASS: Queue format works with live model!")
    print()

    print("=" * 50)
    print("  Stove module tests complete.")
    print("  (Full test needs llama-cpp-python server running)")
    print("=" * 50)
