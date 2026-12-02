-- Índices para as listagens paginadas do painel (ordenação por data e filtros mais usados).
-- Todos são parciais: só cobrem registros fora da lixeira, que são os listados.
CREATE INDEX IF NOT EXISTS orders_active_created_idx ON public.orders(created_at DESC) WHERE deleted_at IS NULL;
CREATE INDEX IF NOT EXISTS orders_active_status_idx ON public.orders(status) WHERE deleted_at IS NULL;
CREATE INDEX IF NOT EXISTS products_active_created_idx ON public.products(created_at DESC) WHERE deleted_at IS NULL;
CREATE INDEX IF NOT EXISTS products_active_category_idx ON public.products(category_id) WHERE deleted_at IS NULL;
CREATE INDEX IF NOT EXISTS customers_active_created_idx ON public.customers(created_at DESC) WHERE deleted_at IS NULL;
CREATE INDEX IF NOT EXISTS quote_requests_active_created_idx ON public.quote_requests(created_at DESC) WHERE deleted_at IS NULL;
CREATE INDEX IF NOT EXISTS reviews_active_created_idx ON public.reviews(created_at DESC) WHERE deleted_at IS NULL;
-- Histórico de um pedido (tela de detalhes e /history).
CREATE INDEX IF NOT EXISTS order_events_order_created_idx ON public.order_events(order_id, created_at DESC);
