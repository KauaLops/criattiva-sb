-- Pagamentos com cartão processados pelo Mercado Pago. Os dados do cartão nunca chegam ao servidor:
-- guardamos só o identificador do pagamento no Mercado Pago, a situação e o valor cobrado.
CREATE TABLE IF NOT EXISTS card_payments (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  order_id uuid NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
  provider text NOT NULL DEFAULT 'mercadopago',
  provider_payment_id text NOT NULL,
  status text NOT NULL,
  status_detail text NOT NULL DEFAULT '',
  amount numeric(12,2) NOT NULL CHECK (amount >= 0),
  installments integer NOT NULL DEFAULT 1,
  payment_method_id text NOT NULL DEFAULT '',
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (provider, provider_payment_id)
);
CREATE INDEX IF NOT EXISTS card_payments_order_idx ON card_payments(order_id);
ALTER TABLE public.card_payments ENABLE ROW LEVEL SECURITY;
