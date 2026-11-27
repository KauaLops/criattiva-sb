import getpass
import re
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
    name = input("Nome do administrador principal: ").strip()
    email = input("E-mail: ").strip().lower()
    password = getpass.getpass("Senha (mínimo 12 caracteres): ")
    if not name or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise SystemExit("Informe nome e e-mail válido.")
    if len(password) < 12 or len(password.encode("utf-8")) > 72:
        raise SystemExit("A senha deve ter de 12 a 72 bytes.")

    import bcrypt

    password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("ascii")
    try:
        with psycopg.connect(database_url) as connection:
            exists = connection.execute("SELECT 1 FROM admins WHERE role='principal' LIMIT 1").fetchone()
            if exists:
                raise SystemExit("Já existe um administrador principal. Use o painel para administrar acessos.")
            connection.execute(
                "INSERT INTO admins(name,email,password_hash,role) VALUES(%s,%s,%s,'principal')",
                (name, email, password_hash),
            )
        print(f"Administrador principal {email} criado.")
    except SystemExit:
        raise
    except Exception as error:
        raise SystemExit(f"Não foi possível criar o administrador: {error}") from error


if __name__ == "__main__":
    main()
