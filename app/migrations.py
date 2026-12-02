"""Migrações versionadas do banco.

Cada arquivo de db/migrations/ é aplicado uma única vez, em ordem, dentro de uma transação,
e registrado na tabela schema_migrations com o checksum do conteúdo.
Para mudar o banco, crie um arquivo novo (ex.: 005_descricao.sql); não edite um arquivo já aplicado.
"""
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / "db" / "migrations"
FILENAME_PATTERN = re.compile(r"^(\d{3})_[a-z0-9_]+\.sql$")
# Número fixo para o lock: impede que dois processos migrem o banco ao mesmo tempo.
ADVISORY_LOCK_ID = 7_406_311_501

CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS {schema}.schema_migrations (
  version text PRIMARY KEY,
  filename text NOT NULL,
  checksum text NOT NULL,
  applied_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE {schema}.schema_migrations ENABLE ROW LEVEL SECURITY;
"""


class MigrationError(RuntimeError):
    pass


def _identifier(schema: str) -> str:
    if not re.fullmatch(r"[a-z_][a-z0-9_]*", schema):
        raise MigrationError("Nome de esquema inválido.")
    return schema


def _table(schema: str) -> str:
    return f"{_identifier(schema)}.schema_migrations"


@dataclass(frozen=True)
class Migration:
    version: str
    path: Path

    @property
    def sql(self) -> str:
        return self.path.read_text(encoding="utf-8")

    @property
    def checksum(self) -> str:
        # Ignora diferenças de fim de linha (Windows/Linux) no checksum.
        return hashlib.sha256(self.sql.replace("\r\n", "\n").encode("utf-8")).hexdigest()


@dataclass
class MigrationResult:
    applied: list[str]
    skipped: list[str]
    changed: list[str]


def discover(directory: Path = MIGRATIONS_DIR) -> list[Migration]:
    migrations = []
    for path in sorted(directory.glob("*.sql")):
        match = FILENAME_PATTERN.match(path.name)
        if not match:
            raise MigrationError(f"Nome de migração inválido: {path.name}. Use o formato 005_descricao.sql.")
        migrations.append(Migration(match.group(1), path))
    versions = [migration.version for migration in migrations]
    duplicated = sorted({version for version in versions if versions.count(version) > 1})
    if duplicated:
        raise MigrationError(f"Há mais de uma migração com o número {', '.join(duplicated)}.")
    return migrations


def apply_migrations(connection, directory: Path = MIGRATIONS_DIR, schema: str = "public") -> MigrationResult:
    """Aplica as migrações pendentes. A conexão precisa estar em autocommit."""
    table = _table(schema)
    migrations = discover(directory)
    connection.execute("SELECT pg_advisory_lock(%s)", (ADVISORY_LOCK_ID,))
    try:
        connection.execute(CREATE_TABLE.format(schema=_identifier(schema)), prepare=False)
        applied = {
            row[0]: row[1]
            for row in connection.execute(f"SELECT version, checksum FROM {table}").fetchall()
        }
        result = MigrationResult(applied=[], skipped=[], changed=[])
        for migration in migrations:
            if migration.version in applied:
                result.skipped.append(migration.path.name)
                if applied[migration.version] != migration.checksum:
                    result.changed.append(migration.path.name)
                continue
            with connection.transaction():
                connection.execute(migration.sql, prepare=False)
                connection.execute(
                    f"INSERT INTO {table}(version, filename, checksum) VALUES (%s, %s, %s)",
                    (migration.version, migration.path.name, migration.checksum),
                )
            result.applied.append(migration.path.name)
        return result
    finally:
        connection.execute("SELECT pg_advisory_unlock(%s)", (ADVISORY_LOCK_ID,))


def migration_status(connection, directory: Path = MIGRATIONS_DIR, schema: str = "public") -> list[tuple[str, str]]:
    """Lista (arquivo, situação) sem alterar o banco."""
    table = _table(schema)
    exists = connection.execute("SELECT to_regclass(%s) IS NOT NULL", (table,)).fetchone()[0]
    applied = {}
    if exists:
        applied = {row[0]: row[1] for row in connection.execute(f"SELECT version, checksum FROM {table}").fetchall()}
    status = []
    for migration in discover(directory):
        if migration.version not in applied:
            status.append((migration.path.name, "pendente"))
        elif applied[migration.version] != migration.checksum:
            status.append((migration.path.name, "aplicada, mas o arquivo foi alterado depois"))
        else:
            status.append((migration.path.name, "aplicada"))
    return status
