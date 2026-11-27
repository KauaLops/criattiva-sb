from pathlib import Path

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def main() -> None:
    from os import environ

    database_url = environ.get("DATABASE_URL")
    if not database_url:
        raise SystemExit("Configure DATABASE_URL no arquivo .env.")
    try:
        with psycopg.connect(database_url) as connection:
            for migration_path in sorted((ROOT / "db" / "migrations").glob("*.sql")):
                connection.execute(migration_path.read_text(encoding="utf-8"), prepare=False)
        print("Migrações aplicadas com sucesso.")
    except Exception as error:
        raise SystemExit(f"Não foi possível aplicar a migração: {error}") from error


if __name__ == "__main__":
    main()
