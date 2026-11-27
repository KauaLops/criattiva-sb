CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS admins (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text NOT NULL,
  email text NOT NULL UNIQUE,
  password_hash text NOT NULL,
  role text NOT NULL CHECK (role IN ('principal', 'conteudo', 'vendas')),
  active boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS admins_single_principal_idx ON admins(role) WHERE role = 'principal';

CREATE TABLE IF NOT EXISTS admin_sessions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  admin_id uuid NOT NULL REFERENCES admins(id) ON DELETE CASCADE,
  token_hash text NOT NULL UNIQUE,
  csrf_token text NOT NULL,
  expires_at timestamptz NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  ip_address inet,
  user_agent text
);
CREATE INDEX IF NOT EXISTS admin_sessions_expiry_idx ON admin_sessions(expires_at);

CREATE TABLE IF NOT EXISTS admin_password_resets (
  id bigserial PRIMARY KEY,
  admin_id uuid NOT NULL REFERENCES admins(id) ON DELETE CASCADE,
  token_hash text NOT NULL UNIQUE,
  expires_at timestamptz NOT NULL,
  used_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS audit_logs (
  id bigserial PRIMARY KEY,
  admin_id uuid REFERENCES admins(id) ON DELETE SET NULL,
  actor_email text NOT NULL,
  action text NOT NULL,
  entity text NOT NULL,
  entity_id text,
  details jsonb NOT NULL DEFAULT '{}'::jsonb,
  result text NOT NULL DEFAULT 'success',
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS categories (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text NOT NULL,
  slug text NOT NULL UNIQUE,
  description text NOT NULL DEFAULT '',
  sort_order integer NOT NULL DEFAULT 0,
  active boolean NOT NULL DEFAULT true,
  deleted_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS products (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  title text NOT NULL,
  slug text NOT NULL UNIQUE,
  description text NOT NULL DEFAULT '',
  category_id uuid REFERENCES categories(id) ON DELETE SET NULL,
  price numeric(12,2) NOT NULL DEFAULT 0 CHECK (price >= 0),
  compare_at_price numeric(12,2) CHECK (compare_at_price IS NULL OR compare_at_price >= 0),
  stock integer NOT NULL DEFAULT 0 CHECK (stock >= 0),
  made_to_order boolean NOT NULL DEFAULT false,
  custom_options jsonb NOT NULL DEFAULT '[]'::jsonb,
  images jsonb NOT NULL DEFAULT '[]'::jsonb,
  featured boolean NOT NULL DEFAULT false,
  active boolean NOT NULL DEFAULT true,
  deleted_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS news (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  title text NOT NULL,
  slug text NOT NULL UNIQUE,
  excerpt text NOT NULL DEFAULT '',
  body text NOT NULL DEFAULT '',
  category text NOT NULL DEFAULT 'Novidades',
  image_url text NOT NULL DEFAULT '',
  video_url text NOT NULL DEFAULT '',
  status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'scheduled', 'published')),
  publish_at timestamptz,
  featured boolean NOT NULL DEFAULT false,
  deleted_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE news DROP CONSTRAINT IF EXISTS news_slug_key;
DROP INDEX IF EXISTS news_slug_key;
CREATE UNIQUE INDEX IF NOT EXISTS news_active_slug_uidx ON news(slug) WHERE deleted_at IS NULL;

CREATE TABLE IF NOT EXISTS banners (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  title text NOT NULL,
  description text NOT NULL DEFAULT '',
  image_url text NOT NULL DEFAULT '',
  button_text text NOT NULL DEFAULT '',
  button_url text NOT NULL DEFAULT '',
  placement text NOT NULL DEFAULT 'home',
  active boolean NOT NULL DEFAULT true,
  sort_order integer NOT NULL DEFAULT 0,
  starts_at timestamptz,
  ends_at timestamptz,
  deleted_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS pages (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  title text NOT NULL,
  slug text NOT NULL UNIQUE,
  content text NOT NULL DEFAULT '',
  image_url text NOT NULL DEFAULT '',
  status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'published')),
  system_page boolean NOT NULL DEFAULT false,
  deleted_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS customers (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text NOT NULL,
  email text NOT NULL,
  phone text NOT NULL DEFAULT '',
  address jsonb NOT NULL DEFAULT '{}'::jsonb,
  deleted_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS customers_email_idx ON customers(lower(email));
CREATE UNIQUE INDEX IF NOT EXISTS customers_email_unique_idx ON customers(lower(email)) WHERE deleted_at IS NULL;

CREATE TABLE IF NOT EXISTS orders (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  order_number text NOT NULL UNIQUE,
  customer_id uuid REFERENCES customers(id) ON DELETE SET NULL,
  customer_name text NOT NULL DEFAULT '',
  customer_email text NOT NULL DEFAULT '',
  status text NOT NULL DEFAULT 'recebido' CHECK (status IN ('aguardando_pagamento', 'recebido', 'em_producao', 'enviado', 'concluido', 'cancelado')),
  payment_status text NOT NULL DEFAULT 'pendente' CHECK (payment_status IN ('pendente', 'pago', 'reembolsado')),
  payment_method text NOT NULL DEFAULT 'A combinar',
  total numeric(12,2) NOT NULL DEFAULT 0 CHECK (total >= 0),
  items jsonb NOT NULL DEFAULT '[]'::jsonb,
  delivery jsonb NOT NULL DEFAULT '{}'::jsonb,
  notes text NOT NULL DEFAULT '',
  deleted_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE orders ADD COLUMN IF NOT EXISTS payment_method text NOT NULL DEFAULT 'A combinar';
ALTER TABLE orders DROP CONSTRAINT IF EXISTS orders_status_check;
ALTER TABLE orders ADD CONSTRAINT orders_status_check CHECK (status IN ('aguardando_pagamento', 'recebido', 'em_producao', 'enviado', 'concluido', 'cancelado'));

CREATE TABLE IF NOT EXISTS quote_requests (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text NOT NULL,
  email text NOT NULL,
  phone text NOT NULL DEFAULT '',
  details text NOT NULL,
  status text NOT NULL DEFAULT 'nova' CHECK (status IN ('nova', 'em_atendimento', 'respondida', 'concluida', 'arquivada')),
  admin_notes text NOT NULL DEFAULT '',
  deleted_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS order_events (
  id bigserial PRIMARY KEY,
  order_id uuid NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
  admin_id uuid REFERENCES admins(id) ON DELETE SET NULL,
  actor_email text NOT NULL,
  old_status text,
  new_status text,
  note text NOT NULL DEFAULT '',
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS reviews (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  product_id uuid REFERENCES products(id) ON DELETE SET NULL,
  customer_name text NOT NULL,
  rating integer NOT NULL CHECK (rating BETWEEN 1 AND 5),
  comment text NOT NULL DEFAULT '',
  approved boolean NOT NULL DEFAULT false,
  featured boolean NOT NULL DEFAULT false,
  deleted_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS policies (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  policy_key text NOT NULL UNIQUE,
  title text NOT NULL,
  content text NOT NULL DEFAULT '',
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS policy_versions (
  id bigserial PRIMARY KEY,
  policy_id uuid NOT NULL REFERENCES policies(id) ON DELETE CASCADE,
  title text NOT NULL,
  content text NOT NULL,
  changed_by text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS store_settings (
  setting_key text PRIMARY KEY,
  value jsonb NOT NULL,
  updated_at timestamptz NOT NULL DEFAULT now()
);

INSERT INTO store_settings(setting_key, value) VALUES
  ('company', '{"name":"Criattiva.sb","cnpj":"","address":"","phone":"","whatsapp":"","email":"","instagram":"","hours":""}'),
  ('branding', '{"logo":"","favicon":"","primaryColor":"#01404f","secondaryColor":"#e4f1f1","backgroundColor":"#fbfdfd"}'),
  ('home', '{"title":"Feito com carinho, pensado para você","description":"Peças criativas e personalizadas para deixar cada momento ainda mais especial.","buttonText":"Conheça os produtos","buttonUrl":"#produtos","showProducts":true,"showNews":true,"showAbout":true,"showReviews":true,"showQuote":true,"productsTitle":"Feitas para encantar.","productsDescription":"Encontre algo especial para você ou para presentear.","newsTitle":"Novidades por aqui.","newsDescription":"Novas ideias e coleções para acompanhar de perto.","aboutTitle":"Pequenos detalhes. Grandes memórias.","promoTitle":"Tem uma ideia em mente?","promoDescription":"A gente ajuda a transformar em algo especial.","quoteTitle":"Conte sua ideia para a gente.","quoteDescription":"Envie sua solicitação de orçamento e nossa equipe conversa com você."}'),
  ('footer', '{"about":"Criatividade em cada detalhe.","paymentMethods":"Pix, cartão e dinheiro","shipping":"Consulte as opções de entrega"}'),
  ('maintenance', '{"enabled":false,"message":"Estamos preparando novidades. Voltamos em breve!"}'),
  ('seo', '{"title":"Criattiva.sb — Personalizados com carinho","description":"Produtos criativos e personalizados para momentos especiais."}'),
  ('header_menu', '{"items":[]}'),
  ('payments', '{"methods":["Pix","Cartão","Dinheiro"]}'),
  ('shipping', '{"methods":["Entrega a domicílio","Busca na Loja"],"originZip":"58580000"}'),
  ('automessages', '{"orderReceived":"Recebemos seu pedido. Nossa equipe entrará em contato."}')
ON CONFLICT (setting_key) DO NOTHING;

UPDATE store_settings
SET value = jsonb_set(value, '{methods}', '["Pix","Cartão","Dinheiro"]'::jsonb), updated_at = now()
WHERE setting_key = 'payments' AND value->'methods' = '["A combinar"]'::jsonb;

UPDATE store_settings AS settings
SET value = jsonb_set(settings.value, '{methods}', COALESCE((
  SELECT jsonb_agg(method ORDER BY ordinal)
  FROM jsonb_array_elements(settings.value->'methods') WITH ORDINALITY AS configured(method, ordinal)
  WHERE lower(trim(CASE jsonb_typeof(method) WHEN 'string' THEN method #>> '{}' WHEN 'object' THEN method->>'name' ELSE '' END)) NOT LIKE 'entrega%'
    AND lower(trim(CASE jsonb_typeof(method) WHEN 'string' THEN method #>> '{}' WHEN 'object' THEN method->>'name' ELSE '' END)) NOT LIKE 'retirada%'
    AND lower(trim(CASE jsonb_typeof(method) WHEN 'string' THEN method #>> '{}' WHEN 'object' THEN method->>'name' ELSE '' END)) NOT LIKE 'busca na loja%'
), '["Pix","Cartão","Dinheiro"]'::jsonb), true), updated_at = now()
WHERE setting_key = 'payments' AND jsonb_typeof(settings.value->'methods') = 'array';

UPDATE store_settings AS settings
SET value = jsonb_set(settings.value, '{methods}', COALESCE((
  SELECT jsonb_agg(method ORDER BY ordinal)
  FROM jsonb_array_elements(settings.value->'methods') WITH ORDINALITY AS configured(method, ordinal)
  WHERE lower(trim(CASE jsonb_typeof(method) WHEN 'string' THEN method #>> '{}' WHEN 'object' THEN method->>'name' ELSE '' END)) NOT LIKE 'pix%'
    AND lower(trim(CASE jsonb_typeof(method) WHEN 'string' THEN method #>> '{}' WHEN 'object' THEN method->>'name' ELSE '' END)) NOT LIKE 'cartão%'
    AND lower(trim(CASE jsonb_typeof(method) WHEN 'string' THEN method #>> '{}' WHEN 'object' THEN method->>'name' ELSE '' END)) NOT LIKE 'cartao%'
    AND lower(trim(CASE jsonb_typeof(method) WHEN 'string' THEN method #>> '{}' WHEN 'object' THEN method->>'name' ELSE '' END)) NOT LIKE 'dinheiro%'
), '["A combinar"]'::jsonb), true), updated_at = now()
WHERE setting_key = 'shipping' AND jsonb_typeof(settings.value->'methods') = 'array';

UPDATE store_settings
SET value = jsonb_set(value, '{paymentMethods}', '"Pix, cartão e dinheiro"'::jsonb), updated_at = now()
WHERE setting_key = 'footer' AND value->>'paymentMethods' = 'Pix, cartão e transferência';

INSERT INTO policies(policy_key, title, content) VALUES
  ('termos', 'Termos de Serviço', 'Atualize este texto no painel administrativo.'),
  ('privacidade', 'Política de Privacidade', 'Atualize este texto no painel administrativo.'),
  ('cookies', 'Política de Cookies', 'Atualize este texto no painel administrativo.'),
  ('entregas', 'Política de Entregas', 'Atualize este texto no painel administrativo.'),
  ('trocas', 'Política de Trocas e Devoluções', 'Atualize este texto no painel administrativo.'),
  ('personalizados', 'Política de Produtos Personalizados', 'Atualize este texto no painel administrativo.')
ON CONFLICT (policy_key) DO NOTHING;

INSERT INTO pages(title, slug, content, status, system_page) VALUES
  ('Sobre a Criattiva.sb', 'sobre', 'Conte um pouco da história da sua marca.', 'published', true),
  ('Contato', 'contato', 'Entre em contato com a nossa equipe.', 'published', true)
ON CONFLICT (slug) DO NOTHING;

-- The app accesses PostgreSQL only through its trusted server connection.
-- Keep Supabase Data API roles from reading these public-schema tables directly.
ALTER TABLE public.admins ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.admin_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.admin_password_resets ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.products ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.news ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.banners ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.pages ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.customers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.quote_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.order_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.reviews ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.policies ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.policy_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.store_settings ENABLE ROW LEVEL SECURITY;
