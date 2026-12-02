class SettingsRepository:
    """Acesso às configurações da loja (tabela store_settings)."""

    def __init__(self, connection):
        self.connection = connection

    def get(self, key: str):
        row = self.connection.execute("SELECT value FROM store_settings WHERE setting_key=%s", (key,)).fetchone()
        return (row or {}).get("value")

    def get_dict(self, key: str) -> dict:
        value = self.get(key)
        return value if isinstance(value, dict) else {}

    def all(self) -> dict:
        rows = self.connection.execute("SELECT setting_key,value FROM store_settings").fetchall()
        return {row["setting_key"]: row["value"] for row in rows}
