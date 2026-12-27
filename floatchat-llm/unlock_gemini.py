"""Unlock the shared Gemini settings locally. Never display credentials."""
from getpass import getpass
from pathlib import Path
from cryptography.fernet import Fernet,InvalidToken

def main():
    root=Path(__file__).resolve().parent
    target=root/'.env'
    if target.exists():
        raise SystemExit("Existing .env left unchanged. Move it to a safe place before retrying.")
    try:
        secret=getpass("Paste the separate unlock code (hidden) and press Enter: ").strip()
        data=Fernet(secret.encode("ascii")).decrypt((root/"gemini.env.enc").read_bytes())
    except (InvalidToken, ValueError, UnicodeError):
        raise SystemExit("Incorrect code or damaged file. No settings written.") from None
    with target.open('xb') as f:
        f.write(data)
    print("Gemini settings restored. Keep .env private and out of Git.")

if __name__=="__main__":
    main()
