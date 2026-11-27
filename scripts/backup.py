import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def main() -> None:
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise SystemExit("Configure DATABASE_URL no arquivo .env.")
    if not shutil.which("pg_dump"):
        raise SystemExit("pg_dump não está no PATH. Instale as ferramentas do PostgreSQL.")
    backup_dir = ROOT / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = backup_dir / f"criattiva-{stamp}.dump"
    environment = os.environ.copy()
    environment["PGDATABASE"] = database_url
    environment.setdefault("PGSSLMODE", "prefer")
    try:
        subprocess.run(
            ["pg_dump", "--format=custom", "--no-owner", "--file", str(target)],
            env=environment,
            check=True,
        )
        print(f"Backup criado em {target}")
    except (OSError, subprocess.CalledProcessError) as error:
        target.unlink(missing_ok=True)
        raise SystemExit(f"Não foi possível gerar o backup: {error}") from error


if __name__ == "__main__":
    main()
