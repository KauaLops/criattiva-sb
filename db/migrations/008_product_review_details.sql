-- Avaliações de produto no estilo de marketplace: etiquetas escolhidas pelo cliente, fotos,
-- a variação que ele comprou (só opções de lista, como cor e tamanho) e votos de "Útil".
ALTER TABLE public.reviews ADD COLUMN IF NOT EXISTS tags text[] NOT NULL DEFAULT '{}';
ALTER TABLE public.reviews ADD COLUMN IF NOT EXISTS photos jsonb NOT NULL DEFAULT '[]'::jsonb;
ALTER TABLE public.reviews ADD COLUMN IF NOT EXISTS variant jsonb NOT NULL DEFAULT '{}'::jsonb;

CREATE INDEX IF NOT EXISTS reviews_product_published_idx
  ON public.reviews(product_id, created_at DESC)
  WHERE deleted_at IS NULL AND approved = true;

-- Um voto por pessoa em cada avaliação. voter_hash é um código irreversível (conta do cliente ou
-- endereço + navegador), nunca o dado em si.
CREATE TABLE IF NOT EXISTS public.review_helpful_votes (
  review_id uuid NOT NULL REFERENCES public.reviews(id) ON DELETE CASCADE,
  voter_hash text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (review_id, voter_hash)
);

ALTER TABLE public.review_helpful_votes ENABLE ROW LEVEL SECURITY;
