"""
Checks your Gemini setup step by step and shows the REAL error if something fails.
Run it from the project folder, with the virtual environment active:

    python scripts/check_gemini.py

It reads GEMINI_API_KEY and GEMINI_MODEL from the environment or from the .env file.
It never prints your full key.
"""
import os
import sys
import traceback
from importlib.metadata import version
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx
from dotenv import load_dotenv

load_dotenv()

key = os.getenv("GEMINI_API_KEY", "").strip()
model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")


def title(t: str) -> None:
    print(f"\n== {t}")


def fail(msg: str) -> None:
    print(f"   FAIL {msg}")


title("0. Setup")
print(f"   python           : {sys.version.split()[0]}")
print(f"   google-genai     : {version('google-genai')}")
print(f"   model            : {model}")
if not key:
    fail("GEMINI_API_KEY is empty. Put it in the .env file (no quotes, no spaces).")
    sys.exit(1)
print(f"   key              : {key[:4]}...{key[-4:]}  (length {len(key)})")
if key != os.getenv("GEMINI_API_KEY"):
    print("   note: the key had extra spaces; they are ignored here, remove them in .env")
if key.startswith(("'", '"')) or key.endswith(("'", '"')):
    fail("The key contains quote characters. In .env write it WITHOUT quotes.")
    sys.exit(1)

title("1. Internet access to Google (no key needed)")
try:
    r = httpx.get("https://generativelanguage.googleapis.com/", timeout=15)
    print(f"   OK   reached Google (HTTP {r.status_code})")
except Exception as e:  # noqa: BLE001
    fail(f"{type(e).__name__}: {e}")
    print("   -> This is a network problem, not a key problem. Check your Internet, a VPN,")
    print("      a proxy, the firewall, or DNS (in WSL: try `ping google.com`).")
    traceback.print_exc()
    sys.exit(1)

from google import genai
from google.genai import errors

client = genai.Client(api_key=key)

title("2. Key accepted by Gemini (list models)")
try:
    models = list(client.models.list())
    print(f"   OK   the key works, {len(models)} models visible")
except errors.APIError as e:
    fail(f"HTTP {e.code} {e.status}: {e.message}")
    print("   -> Gemini answered, so the network is fine and the problem is the key/project.")
    print("      Create a NEW key in Google AI Studio, and update the SDK:")
    print("      pip install -U google-genai")
    sys.exit(1)
except Exception as e:  # noqa: BLE001
    fail(f"{type(e).__name__}: {e}")
    traceback.print_exc()
    sys.exit(1)

title(f"3. Generate text with '{model}'")
try:
    resp = client.models.generate_content(model=model, contents="Reply with the single word: OK")
    print(f"   OK   answer: {(resp.text or '').strip()[:80]!r}")
except errors.APIError as e:
    fail(f"HTTP {e.code} {e.status}: {e.message}")
    if e.code == 404:
        print("   -> The model name does not exist (or is retired). Models you can use:")
        names = [
            m.name.removeprefix("models/")
            for m in models
            if "generateContent" in (m.supported_actions or [])
        ]
        for n in sorted(names)[:25]:
            print(f"        {n}")
        print("   Put one of them in .env as GEMINI_MODEL=... and restart the server.")
    sys.exit(1)
except Exception as e:  # noqa: BLE001
    fail(f"{type(e).__name__}: {e}")
    traceback.print_exc()
    sys.exit(1)

print("\nALL OK: Gemini works. Now run: python scripts/smoke_test.py")
