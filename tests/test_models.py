"""As entidades de app/models precisam ter exatamente as colunas das tabelas criadas pelas migrações."""
from decimal import Decimal
from uuid import uuid4

import pytest

from app.models import ALL_ENTITIES, Order, Review


def _table_columns(db, table: str) -> list[str]:
    rows = db.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name=%s ORDER BY ordinal_position",
        (table,),
    ).fetchall()
    return [row["column_name"] for row in rows]


@pytest.mark.parametrize("entity", ALL_ENTITIES, ids=lambda entity: entity.__name__)
def test_entidade_tem_as_mesmas_colunas_da_tabela(db, entity):
    assert list(entity.columns()) == _table_columns(db, entity.__table__)


def test_toda_tabela_tem_uma_entidade(db):
    tables = {row["table_name"] for row in db.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE'"
    ).fetchall()}
    assert tables - {"schema_migrations"} == {entity.__table__ for entity in ALL_ENTITIES}


def test_from_row_ignora_colunas_calculadas_e_aceita_linha_parcial():
    review = Review.from_row({"customer_name": "Maria", "rating": 5, "verified_purchase": True})
    assert review == Review(customer_name="Maria", rating=5)
    assert Review.from_row(None) is None


def test_to_dict_pode_omitir_campos_vazios():
    order_id = uuid4()
    order = Order(id=order_id, total=Decimal("50.00"))
    assert order.to_dict(skip_none=True) == {"id": order_id, "total": Decimal("50.00")}
    assert len(order.to_dict()) == len(Order.columns())


def test_entidade_lida_do_banco(db):
    db.execute("INSERT INTO categories(name,slug) VALUES('Canecas','canecas')")
    from app.models import Category

    category = Category.from_row(db.execute("SELECT * FROM categories").fetchone())
    assert (category.name, category.slug, category.active) == ("Canecas", "canecas", True)
