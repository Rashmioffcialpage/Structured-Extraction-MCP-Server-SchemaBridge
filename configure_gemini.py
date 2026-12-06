from getpass import getpass
from pathlib import Path

from dotenv import set_key


def main():
    key = getpass("Paste your Gemini API key (hidden): ").strip()
    if not key:
        raise SystemExit("Empty key; no changes made.")

    model = input(
        "Gemini model [gemini-3.5-flash-lite]: "
    ).strip() or "gemini-3.5-flash-lite"

    path = Path(__file__).resolve().parent / ".env"
    path.touch(mode=0o600, exist_ok=True)
    path.chmod(0o600)

    set_key(str(path), "GEMINI_API_KEY", key)
    set_key(str(path), "GEMINI_MODEL", model)
    print("PASS — Gemini settings saved locally.")


if __name__ == "__main__":
    main()
