from ..models import StoreSetting


class SettingsRepository:
    """Acesso às configurações da loja (tabela store_settings)."""

    def __init__(self, connection):
        self.connection = connection

    def get(self, key: str):
        setting = StoreSetting.from_row(self.connection.execute("SELECT setting_key,value FROM store_settings WHERE setting_key=%s", (key,)).fetchone())
        return setting.value if setting else None

    def get_dict(self, key: str) -> dict:
        value = self.get(key)
        return value if isinstance(value, dict) else {}

    def all(self) -> dict:
        rows = self.connection.execute("SELECT setting_key,value FROM store_settings").fetchall()
        settings = [StoreSetting.from_row(row) for row in rows]
        return {setting.setting_key: setting.value for setting in settings}
