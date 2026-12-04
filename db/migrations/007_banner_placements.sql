-- O local do banner era texto livre: qualquer valor fora de home/products/news deixava o banner invisível
-- sem aviso. Aqui os valores antigos são corrigidos e o banco passa a aceitar só os locais que a loja mostra.
UPDATE banners
SET placement = CASE
  WHEN lower(trim(placement)) IN ('products', 'produtos') THEN 'products'
  WHEN lower(trim(placement)) IN ('news', 'novidades') THEN 'news'
  ELSE 'home'
END
WHERE placement NOT IN ('home', 'products', 'news');

ALTER TABLE banners DROP CONSTRAINT IF EXISTS banners_placement_check;
ALTER TABLE banners ADD CONSTRAINT banners_placement_check CHECK (placement IN ('home', 'products', 'news'));
