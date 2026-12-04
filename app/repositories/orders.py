import uuid

from psycopg.types.json import Jsonb


class OrderRepository:
    """Consultas de pedidos (loja e painel). As escritas devem rodar dentro de uma transação."""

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

    def insert_order(self, *, order_number: str, customer_id, name: str, email: str, total, items: list, delivery: dict, payment_method: str, status: str = "recebido") -> dict:
        return self.connection.execute(
            """INSERT INTO orders(order_number,customer_id,customer_name,customer_email,total,items,delivery,status,payment_method)
               VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id,order_number,total,status,payment_status""",
            (order_number, customer_id, name, email, total, Jsonb(items), Jsonb(delivery), status, payment_method),
        ).fetchone()

    def insert_event(self, order_id, actor: str, old_status, new_status: str, note: str) -> None:
        self.connection.execute(
            "INSERT INTO order_events(order_id,actor_email,old_status,new_status,note) VALUES(%s,%s,%s,%s,%s)",
            (order_id, actor, old_status, new_status, note),
        )

    def insert_admin_event(self, order_id, admin: dict, old_status, new_status: str, note: str) -> None:
        self.connection.execute(
            "INSERT INTO order_events(order_id,admin_id,actor_email,old_status,new_status,note) VALUES(%s,%s,%s,%s,%s,%s)",
            (order_id, admin["id"], admin["email"], old_status, new_status, note),
        )

    def return_stock(self, items: list) -> None:
        """Devolve ao estoque os itens de um pedido cancelado. Itens sob encomenda não têm estoque."""
        for item in items or []:
            quantity = int(item.get("quantity", 0))
            if not item.get("product_id") or quantity <= 0:
                continue
            product_id = uuid.UUID(str(item["product_id"]))
            if item.get("made_to_order") is False:
                self.connection.execute("UPDATE products SET stock=stock+%s,updated_at=now() WHERE id=%s", (quantity, product_id))
            elif "made_to_order" not in item:
                # Pedidos antigos não guardavam made_to_order: consulta o cadastro atual do produto.
                self.connection.execute("UPDATE products SET stock=stock+%s,updated_at=now() WHERE id=%s AND made_to_order=false", (quantity, product_id))

    def history(self, order_id) -> list[dict]:
        return self.connection.execute(
            "SELECT actor_email,old_status,new_status,note,created_at FROM order_events WHERE order_id=%s ORDER BY created_at DESC",
            (order_id,),
        ).fetchall()
