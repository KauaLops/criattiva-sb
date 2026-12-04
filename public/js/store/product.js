// Loja: página do produto (/produto/<slug>), com fotos à esquerda, informações à direita e, embaixo,
// as avaliações de quem já comprou. Os arquivos de public/js/store/ compartilham o escopo global.

const PRODUCT_PATH = /^\/produto\/([^/]+)\/?$/;
const PRODUCT_REVIEWS_ID = 'avaliacoes-produto';
const PRODUCT_QUOTE_ID = 'orcamento-produto';
let productPage = null,
  productReviewPending = false;

function productHref(product) {
  return product?.slug ? `/produto/${encodeURIComponent(product.slug)}` : '#produtos';
}
function currentProductSlug() {
  const match = location.pathname.match(PRODUCT_PATH);
  if (!match) return '';
  try {
    return decodeURIComponent(match[1]);
  } catch {
    return '';
  }
}
function productImages(product) {
  return (Array.isArray(product.images) ? product.images : []).map(safeImage).filter(Boolean);
}
function productPaymentCopy() {
  const methods = storeData.settings?.payments?.methods;
  const names = (Array.isArray(methods) ? methods : [])
    .map((item) => (typeof item === 'string' ? item : item?.name))
    .filter(Boolean);
  if (!names.length) return 'Formas de pagamento combinadas com a loja.';
  const list = names.length > 1 ? `${names.slice(0, -1).join(', ')} ou ${names[names.length - 1]}` : names[0];
  return `Pagamento via ${list}.`;
}
function productAvailability(product) {
  if (product.made_to_order)
    return '<p class="product-stock good">Feito sob encomenda: produzimos depois da confirmação do pedido.</p>';
  const stock = Number(product.stock);
  if (stock <= 0) return '<p class="product-stock bad">Esgotado no momento.</p>';
  if (stock <= 5)
    return `<p class="product-stock warning">Últimas ${stock} ${stock === 1 ? 'unidade' : 'unidades'}.</p>`;
  return '<p class="product-stock good">Em estoque, pronto para envio.</p>';
}
function productRatingLine(summary) {
  if (!summary?.total) return '<a class="product-rating-link" href="#avaliacoes-produto">Ainda sem avaliações</a>';
  const average = String(summary.average).replace('.', ',');
  return `<a class="product-rating-link" href="#avaliacoes-produto">${starsMarkup(Math.round(summary.average))}<b>${escapeHtml(average)}</b><span>(${summary.total} ${summary.total === 1 ? 'avaliação' : 'avaliações'})</span></a>`;
}
function productGalleryMarkup(product) {
  const images = productImages(product),
    sale = product.compare_at_price && Number(product.compare_at_price) > Number(product.price);
  const main = images.length
    ? `<img id="product-main-image" src="${escapeHtml(images[0])}" alt="${escapeHtml(product.title)}">`
    : '<span class="product-placeholder" aria-hidden="true">✿</span>';
  const thumbs =
    images.length > 1
      ? `<div class="product-thumbs" role="list">${images
          .map(
            (image, index) =>
              `<button type="button" role="listitem" class="product-thumb${index === 0 ? ' selected' : ''}" data-product-photo="${index}" aria-label="Ver foto ${index + 1} de ${images.length}" aria-pressed="${index === 0}"><img src="${escapeHtml(image)}" alt="" loading="lazy"></button>`,
          )
          .join('')}</div>`
      : '';
  return `<div class="product-gallery"><div class="product-main-photo">${main}${sale ? '<span class="product-tag">OFERTA</span>' : ''}</div>${thumbs}</div>`;
}
function productPageMarkup(data) {
  const product = data.product,
    sale = product.compare_at_price && Number(product.compare_at_price) > Number(product.price),
    unavailable = Number(product.stock) <= 0 && !product.made_to_order,
    category = product.category_name ? escapeHtml(product.category_name) : '';
  const breadcrumb = `<nav class="product-breadcrumb" aria-label="Você está em"><a href="/">Início</a><span aria-hidden="true">/</span><a href="/#produtos">Produtos</a>${category ? `<span aria-hidden="true">/</span><span>${category}</span>` : ''}<span aria-hidden="true">/</span><strong aria-current="page">${escapeHtml(product.title)}</strong></nav>`;
  const details = `<div class="product-details"><span class="section-kicker">${category ? category.toLocaleUpperCase('pt-BR') : 'CRIATTIVA'}</span><h1 id="product-title">${escapeHtml(product.title)}</h1>${productRatingLine(data.reviewSummary)}<p class="product-page-description">${escapeHtml(product.description || 'Feito com carinho, especialmente para você.')}</p><div class="product-page-price">${money(product.price)}${sale ? ` <del>${money(product.compare_at_price)}</del>` : ''}</div><p class="product-page-payment">${escapeHtml(productPaymentCopy())}</p>${productAvailability(product)}<div class="product-page-actions"><button type="button" class="store-button" data-add="${escapeHtml(product.id)}" ${unavailable ? 'disabled' : ''}>${unavailable ? 'Indisponível' : 'Adicionar à sacola <span aria-hidden="true">→</span>'}</button><button type="button" class="store-button store-button-outline" data-product-quote-open aria-controls="${PRODUCT_QUOTE_ID}" aria-expanded="false">Pedir um orçamento personalizado <span aria-hidden="true">✎</span></button><span class="product-quote-hint">Quer mudar cor, nome, tamanho ou quantidade? A gente faz do seu jeito.</span></div><ul class="product-perks"><li><span aria-hidden="true">✓</span>Nossa equipe confirma os detalhes da personalização.</li><li><span aria-hidden="true">↗</span>Calcule a entrega pelo CEP ao finalizar o pedido.</li></ul></div>`;
  return `<section class="store-section product-page" aria-labelledby="product-title">${breadcrumb}<div class="product-layout">${productGalleryMarkup(product)}${details}</div><div id="${PRODUCT_QUOTE_ID}" class="product-quote" hidden></div></section>${productReviewsMarkup(data)}`;
}
function productNotFoundMarkup(message) {
  return `<section class="store-section product-page"><div class="news-empty"><strong>${escapeHtml(message)}</strong><span>Ele pode ter saído da vitrine. Veja os outros produtos da loja.</span><a class="store-button" href="/#produtos">Ver produtos</a></div></section>`;
}
async function renderProductPage(slug) {
  configureBrand(storeData.settings);
  renderNav();
  const main = $('#store-main');
  main.innerHTML = '<div class="store-loading">Carregando o produto…</div>';
  try {
    const response = await fetch(`/api/v1/public/products/${encodeURIComponent(slug)}`);
    const data = await response.json().catch(() => ({}));
    if (response.status === 404) {
      main.innerHTML = productNotFoundMarkup('Não encontramos este produto.');
      return;
    }
    if (!response.ok) throw new Error(data.error || 'Não foi possível carregar o produto.');
    productPage = data;
    // A sacola procura o produto em storeData.products; a vitrine só traz os mais recentes.
    const index = storeData.products.findIndex((item) => item.id === data.product.id);
    if (index >= 0) storeData.products[index] = { ...storeData.products[index], ...data.product };
    else storeData.products.push(data.product);
    document.title = `${data.product.title} · Criattiva.sb`;
    main.innerHTML = productPageMarkup(data);
    if (location.hash === `#${PRODUCT_REVIEWS_ID}`) $(`#${PRODUCT_REVIEWS_ID}`)?.scrollIntoView();
  } catch (error) {
    main.innerHTML = productNotFoundMarkup(error.message || 'Não foi possível carregar o produto.');
  } finally {
    renderFooter();
  }
}
function showProductPhoto(index) {
  const images = productImages(productPage?.product || {}),
    image = $('#product-main-image');
  if (!image || !images[index]) return;
  image.src = images[index];
  $$('[data-product-photo]').forEach((button) => {
    const selected = Number(button.dataset.productPhoto) === index;
    button.classList.toggle('selected', selected);
    button.setAttribute('aria-pressed', String(selected));
  });
}
// O resumo, os filtros, a lista e o formulário das avaliações ficam em product-reviews.js.
function openProductQuoteForm() {
  const box = $(`#${PRODUCT_QUOTE_ID}`),
    trigger = $('[data-product-quote-open]');
  if (!box || !productPage) return;
  if (!box.hidden) {
    box.scrollIntoView({ behavior: 'smooth', block: 'center' });
    $('textarea', box)?.focus();
    return;
  }
  const title = productPage.product.title,
    name = customerAccount?.name || '',
    email = customerAccount?.email || '';
  box.innerHTML = `<div class="product-quote-inner"><div class="product-quote-head"><div><span class="section-kicker">ORÇAMENTO PERSONALIZADO</span><h2>Do seu jeito: ${escapeHtml(title)}</h2><p>Conte o que você quer mudar e a nossa equipe responde com o valor e o prazo.</p></div><button type="button" class="site-modal-close" data-product-quote-close aria-label="Fechar orçamento">×</button></div><form id="product-quote-form" class="quote-form"><input name="name" required maxlength="160" autocomplete="name" placeholder="Seu nome" value="${escapeHtml(name)}"><input name="email" type="email" required maxlength="254" autocomplete="email" placeholder="Seu e-mail" value="${escapeHtml(email)}"><input name="phone" maxlength="40" autocomplete="tel" placeholder="Telefone / WhatsApp"><input name="quantity" type="number" min="1" max="10000" inputmode="numeric" placeholder="Quantidade (opcional)"><textarea name="idea" required minlength="8" maxlength="4500" placeholder="Ex.: quero com o nome Ana, nas cores rosa e dourado, para um chá de bebê."></textarea><button class="store-button" type="submit">Solicitar orçamento <span>→</span></button><p class="quote-feedback full" role="status" aria-live="polite" hidden></p></form></div>`;
  box.hidden = false;
  trigger?.setAttribute('aria-expanded', 'true');
  $('#product-quote-form', box).addEventListener('submit', submitProductQuote);
  box.scrollIntoView({ behavior: 'smooth', block: 'center' });
  $(name ? 'textarea' : 'input', box).focus();
}
function closeProductQuoteForm() {
  const box = $(`#${PRODUCT_QUOTE_ID}`);
  if (!box) return;
  box.hidden = true;
  box.innerHTML = '';
  const trigger = $('[data-product-quote-open]');
  trigger?.setAttribute('aria-expanded', 'false');
  trigger?.focus();
}
// Usa o mesmo pedido de orçamento da página inicial, com o produto escrito no começo dos detalhes,
// para a equipe saber de qual produto a pessoa está falando no painel.
function submitProductQuote(event) {
  const form = event.currentTarget,
    product = productPage.product,
    quantity = form.elements.quantity.value.trim(),
    lines = [`Produto: ${product.title}`, `Link: ${location.origin}${productHref(product)}`];
  if (quantity) lines.push(`Quantidade: ${quantity}`);
  let details = form.elements.details;
  if (!details) {
    details = document.createElement('input');
    details.type = 'hidden';
    details.name = 'details';
    form.append(details);
  }
  details.value = `${lines.join('\n')}\n\n${form.elements.idea.value.trim()}`;
  return submitQuote(event);
}
document.addEventListener('click', (event) => {
  if (event.target.closest('[data-product-quote-open]')) {
    openProductQuoteForm();
    return;
  }
  if (event.target.closest('[data-product-quote-close]')) {
    closeProductQuoteForm();
    return;
  }
  const photo = event.target.closest('[data-product-photo]');
  if (photo) {
    showProductPhoto(Number(photo.dataset.productPhoto));
    return;
  }
  if (event.target.closest('[data-product-review-open]')) {
    openProductReviewForm();
    return;
  }
  if (event.target.closest('[data-product-review-cancel]')) closeProductReviewForm();
});
