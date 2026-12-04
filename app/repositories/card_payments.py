"""SQL dos pagamentos com cartão. Os métodos lock_* usam FOR UPDATE e devem rodar dentro de uma transação."""
import uuid


class CardPaymentRepository:
    def __init__(self, connection):
        self.connection = connection

    def lock_customer_order(self, order_id, customer_id) -> dict | None:
        return self.connection.execute(
            """SELECT id,order_number,customer_email,total,status,payment_status,payment_method FROM orders
               WHERE id=%s AND customer_id=%s AND deleted_at IS NULL FOR UPDATE""",
            (uuid.UUID(str(order_id)), customer_id),
        ).fetchone()

    def lock_order_by_number(self, order_number: str) -> dict | None:
        return self.connection.execute(
            "SELECT id,order_number,total,status,payment_status,payment_method,items FROM orders WHERE order_number=%s AND deleted_at IS NULL FOR UPDATE",
            (order_number,),
        ).fetchone()

    def has_approved_payment(self, order_id) -> bool:
        return bool(self.connection.execute(
            "SELECT 1 FROM card_payments WHERE order_id=%s AND status='approved'", (order_id,)
        ).fetchone())

    def save(self, order_id, payment: dict) -> str | None:
        """Grava ou atualiza o pagamento pelo id do Mercado Pago e devolve a situação anterior (None se é novo).

        A notificação do mesmo pagamento pode chegar mais de uma vez.
        """
        previous = self.connection.execute(
            "SELECT status FROM card_payments WHERE provider='mercadopago' AND provider_payment_id=%s FOR UPDATE",
            (str(payment["id"]),),
        ).fetchone()
        self.connection.execute(
            """INSERT INTO card_payments(order_id,provider_payment_id,status,status_detail,amount,installments,payment_method_id)
               VALUES(%s,%s,%s,%s,%s,%s,%s)
               ON CONFLICT (provider,provider_payment_id) DO UPDATE
               SET status=EXCLUDED.status,status_detail=EXCLUDED.status_detail,updated_at=now()""",
            (
                order_id, str(payment["id"]), payment.get("status") or "", payment.get("status_detail") or "",
                payment.get("transaction_amount") or 0, payment.get("installments") or 1, payment.get("payment_method_id") or "",
            ),
        )
        return previous["status"] if previous else None

    def set_order_payment(self, order_id, *, status: str, payment_status: str) -> None:
        self.connection.execute(
            "UPDATE orders SET status=%s,payment_status=%s,updated_at=now() WHERE id=%s",
            (status, payment_status, order_id),
        )
