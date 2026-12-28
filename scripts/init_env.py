"""Generate unique throwaway credentials for a local development cluster."""

import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def generate():
    lines = (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    return {line[:-1]: secrets.token_urlsafe(54) for line in lines if line.endswith("=")}


if __name__ == "__main__":
    import sys

    if sys.argv[1:] == ["--add-worker"]:
        path = ROOT / ".env"
        if not any(
            line.strip().startswith("WORKER_PASSWORD=")
            for line in path.read_text(encoding="utf-8").splitlines()
        ):
            with path.open("a", encoding="utf-8") as file:
                file.write(f"\nWORKER_PASSWORD={secrets.token_urlsafe(54)}\n")
        sys.exit(0)
    try:
        with (ROOT / ".env").open("x", encoding="utf-8") as file:
            for name, value in generate().items():
                file.write(f"{name}={value}\n")
    except FileExistsError:
        raise SystemExit("Файл .env уже существует. Сохранены текущие настройки.") from None
