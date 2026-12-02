ACCOUNT_WITH_CUSTOMER = "a.id,a.customer_id,a.email,a.avatar_url,a.google_sub,c.name,c.phone,c.address"
UPSERT_CODE = """INSERT INTO {table}(account_id,code_hash,expires_at,attempts)
   VALUES(%s,%s,now()+interval '15 minutes',0)
   ON CONFLICT(account_id) DO UPDATE SET code_hash=EXCLUDED.code_hash,
   expires_at=EXCLUDED.expires_at,attempts=0,created_at=now()"""


class CustomerAccountRepository:
    """SQL das contas de cliente: cadastro, códigos por e-mail, Google, sessões e pedidos.

    Os métodos lock_* usam FOR UPDATE e devem rodar dentro de uma transação.
    """

    def __init__(self, connection):
        self.connection = connection

    # ---------- Cadastro do cliente (tabela customers) ----------

    def lock_customer_by_email(self, email: str) -> dict | None:
        return self.connection.execute(
            "SELECT id FROM customers WHERE lower(email)=lower(%s) AND deleted_at IS NULL FOR UPDATE", (email,)
        ).fetchone()

    def insert_customer(self, name: str, email: str):
        return self.connection.execute("INSERT INTO customers(name,email) VALUES(%s,%s) RETURNING id", (name, email)).fetchone()["id"]

    def fill_blank_customer_name(self, customer_id, name: str) -> None:
        self.connection.execute("UPDATE customers SET name=%s,updated_at=now() WHERE id=%s AND COALESCE(trim(name),'')=''", (name, customer_id))

    def set_customer_name(self, customer_id, name: str) -> None:
        self.connection.execute("UPDATE customers SET name=%s,updated_at=now() WHERE id=%s", (name, customer_id))

    # ---------- Contas ----------

    def lock_account_by_email(self, email: str) -> dict | None:
        return self.connection.execute(
            "SELECT id,password_hash,google_sub,email_verified_at FROM customer_accounts WHERE lower(email)=lower(%s) FOR UPDATE", (email,)
        ).fetchone()

    def insert_account(self, customer_id, email: str, password_hash: str):
        return self.connection.execute(
            "INSERT INTO customer_accounts(customer_id,email,password_hash) VALUES(%s,%s,%s) RETURNING id",
            (customer_id, email, password_hash),
        ).fetchone()["id"]

    def set_password(self, account_id, password_hash: str) -> None:
        self.connection.execute("UPDATE customer_accounts SET password_hash=%s,updated_at=now() WHERE id=%s", (password_hash, account_id))

    def find_for_login(self, email: str) -> dict | None:
        return self.connection.execute(
            f"""SELECT {ACCOUNT_WITH_CUSTOMER},a.password_hash,a.email_verified_at
               FROM customer_accounts a JOIN customers c ON c.id=a.customer_id WHERE lower(a.email)=lower(%s)""",
            (email,),
        ).fetchone()

    # ---------- Confirmação de e-mail ----------

    def save_verification_code(self, account_id, code_hash: str) -> None:
        self.connection.execute(UPSERT_CODE.format(table="customer_email_verifications"), (account_id, code_hash))

    def lock_pending_verification(self, email: str) -> dict | None:
        return self.connection.execute(
            f"""SELECT {ACCOUNT_WITH_CUSTOMER},v.code_hash
               FROM customer_accounts a JOIN customers c ON c.id=a.customer_id
               JOIN customer_email_verifications v ON v.account_id=a.id
               WHERE lower(a.email)=lower(%s) AND v.expires_at>now() AND v.attempts<10
               FOR UPDATE OF a,v""",
            (email,),
        ).fetchone()

    def add_verification_attempt(self, account_id) -> None:
        self.connection.execute("UPDATE customer_email_verifications SET attempts=attempts+1 WHERE account_id=%s", (account_id,))

    def confirm_email(self, account_id) -> None:
        self.connection.execute("UPDATE customer_accounts SET email_verified_at=now(),updated_at=now() WHERE id=%s", (account_id,))
        self.connection.execute("DELETE FROM customer_email_verifications WHERE account_id=%s", (account_id,))

    # ---------- Google ----------

    def lock_by_google_sub(self, google_sub: str) -> dict | None:
        return self.connection.execute(
            f"SELECT {ACCOUNT_WITH_CUSTOMER} FROM customer_accounts a JOIN customers c ON c.id=a.customer_id WHERE a.google_sub=%s FOR UPDATE",
            (google_sub,),
        ).fetchone()

    def lock_with_customer_by_email(self, email: str) -> dict | None:
        return self.connection.execute(
            f"""SELECT {ACCOUNT_WITH_CUSTOMER}
               FROM customer_accounts a JOIN customers c ON c.id=a.customer_id
               WHERE lower(a.email)=lower(%s) FOR UPDATE OF a,c""",
            (email,),
        ).fetchone()

    def update_avatar(self, account_id, avatar_url: str | None) -> None:
        self.connection.execute("UPDATE customer_accounts SET avatar_url=COALESCE(%s,avatar_url),updated_at=now() WHERE id=%s", (avatar_url, account_id))

    def link_google(self, account_id, google_sub: str, avatar_url: str | None) -> None:
        self.connection.execute(
            "UPDATE customer_accounts SET google_sub=%s,avatar_url=COALESCE(%s,avatar_url),email_verified_at=now(),updated_at=now() WHERE id=%s",
            (google_sub, avatar_url, account_id),
        )

    def insert_google_account(self, customer_id, email: str, google_sub: str, avatar_url: str | None) -> dict:
        return self.connection.execute(
            """INSERT INTO customer_accounts(customer_id,email,google_sub,avatar_url,email_verified_at)
               VALUES(%s,%s,%s,%s,now()) RETURNING id,customer_id,email,avatar_url""",
            (customer_id, email, google_sub, avatar_url),
        ).fetchone()

    # ---------- Redefinição de senha ----------

    def lock_for_password_recovery(self, email: str) -> dict | None:
        return self.connection.execute(
            """SELECT a.id,c.name FROM customer_accounts a JOIN customers c ON c.id=a.customer_id
               WHERE lower(a.email)=lower(%s) AND a.password_hash IS NOT NULL AND a.email_verified_at IS NOT NULL
               FOR UPDATE OF a""",
            (email,),
        ).fetchone()

    def save_reset_code(self, account_id, code_hash: str) -> None:
        self.connection.execute(UPSERT_CODE.format(table="customer_password_resets"), (account_id, code_hash))

    def lock_pending_reset(self, email: str) -> dict | None:
        return self.connection.execute(
            """SELECT a.id,r.code_hash FROM customer_accounts a
               JOIN customer_password_resets r ON r.account_id=a.id
               WHERE lower(a.email)=lower(%s) AND a.email_verified_at IS NOT NULL
                 AND r.expires_at>now() AND r.attempts<10
               FOR UPDATE OF a,r""",
            (email,),
        ).fetchone()

    def add_reset_attempt(self, account_id) -> None:
        self.connection.execute("UPDATE customer_password_resets SET attempts=attempts+1 WHERE account_id=%s", (account_id,))

    def finish_password_reset(self, account_id, password_hash: str) -> None:
        """Troca a senha, apaga o código e encerra todas as sessões abertas da conta."""
        self.set_password(account_id, password_hash)
        self.connection.execute("DELETE FROM customer_password_resets WHERE account_id=%s", (account_id,))
        self.connection.execute("DELETE FROM customer_sessions WHERE account_id=%s", (account_id,))

    # ---------- Sessões e pedidos ----------

    def insert_session(self, account_id, token_hash: str, csrf: str, expires_at, ip_address: str | None, user_agent: str) -> None:
        self.connection.execute(
            """INSERT INTO customer_sessions(account_id,token_hash,csrf_token,expires_at,ip_address,user_agent)
               VALUES(%s,%s,%s,%s,%s,%s)""",
            (account_id, token_hash, csrf, expires_at, ip_address, user_agent),
        )

    def find_session(self, token_hash: str) -> dict | None:
        return self.connection.execute(
            """SELECT s.id AS session_id,s.csrf_token,a.id AS account_id,a.customer_id,
                      a.email,a.avatar_url,a.google_sub,a.email_verified_at,c.name,c.phone,c.address
               FROM customer_sessions s
               JOIN customer_accounts a ON a.id=s.account_id
               JOIN customers c ON c.id=a.customer_id
               WHERE s.token_hash=%s AND s.expires_at>now()""",
            (token_hash,),
        ).fetchone()

    def delete_session(self, session_id) -> None:
        self.connection.execute("DELETE FROM customer_sessions WHERE id=%s", (session_id,))

    def recent_orders(self, customer_id, limit: int = 50) -> list[dict]:
        return self.connection.execute(
            """SELECT order_number,status,payment_status,total,created_at
               FROM orders WHERE customer_id=%s AND deleted_at IS NULL
               ORDER BY created_at DESC LIMIT %s""",
            (customer_id, limit),
        ).fetchall()
