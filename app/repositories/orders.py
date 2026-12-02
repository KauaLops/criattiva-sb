import uuid

from psycopg.types.json import Jsonb


class OrderRepository:
    """Consultas usadas na criação de pedidos. Deve ser usado dentro de uma transação."""

    def __init__(self, connection):
        self.connection = connection

    def lock_products(self, product_ids) -> list[dict]:
        """Bloqueia as linhas dos produtos até o fim da transação, evitando vender o mesmo estoque duas vezes."""
        return self.connection.execute(
            "SELECT id,title,slug,price,stock,made_to_order,active,custom_options FROM products "
            "WHERE id=ANY(%s::uuid[]) AND deleted_at IS NULL ORDER BY id FOR UPDATE",
            ([uuid.UUID(str(product_id)) for product_id in product_ids],),
        ).fetchall()

    def decrement_stock(self, product_id, quantity: int) -> None:
        self.connection.execute("UPDATE products SET stock=stock-%s,updated_at=now() WHERE id=%s", (quantity, product_id))

    def update_customer_contact(self, customer_id, name: str, email: str, phone: str, address: dict) -> None:
        self.connection.execute(
            "UPDATE customers SET name=%s,email=%s,phone=%s,address=%s,updated_at=now() WHERE id=%s",
            (name, email, phone, Jsonb(address), customer_id),
        )

    def insert_order(self, *, order_number: str, customer_id, name: str, email: str, total, items: list, delivery: dict, payment_method: str) -> dict:
        return self.connection.execute(
            """INSERT INTO orders(order_number,customer_id,customer_name,customer_email,total,items,delivery,status,payment_method)
               VALUES(%s,%s,%s,%s,%s,%s,%s,'recebido',%s) RETURNING id,order_number,total,status,payment_status""",
            (order_number, customer_id, name, email, total, Jsonb(items), Jsonb(delivery), payment_method),
        ).fetchone()

    def insert_event(self, order_id, actor: str, old_status, new_status: str, note: str) -> None:
        self.connection.execute(
            "INSERT INTO order_events(order_id,actor_email,old_status,new_status,note) VALUES(%s,%s,%s,%s,%s)",
            (order_id, actor, old_status, new_status, note),
        )
