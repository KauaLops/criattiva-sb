// Loja: avaliações da página do produto, no estilo de marketplace: resumo com nota e barras por estrela,
// filtros (estrelas, etiquetas, com fotos, compra verificada), ordenação, fotos ampliáveis, botão "Útil"
// e "Ver mais". Os arquivos de public/js/store/ compartilham o escopo global.

const PR_PAGE_SIZE = 5;
const PR_HELPFUL_KEY = 'criattiva-avaliacoes-uteis';
const PR_SORTS = [
  ['relevant', 'Mais relevantes'],
  ['recent', 'Mais recentes'],
  ['helpful', 'Mais úteis'],
  ['high', 'Maior nota'],
  ['low', 'Menor nota'],
];
let prState = null,
  prDraftPhotos = [],
  prDialogPhotos = [],
  prDialogIndex = 0;

function prVoted() {
  try {
    return new Set(JSON.parse(localStorage.getItem(PR_HELPFUL_KEY) || '[]'));
  } catch {
    return new Set();
  }
}
function prDecimal(value, digits = 1) {
  return Number(value).toLocaleString('pt-BR', { minimumFractionDigits: digits, maximumFractionDigits: digits });
}
function prStars(rating, size = '') {
  const value = Math.max(0, Math.min(5, Number(rating) || 0));
  return `<span class="pr-stars ${size}" role="img" aria-label="Nota ${prDecimal(value)} de 5"><span class="pr-stars-fill" style="width:${(value / 5) * 100}%"></span></span>`;
}
function prIcon(name) {
  const paths = {
    thumb:
      '<path d="M7 10v10H4V10h3Zm0 0 4.5-6.5a1.8 1.8 0 0 1 3.2 1.4L14 10h5a2 2 0 0 1 2 2.3l-1.1 6.2a2 2 0 0 1-2 1.5H7"/>',
    check: '<path d="m5 12.5 4.2 4.2L19 7"/>',
    camera:
      '<path d="M4 8.5A1.5 1.5 0 0 1 5.5 7h2l1.5-2h6l1.5 2h2A1.5 1.5 0 0 1 20 8.5v9a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 17.5Z"/><circle cx="12" cy="13" r="3.2"/>',
    info: '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5M12 8h.01"/>',
  };
  return `<svg class="pr-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false">${paths[name]}</svg>`;
}

// ---------- Filtros e ordenação ----------

function prFiltered() {
  const { reviews } = productPage;
  const { star, tag, photos, verified, sort } = prState;
  const list = reviews.filter(
    (review) =>
      (!star || review.rating === star) &&
      (!tag || (review.tags || []).includes(tag)) &&
      (!photos || (review.photos || []).length) &&
      (!verified || review.verified_purchase),
  );
  const time = (review) => new Date(review.created_at).getTime() || 0;
  const sorters = {
    relevant: () => 0,
    recent: (a, b) => time(b) - time(a),
    helpful: (a, b) => (b.helpful || 0) - (a.helpful || 0) || time(b) - time(a),
    high: (a, b) => b.rating - a.rating || time(b) - time(a),
    low: (a, b) => a.rating - b.rating || time(b) - time(a),
  };
  return sort === 'relevant' ? list : [...list].sort(sorters[sort]);
}
function prHasFilter() {
  return Boolean(prState.star || prState.tag || prState.photos || prState.verified);
}

// ---------- Marcação ----------

function prBarsMarkup(summary) {
  const total = summary.total || 0;
  return `<div class="pr-bars" role="group" aria-label="Filtrar por nota">${[5, 4, 3, 2, 1]
    .map((star) => {
      const count = Number(summary.distribution?.[star] || 0),
        percent = total ? Math.round((count / total) * 100) : 0;
      return `<button type="button" class="pr-bar" data-pr-star="${star}" aria-pressed="${prState.star === star}" ${count ? '' : 'disabled'} aria-label="${star} ${star === 1 ? 'estrela' : 'estrelas'}: ${count} ${count === 1 ? 'avaliação' : 'avaliações'}. Filtrar"><span class="pr-bar-label">${star} <span aria-hidden="true">★</span></span><i aria-hidden="true"><b style="width:${percent}%"></b></i><small aria-hidden="true">${percent}%</small></button>`;
    })
    .join('')}</div>`;
}
function prSummaryMarkup(summary) {
  const total = summary.total || 0;
  const facts = total
    ? `<ul class="pr-facts">${summary.verified ? `<li>${prIcon('check')}<span><strong>${summary.verified}</strong> de ${total} com compra verificada</span></li>` : ''}${summary.withPhotos ? `<li>${prIcon('camera')}<span><strong>${summary.withPhotos}</strong> ${summary.withPhotos === 1 ? 'avaliação' : 'avaliações'} com fotos</span></li>` : ''}</ul>`
    : '';
  return `<div class="pr-summary"><div class="pr-score"><div class="pr-score-main"><strong>${total ? prDecimal(summary.average) : '–'}</strong>${prStars(summary.average || 0, 'pr-stars-large')}</div><span class="pr-score-count">${total ? `${total} ${total === 1 ? 'avaliação' : 'avaliações'}` : 'Nenhuma avaliação ainda'}</span><details class="pr-policy"><summary>${prIcon('info')}Como funcionam as avaliações</summary><p>Só clientes com conta e e-mail confirmados podem avaliar${productPage.reviewsRequirePurchase ? ', e só depois de comprar este produto' : ''}. Nossa equipe lê cada comentário antes de publicar. O selo “Compra verificada” aparece quando a pessoa comprou este produto na loja.</p></details>${facts}</div>${prBarsMarkup(summary)}<div class="pr-cta"><p>Comprou este produto? Conte para outras pessoas como ficou.</p><button type="button" class="store-button" data-product-review-open>Avaliar este produto <span aria-hidden="true">→</span></button></div></div>`;
}
function prToolbarMarkup(summary) {
  const tags = (summary.tags || [])
    .map(
      (item) =>
        `<button type="button" class="pr-chip" data-pr-tag="${escapeHtml(item.tag)}" aria-pressed="${prState.tag === item.tag}">${escapeHtml(item.tag)} <span>(${item.count})</span></button>`,
    )
    .join('');
  const toggles = [
    summary.withPhotos ? ['photos', 'Só com fotos'] : null,
    summary.verified ? ['verified', 'Só compras verificadas'] : null,
  ]
    .filter(Boolean)
    .map(
      ([key, label]) =>
        `<label class="pr-switch"><input type="checkbox" data-pr-toggle="${key}" ${prState[key] ? 'checked' : ''}><span class="pr-switch-track" aria-hidden="true"></span>${label}</label>`,
    )
    .join('');
  return `<div class="pr-toolbar">${tags ? `<div class="pr-chips" role="group" aria-label="O que os clientes mais comentam">${tags}</div>` : ''}<div class="pr-controls"><div class="pr-switches">${toggles}</div><label class="pr-sort">Ordenar por <select data-pr-sort>${PR_SORTS.map(([value, label]) => `<option value="${value}" ${prState.sort === value ? 'selected' : ''}>${label}</option>`).join('')}</select></label></div></div>`;
}
function prItemMarkup(review, voted) {
  const variant = Object.entries(review.variant || {})
    .map(([name, value]) => `<span><b>${escapeHtml(name)}:</b> ${escapeHtml(value)}</span>`)
    .join('');
  const photos = (review.photos || []).filter((url) => safeImage(url));
  const isVoted = voted.has(String(review.id));
  return `<article class="pr-item"><header class="pr-item-head"><div class="pr-avatar" aria-hidden="true">${escapeHtml((review.customer_name || 'C')[0].toUpperCase())}</div><div><strong>${escapeHtml(review.customer_name)}</strong><time datetime="${escapeHtml(review.created_at || '')}">${escapeHtml(date(review.created_at))}</time></div>${review.verified_purchase ? `<span class="review-badge">${prIcon('check')}Compra verificada</span>` : ''}</header>${prStars(review.rating)}${variant ? `<p class="pr-variant">${variant}</p>` : ''}<div class="pr-item-body ${photos.length ? 'has-photos' : ''}"><p class="pr-comment">${escapeHtml(review.comment)}</p>${photos.length ? `<div class="pr-photos">${photos.map((url, index) => `<button type="button" class="pr-photo" data-pr-photo="${escapeHtml(review.id)}" data-index="${index}" aria-label="Ampliar foto ${index + 1} de ${photos.length} enviada por ${escapeHtml(review.customer_name)}"><img src="${escapeHtml(safeImage(url))}" alt="" loading="lazy" decoding="async"></button>`).join('')}</div>` : ''}</div>${(review.tags || []).length ? `<ul class="pr-item-tags">${review.tags.map((tag) => `<li>${escapeHtml(tag)}</li>`).join('')}</ul>` : ''}<footer class="pr-item-foot"><button type="button" class="pr-helpful" data-pr-helpful="${escapeHtml(review.id)}" aria-pressed="${isVoted}" ${isVoted ? 'disabled' : ''}>${prIcon('thumb')}<span>${isVoted ? 'Você achou útil' : 'Útil'}</span> <span class="pr-helpful-count">(${review.helpful || 0})</span></button></footer></article>`;
}
function prResultsMarkup() {
  const list = prFiltered(),
    total = productPage.reviews.length;
  if (!total)
    return '<div class="news-empty"><strong>Este produto ainda não tem avaliações.</strong><span>Comprou e gostou? Conte como foi e ajude outras pessoas a escolher.</span></div>';
  const visible = list.slice(0, prState.shown),
    voted = prVoted();
  const status = prHasFilter()
    ? `<p class="pr-status"><span>${list.length} de ${total} ${total === 1 ? 'avaliação' : 'avaliações'} com este filtro.</span><button type="button" class="pr-clear" data-pr-clear>Limpar filtros</button></p>`
    : '';
  const more =
    list.length > visible.length
      ? `<button type="button" class="pr-more" data-pr-more>Ver mais avaliações <span>(${list.length - visible.length})</span></button>`
      : '';
  return `${status}${list.length ? `<div class="pr-list">${visible.map((review) => prItemMarkup(review, voted)).join('')}</div>${more}` : '<div class="news-empty"><strong>Nenhuma avaliação com esse filtro.</strong><button type="button" class="text-link" data-pr-clear>Limpar filtros</button></div>'}`;
}
function productReviewsMarkup(data) {
  prState = { star: null, tag: null, photos: false, verified: false, sort: 'relevant', shown: PR_PAGE_SIZE };
  const summary = data.reviewSummary || {};
  return `<section class="store-section product-reviews pr-section" id="${PRODUCT_REVIEWS_ID}" aria-labelledby="product-reviews-title"><div class="pr-head"><div><span class="section-kicker">QUEM COMPROU, CONTA</span><h2 id="product-reviews-title">Avaliações dos clientes ${summary.total ? `<span>(${summary.total})</span>` : ''}</h2></div></div>${prSummaryMarkup(summary)}<div data-product-review-form-slot></div>${summary.total ? prToolbarMarkup(summary) : ''}<div id="pr-results" aria-live="polite">${prResultsMarkup()}</div><dialog class="pr-dialog" id="pr-dialog" aria-label="Foto da avaliação"><button type="button" class="pr-dialog-close" data-pr-dialog-close aria-label="Fechar foto">×</button><button type="button" class="pr-dialog-nav pr-dialog-prev" data-pr-dialog-step="-1" aria-label="Foto anterior">‹</button><img id="pr-dialog-image" alt=""><button type="button" class="pr-dialog-nav pr-dialog-next" data-pr-dialog-step="1" aria-label="Próxima foto">›</button><p id="pr-dialog-caption"></p></dialog></section>`;
}
function prRefresh(focusSelector) {
  const section = $(`#${PRODUCT_REVIEWS_ID}`);
  if (!section) return;
  const summary = productPage.reviewSummary || {};
  $('.pr-bars', section).outerHTML = prBarsMarkup(summary);
  const toolbar = $('.pr-toolbar', section);
  if (toolbar) toolbar.outerHTML = prToolbarMarkup(summary);
  $('#pr-results', section).innerHTML = prResultsMarkup();
  if (focusSelector) section.querySelector(focusSelector)?.focus();
}

// ---------- Fotos ampliadas ----------

function prOpenPhoto(reviewId, index) {
  const review = productPage.reviews.find((item) => String(item.id) === String(reviewId));
  const dialog = $('#pr-dialog');
  if (!review || !dialog) return;
  prDialogPhotos = (review.photos || []).filter((url) => safeImage(url));
  prDialogIndex = index;
  $('#pr-dialog-caption').textContent = `Foto de ${review.customer_name}`;
  prShowPhoto(index);
  dialog.showModal();
}
function prShowPhoto(index) {
  if (!prDialogPhotos.length) return;
  prDialogIndex = (index + prDialogPhotos.length) % prDialogPhotos.length;
  const image = $('#pr-dialog-image');
  image.src = safeImage(prDialogPhotos[prDialogIndex]);
  image.alt = `Foto ${prDialogIndex + 1} de ${prDialogPhotos.length} da avaliação`;
  $$('.pr-dialog-nav').forEach((button) => (button.hidden = prDialogPhotos.length < 2));
}

// ---------- "Útil" ----------

async function prMarkHelpful(button) {
  const id = button.dataset.prHelpful;
  button.disabled = true;
  try {
    const response = await fetch(`/api/v1/public/reviews/${encodeURIComponent(id)}/helpful`, { method: 'POST' });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.error || 'Não foi possível registrar agora.');
    const review = productPage.reviews.find((item) => String(item.id) === id);
    if (review) review.helpful = data.helpful;
    const voted = prVoted();
    voted.add(id);
    localStorage.setItem(PR_HELPFUL_KEY, JSON.stringify([...voted].slice(-500)));
    button.setAttribute('aria-pressed', 'true');
    button.querySelector('span').textContent = 'Você achou útil';
    button.querySelector('.pr-helpful-count').textContent = `(${data.helpful})`;
  } catch (error) {
    button.disabled = false;
    button.title = error.message;
  }
}

// ---------- Formulário ----------

function openProductReviewForm() {
  const slot = $('[data-product-review-form-slot]');
  if (!slot || !productPage) return;
  if (!customerAccount) {
    productReviewPending = true;
    openCustomerAccount('login');
    return;
  }
  prDraftPhotos = [];
  const options = productPage.reviewOptions || { tags: [], maxTags: 5, maxPhotos: 3 };
  const stars = [5, 4, 3, 2, 1]
    .map(
      (value) =>
        `<input type="radio" id="produto-nota-${value}" name="rating" value="${value}" required><label for="produto-nota-${value}" title="${value} ${value === 1 ? 'estrela' : 'estrelas'}">★<span class="sr-only">${value} de 5</span></label>`,
    )
    .join('');
  const tags = options.tags
    .map(
      (tag, index) =>
        `<label class="pr-tag-option"><input type="checkbox" name="tags" value="${escapeHtml(tag)}" id="pr-tag-${index}"><span>${escapeHtml(tag)}</span></label>`,
    )
    .join('');
  slot.innerHTML = `<div class="review-form-wrap pr-form-wrap"><form id="product-review-form" class="review-form" novalidate><h3 class="pr-form-title">Sua avaliação de ${escapeHtml(productPage.product.title)}</h3><fieldset class="review-rating"><legend>Sua nota</legend><div class="review-stars-input">${stars}</div></fieldset><label class="review-label" for="product-review-comment">O que você achou do produto?</label><textarea id="product-review-comment" name="comment" required minlength="3" maxlength="2000" placeholder="Conte como ficou a personalização, a qualidade e a entrega."></textarea>${tags ? `<fieldset class="pr-tag-field"><legend class="review-label">Marque o que combina com a sua experiência <span>(até ${options.maxTags})</span></legend><div class="pr-tag-options">${tags}</div></fieldset>` : ''}<div class="pr-photo-field"><span class="review-label">Fotos do produto <span>(opcional, até ${options.maxPhotos})</span></span><div class="pr-photo-previews" id="pr-photo-previews"></div><label class="pr-photo-add">${prIcon('camera')}<span>Adicionar fotos</span><input type="file" accept="image/jpeg,image/png,image/webp" multiple data-pr-photo-input></label><p class="review-note">JPG, PNG ou WebP de até 5 MB. Evite fotos com rostos ou dados pessoais.</p></div><p class="review-note">Sua avaliação aparece como <b>${escapeHtml(publicReviewName(customerAccount.name))}</b>, depois que a nossa equipe aprovar.</p><div class="review-actions"><button class="store-button" type="submit">Enviar avaliação</button><button class="text-link" type="button" data-product-review-cancel>Cancelar</button></div><p class="review-feedback" role="status" aria-live="polite" hidden></p></form></div>`;
  $('#product-review-form', slot).addEventListener('submit', submitProductReview);
  $('#produto-nota-5', slot).focus();
  slot.scrollIntoView({ behavior: 'smooth', block: 'center' });
}
function closeProductReviewForm() {
  const slot = $('[data-product-review-form-slot]');
  if (slot) slot.innerHTML = '';
  prDraftPhotos = [];
  $('[data-product-review-open]')?.focus();
}
function prRenderDraftPhotos() {
  const box = $('#pr-photo-previews');
  if (!box) return;
  const max = productPage.reviewOptions?.maxPhotos || 3;
  box.innerHTML = prDraftPhotos
    .map(
      (url, index) =>
        `<div class="pr-photo-preview"><img src="${escapeHtml(safeImage(url))}" alt="Foto ${index + 1} escolhida"><button type="button" data-pr-photo-remove="${index}" aria-label="Remover foto ${index + 1}">×</button></div>`,
    )
    .join('');
  const add = $('.pr-photo-add');
  if (add) add.hidden = prDraftPhotos.length >= max;
}
async function prUploadPhotos(input) {
  const form = input.closest('form'),
    max = productPage.reviewOptions?.maxPhotos || 3;
  const files = [...input.files].slice(0, Math.max(0, max - prDraftPhotos.length));
  input.value = '';
  if (!files.length) return;
  showReviewFeedback(form, 'Enviando foto…', false);
  for (const file of files) {
    const body = new FormData();
    body.append('image', file);
    try {
      const response = await fetch('/api/v1/public/reviews/photos', {
        method: 'POST',
        headers: { 'X-CSRF-Token': customerCsrfToken },
        body,
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.error || data.detail || 'Não foi possível enviar a foto.');
      prDraftPhotos.push(data.url);
      prRenderDraftPhotos();
    } catch (error) {
      showReviewFeedback(form, error.message, true);
      return;
    }
  }
  $('.review-feedback', form).hidden = true;
}
async function submitProductReview(event) {
  event.preventDefault();
  const form = event.currentTarget,
    rating = form.elements.rating.value,
    comment = form.elements.comment.value.trim(),
    tags = $$('input[name="tags"]:checked', form).map((input) => input.value);
  if (!rating) return showReviewFeedback(form, 'Escolha uma nota de 1 a 5 estrelas.', true);
  if (comment.length < 3) return showReviewFeedback(form, 'Escreva um comentário com pelo menos 3 letras.', true);
  const button = $('button[type=submit]', form);
  button.disabled = true;
  try {
    const response = await fetch('/api/v1/public/reviews', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': customerCsrfToken },
      body: JSON.stringify({
        rating: Number(rating),
        comment,
        tags,
        photos: prDraftPhotos,
        product_id: productPage.product.id,
      }),
    });
    const data = await response.json().catch(() => ({}));
    if (response.status === 401) {
      productReviewPending = true;
      openCustomerAccount('login');
      throw new Error('Sua sessão expirou. Entre de novo para enviar a avaliação.');
    }
    if (!response.ok) throw new Error(data.error || data.detail || 'Não foi possível enviar sua avaliação agora.');
    prDraftPhotos = [];
    form.closest('[data-product-review-form-slot]').innerHTML =
      `<div class="review-form-wrap review-sent" role="status"><strong>Obrigada pela avaliação!</strong><span>${escapeHtml(data.message || 'Ela aparece aqui assim que a nossa equipe aprovar.')}</span></div>`;
  } catch (error) {
    showReviewFeedback(form, error.message, true);
    button.disabled = false;
  }
}

// ---------- Eventos ----------

document.addEventListener('click', (event) => {
  if (!prState || !event.target.closest?.(`#${PRODUCT_REVIEWS_ID}`)) return;
  const star = event.target.closest('[data-pr-star]');
  if (star) {
    const value = Number(star.dataset.prStar);
    prState.star = prState.star === value ? null : value;
    prState.shown = PR_PAGE_SIZE;
    return prRefresh(`[data-pr-star="${value}"]`);
  }
  const tag = event.target.closest('[data-pr-tag]');
  if (tag) {
    prState.tag = prState.tag === tag.dataset.prTag ? null : tag.dataset.prTag;
    prState.shown = PR_PAGE_SIZE;
    return prRefresh(`[data-pr-tag="${CSS.escape(tag.dataset.prTag)}"]`);
  }
  if (event.target.closest('[data-pr-clear]')) {
    Object.assign(prState, { star: null, tag: null, photos: false, verified: false, shown: PR_PAGE_SIZE });
    return prRefresh('[data-pr-sort]');
  }
  if (event.target.closest('[data-pr-more]')) {
    const first = prState.shown;
    prState.shown += PR_PAGE_SIZE;
    prRefresh();
    $$('.pr-item')[first]?.setAttribute('tabindex', '-1');
    $$('.pr-item')[first]?.focus();
    return;
  }
  const helpful = event.target.closest('[data-pr-helpful]');
  if (helpful) return prMarkHelpful(helpful);
  const photo = event.target.closest('[data-pr-photo]');
  if (photo) return prOpenPhoto(photo.dataset.prPhoto, Number(photo.dataset.index));
  const step = event.target.closest('[data-pr-dialog-step]');
  if (step) return prShowPhoto(prDialogIndex + Number(step.dataset.prDialogStep));
  if (event.target.closest('[data-pr-dialog-close]') || event.target.id === 'pr-dialog') $('#pr-dialog')?.close();
  const remove = event.target.closest('[data-pr-photo-remove]');
  if (remove) {
    prDraftPhotos.splice(Number(remove.dataset.prPhotoRemove), 1);
    prRenderDraftPhotos();
    $('.pr-photo-add input')?.focus();
  }
});
document.addEventListener('change', (event) => {
  if (!prState) return;
  const toggle = event.target.closest?.('[data-pr-toggle]');
  if (toggle) {
    prState[toggle.dataset.prToggle] = toggle.checked;
    prState.shown = PR_PAGE_SIZE;
    return prRefresh(`[data-pr-toggle="${toggle.dataset.prToggle}"]`);
  }
  if (event.target.matches?.('[data-pr-sort]')) {
    prState.sort = event.target.value;
    return prRefresh('[data-pr-sort]');
  }
  if (event.target.matches?.('[data-pr-photo-input]')) return prUploadPhotos(event.target);
  if (event.target.matches?.('input[name="tags"]')) {
    const form = event.target.form,
      max = productPage.reviewOptions?.maxTags || 5,
      checked = $$('input[name="tags"]:checked', form).length;
    $$('input[name="tags"]', form).forEach((input) => (input.disabled = !input.checked && checked >= max));
  }
});
document.addEventListener('keydown', (event) => {
  const dialog = $('#pr-dialog');
  if (!dialog?.open) return;
  if (event.key === 'ArrowRight') prShowPhoto(prDialogIndex + 1);
  if (event.key === 'ArrowLeft') prShowPhoto(prDialogIndex - 1);
});
