"""SQL das avaliações da loja. Só contam avaliações de contas com e-mail confirmado e aprovadas pela equipe."""

from psycopg.types.json import Jsonb

from ..models import Review

# Compra verificada: a conta tem pelo menos um pedido pago ou concluído que não foi cancelado nem reembolsado.
VERIFIED_PURCHASE = """EXISTS (
    SELECT 1 FROM orders o
    WHERE o.customer_id=a.customer_id AND o.deleted_at IS NULL
      AND o.status NOT IN ('cancelado','reembolsado')
      AND (o.status='concluido' OR o.payment_status='pago'))"""

# Compra verificada deste produto: um pedido pago ou concluído da conta que tem o produto entre os itens.
BOUGHT_PRODUCT = """EXISTS (
    SELECT 1 FROM orders o
    WHERE o.customer_id=%s AND o.deleted_at IS NULL
      AND o.status<>'cancelado' AND o.payment_status<>'reembolsado'
      AND (o.status='concluido' OR o.payment_status='pago')
      AND EXISTS (SELECT 1 FROM jsonb_array_elements(o.items) item WHERE item->>'product_id'=%s::text))"""

PUBLISHED = """FROM reviews r
    JOIN customer_accounts a ON a.id=r.customer_account_id AND a.email_verified_at IS NOT NULL
    WHERE r.approved=true AND r.deleted_at IS NULL"""


class ReviewRepository:
    def __init__(self, connection):
        self.connection = connection

    def published(self, limit: int = 12) -> list[tuple[Review, bool]]:
        """Avaliações publicadas, cada uma com o indicador de compra verificada."""
        rows = self.connection.execute(
            f"""SELECT r.customer_name,r.rating,r.comment,r.created_at,{VERIFIED_PURCHASE} AS verified_purchase
                {PUBLISHED}
                ORDER BY r.featured DESC,r.created_at DESC LIMIT %s""",
            (limit,),
        ).fetchall()
        return [(Review.from_row(row), row["verified_purchase"]) for row in rows]

    def summary(self) -> dict:
        row = self.connection.execute(f"SELECT count(*) AS total, round(avg(r.rating)::numeric, 1) AS average {PUBLISHED}").fetchone()
        return {"total": row["total"], "average": float(row["average"]) if row["average"] is not None else None}

    def distribution(self) -> dict:
        """Quantas avaliações publicadas há de cada nota, de 5 a 1 (loja e produtos juntos)."""
        rows = self.connection.execute(f"SELECT r.rating,count(*) AS total {PUBLISHED} GROUP BY r.rating").fetchall()
        counts = {row["rating"]: row["total"] for row in rows}
        return {str(star): counts.get(star, 0) for star in range(5, 0, -1)}

    def highlights(self, limit: int = 12, min_rating: int = 4) -> list[tuple[Review, bool, dict | None]]:
        """As melhores avaliações para o carrossel da home: só notas a partir de min_rating, destacadas primeiro,
        depois as notas mais altas e as mais recentes. Avaliação de produto traz o nome e o link do produto."""
        rows = self.connection.execute(
            f"""SELECT r.customer_name,r.rating,r.comment,r.created_at,r.tags,r.photos,{VERIFIED_PURCHASE} AS verified_purchase,
                       p.title AS product_title,p.slug AS product_slug
                FROM reviews r
                JOIN customer_accounts a ON a.id=r.customer_account_id AND a.email_verified_at IS NOT NULL
                LEFT JOIN products p ON p.id=r.product_id AND p.active=true AND p.deleted_at IS NULL
                WHERE r.approved=true AND r.deleted_at IS NULL AND r.rating>=%s
                ORDER BY r.featured DESC,r.rating DESC,r.created_at DESC LIMIT %s""",
            (min_rating, limit),
        ).fetchall()
        return [
            (
                Review.from_row(row),
                row["verified_purchase"],
                {"title": row["product_title"], "slug": row["product_slug"]} if row["product_slug"] else None,
            )
            for row in rows
        ]

    def account_has_review(self, account_id) -> bool:
        row = self.connection.execute(
            "SELECT 1 FROM reviews WHERE customer_account_id=%s AND product_id IS NULL AND deleted_at IS NULL LIMIT 1",
            (account_id,),
        ).fetchone()
        return row is not None

    def for_product(self, product_id, limit: int = 200) -> list[tuple[Review, bool, int]]:
        """Avaliações publicadas de um produto, com o selo de quem comprou e quantas pessoas acharam útil."""
        verified = BOUGHT_PRODUCT.replace("o.customer_id=%s", "o.customer_id=a.customer_id").replace("=%s::text", "=r.product_id::text")
        rows = self.connection.execute(
            f"""SELECT r.id,r.customer_name,r.rating,r.comment,r.created_at,r.tags,r.photos,r.variant,{verified} AS verified_purchase,
                       (SELECT count(*) FROM review_helpful_votes v WHERE v.review_id=r.id)::int AS helpful
                {PUBLISHED} AND r.product_id=%s
                ORDER BY r.featured DESC,r.created_at DESC LIMIT %s""",
            (product_id, limit),
        ).fetchall()
        return [(Review.from_row(row), row["verified_purchase"], row["helpful"]) for row in rows]

    def add_helpful_vote(self, review_id, voter: str) -> int | None:
        """Registra um voto de "Útil" (um por pessoa). Devolve o total, ou None se a avaliação não está publicada."""
        published = self.connection.execute(f"SELECT 1 {PUBLISHED} AND r.id=%s AND r.product_id IS NOT NULL", (review_id,)).fetchone()
        if not published:
            return None
        self.connection.execute(
            "INSERT INTO review_helpful_votes(review_id,voter_hash) VALUES(%s,%s) ON CONFLICT DO NOTHING", (review_id, voter)
        )
        return self.connection.execute("SELECT count(*)::int AS total FROM review_helpful_votes WHERE review_id=%s", (review_id,)).fetchone()["total"]

    def product_summary(self, product_id) -> dict:
        """Média, total e quantas avaliações há de cada nota (1 a 5) para o produto."""
        rows = self.connection.execute(
            f"SELECT r.rating,count(*) AS total {PUBLISHED} AND r.product_id=%s GROUP BY r.rating", (product_id,)
        ).fetchall()
        counts = {star: 0 for star in range(1, 6)}
        for row in rows:
            if row["rating"] in counts:
                counts[row["rating"]] += row["total"]
        total = sum(row["total"] for row in rows)
        average = round(sum(row["rating"] * row["total"] for row in rows) / total, 1) if total else None
        return {"total": total, "average": average, "distribution": {str(star): counts[star] for star in range(5, 0, -1)}}

    def customer_bought_product(self, customer_id, product_id) -> bool:
        return bool(self.connection.execute(f"SELECT {BOUGHT_PRODUCT} AS bought", (customer_id, product_id)).fetchone()["bought"])

    def account_has_product_review(self, account_id, product_id) -> bool:
        row = self.connection.execute(
            "SELECT 1 FROM reviews WHERE customer_account_id=%s AND product_id=%s AND deleted_at IS NULL LIMIT 1",
            (account_id, product_id),
        ).fetchone()
        return row is not None

    def insert(self, review: Review) -> None:
        self.connection.execute(
            "INSERT INTO reviews(product_id,customer_account_id,customer_name,rating,comment,tags,photos,variant) VALUES(%s,%s,%s,%s,%s,%s,%s,%s)",
            (review.product_id, review.customer_account_id, review.customer_name, review.rating, review.comment,
             review.tags or [], Jsonb(review.photos or []), Jsonb(review.variant or {})),
        )
