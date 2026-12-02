"""Testes do controle de versões das migrações. Usa um esquema separado no banco de testes."""
import pytest

from app.migrations import MigrationError, apply_migrations, discover, migration_status


@pytest.fixture
def isolated(database):
    """Conexão com search_path num esquema próprio, para não tocar nas tabelas dos outros testes."""
    import psycopg

    with psycopg.connect(database, autocommit=True) as connection:
        connection.execute("DROP SCHEMA IF EXISTS migracoes_teste CASCADE; CREATE SCHEMA migracoes_teste;")
        yield connection
        connection.execute("DROP SCHEMA IF EXISTS migracoes_teste CASCADE")


def write(directory, name, sql):
    (directory / name).write_text(sql, encoding="utf-8")


def test_arquivos_do_projeto_seguem_o_padrao():
    versions = [migration.version for migration in discover()]
    assert versions == sorted(versions)
    assert versions[:4] == ["001", "002", "003", "004"]


def test_nome_invalido_e_recusado(tmp_path):
    write(tmp_path, "nova_tabela.sql", "SELECT 1;")
    with pytest.raises(MigrationError):
        discover(tmp_path)


def test_numero_repetido_e_recusado(tmp_path):
    write(tmp_path, "001_a.sql", "SELECT 1;")
    write(tmp_path, "001_b.sql", "SELECT 1;")
    with pytest.raises(MigrationError):
        discover(tmp_path)


def test_aplica_uma_vez_so(isolated, tmp_path):
    write(tmp_path, "001_tabela.sql", "CREATE TABLE migracoes_teste.contador(n int); INSERT INTO migracoes_teste.contador VALUES (1);")
    first = apply_migrations(isolated, tmp_path, schema="migracoes_teste")
    second = apply_migrations(isolated, tmp_path, schema="migracoes_teste")
    assert first.applied == ["001_tabela.sql"]
    assert second.applied == [] and second.skipped == ["001_tabela.sql"]
    assert isolated.execute("SELECT count(*) FROM migracoes_teste.contador").fetchone()[0] == 1


def test_migracao_com_erro_nao_fica_pela_metade(isolated, tmp_path):
    write(tmp_path, "001_ok.sql", "CREATE TABLE migracoes_teste.a(n int);")
    write(tmp_path, "002_quebrada.sql", "CREATE TABLE migracoes_teste.b(n int); SELECT * FROM tabela_que_nao_existe;")
    with pytest.raises(Exception):
        apply_migrations(isolated, tmp_path, schema="migracoes_teste")
    assert isolated.execute("SELECT to_regclass('migracoes_teste.a') IS NOT NULL").fetchone()[0]
    assert not isolated.execute("SELECT to_regclass('migracoes_teste.b') IS NOT NULL").fetchone()[0]
    status = dict(migration_status(isolated, tmp_path, schema="migracoes_teste"))
    assert status == {"001_ok.sql": "aplicada", "002_quebrada.sql": "pendente"}


def test_arquivo_alterado_depois_de_aplicado_e_avisado(isolated, tmp_path):
    write(tmp_path, "001_x.sql", "CREATE TABLE migracoes_teste.x(n int);")
    apply_migrations(isolated, tmp_path, schema="migracoes_teste")
    write(tmp_path, "001_x.sql", "CREATE TABLE migracoes_teste.x(n int, m int);")
    result = apply_migrations(isolated, tmp_path, schema="migracoes_teste")
    assert result.applied == [] and result.changed == ["001_x.sql"]


def test_migracoes_reais_registradas(database):
    """O banco de testes foi criado pelas migrações reais; todas devem estar registradas."""
    import psycopg

    with psycopg.connect(database, autocommit=True) as connection:
        assert all(state == "aplicada" for _name, state in migration_status(connection))


def test_banco_antigo_sem_controle_e_atualizado_sem_erro(database):
    """Simula o banco atual (Supabase): tabelas já existem, mas sem schema_migrations. Rodar de novo não pode quebrar."""
    import psycopg

    with psycopg.connect(database, autocommit=True) as connection:
        connection.execute("DROP TABLE public.schema_migrations")
        result = apply_migrations(connection)
        assert result.applied == [migration.path.name for migration in discover()]
        assert apply_migrations(connection).applied == []
