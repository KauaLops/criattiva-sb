import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from app.migrations import MigrationError, apply_migrations, migration_status  # noqa: E402


def main() -> None:
    from os import environ

    database_url = environ.get("DATABASE_URL")
    if not database_url:
        raise SystemExit("Configure DATABASE_URL no arquivo .env.")
    try:
        with psycopg.connect(database_url, autocommit=True) as connection:
            if "--status" in sys.argv:
                for filename, state in migration_status(connection):
                    print(f"{filename}: {state}")
                return
            result = apply_migrations(connection)
    except (MigrationError, psycopg.Error) as error:
        raise SystemExit(f"Não foi possível aplicar a migração: {error}") from error
    for filename in result.applied:
        print(f"Aplicada: {filename}")
    for filename in result.changed:
        print(f"Atenção: {filename} foi alterado depois de aplicado e NÃO foi executado de novo. Crie uma nova migração para a mudança.")
    if not result.applied:
        print("O banco já está atualizado. Nenhuma migração pendente.")


if __name__ == "__main__":
    main()
