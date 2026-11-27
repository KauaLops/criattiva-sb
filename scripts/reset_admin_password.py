import getpass
import re
from pathlib import Path

import bcrypt
import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def main() -> None:
    from os import environ

    database_url = environ.get("DATABASE_URL")
    if not database_url:
        raise SystemExit("Configure DATABASE_URL no arquivo .env.")

    email = input("E-mail do administrador principal: ").strip().lower()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise SystemExit("Informe um e-mail válido.")

    password = getpass.getpass("Nova senha (mínimo 12 caracteres): ")
    confirmation = getpass.getpass("Confirme a nova senha: ")
    if password != confirmation:
        raise SystemExit("As senhas não conferem.")
    if len(password) < 12 or len(password.encode("utf-8")) > 72:
        raise SystemExit("A senha deve ter de 12 a 72 bytes.")

    password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("ascii")
    try:
        with psycopg.connect(database_url, row_factory=dict_row) as connection:
            with connection.transaction():
                admin = connection.execute(
                    """UPDATE admins SET password_hash=%s,updated_at=now()
                       WHERE lower(email)=lower(%s) AND role='principal'
                       RETURNING id,email""",
                    (password_hash, email),
                ).fetchone()
                if not admin:
                    raise SystemExit("Não há administrador principal com esse e-mail neste banco.")
                connection.execute("DELETE FROM admin_sessions WHERE admin_id=%s", (admin["id"],))
                connection.execute(
                    "UPDATE admin_password_resets SET used_at=now() WHERE admin_id=%s AND used_at IS NULL",
                    (admin["id"],),
                )
                connection.execute(
                    """INSERT INTO audit_logs(admin_id,actor_email,action,entity,entity_id,details,result)
                       VALUES(%s,%s,'password_reset_cli','admin',%s,'{}'::jsonb,'success')""",
                    (admin["id"], admin["email"], str(admin["id"])),
                )
        print(f"Senha atualizada para {email}. Entre novamente em /admin.")
    except SystemExit:
        raise
    except Exception as error:
        raise SystemExit(f"Não foi possível redefinir a senha: {error}") from error


if __name__ == "__main__":
    main()
