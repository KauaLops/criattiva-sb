ALTER TABLE public.reviews
  ADD COLUMN IF NOT EXISTS customer_account_id uuid
  REFERENCES public.customer_accounts(id) ON DELETE SET NULL;

ALTER TABLE public.reviews
  DROP CONSTRAINT IF EXISTS reviews_rating_check;

ALTER TABLE public.reviews
  ADD CONSTRAINT reviews_rating_check CHECK (rating BETWEEN 0 AND 5);

CREATE INDEX IF NOT EXISTS reviews_customer_account_idx
  ON public.reviews(customer_account_id)
  WHERE customer_account_id IS NOT NULL;
