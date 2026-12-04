// Avaliações de clientes reais: só quem tem conta com e-mail confirmado avalia, e a equipe aprova antes de publicar.
// "Compra verificada" aparece quando a conta já tem um pedido pago ou concluído.

const REVIEW_SECTION_ID = 'avaliacoes';

function publicReviewName(fullName) {
  const parts = String(fullName || '')
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  if (!parts.length) return 'Cliente';
  return parts.length > 1 ? `${parts[0]} ${parts[parts.length - 1][0].toUpperCase()}.` : parts[0];
}

function starsMarkup(rating) {
  const value = Math.max(0, Math.min(5, Number(rating) || 0));
  return `<span class="stars" role="img" aria-label="Nota ${value} de 5">${'★'.repeat(value)}${'☆'.repeat(5 - value)}</span>`;
}

function reviewCard(review) {
  return `<article class="review-card">${starsMarkup(review.rating)}<p>“${escapeHtml(review.comment)}”</p><footer class="review-meta"><b>${escapeHtml(review.customer_name)}</b>${review.verified_purchase ? '<span class="review-badge">✓ Compra verificada</span>' : ''}<small>${escapeHtml(date(review.created_at))}</small></footer></article>`;
}

// Seção da home: resumo com média e barras (todas as notas) e um carrossel só com as melhores avaliações (4 e 5).
// A API já manda só as notas altas; o filtro aqui é uma segunda garantia.
const HOME_REVIEW_MIN_RATING = 4;
let homeReviewCarouselCleanup = null;

function homeReviewStars(rating, large = false) {
  if (typeof prStars === 'function') return prStars(rating, large ? 'pr-stars-large' : '');
  return starsMarkup(Math.round(rating));
}

function homeReviewBarsMarkup(summary) {
  const total = summary.total || 0;
  return `<ul class="hr-bars" aria-label="Notas dos clientes">${[5, 4, 3, 2, 1]
    .map((star) => {
      const count = Number(summary.distribution?.[star] || 0),
        percent = total ? Math.round((count / total) * 100) : 0;
      return `<li class="hr-bar"><span class="hr-bar-label">${star} <span aria-hidden="true">★</span></span><i aria-hidden="true"><b style="width:${percent}%"></b></i><small>${percent}%</small><span class="sr-only">${star} ${star === 1 ? 'estrela' : 'estrelas'}: ${count} ${count === 1 ? 'avaliação' : 'avaliações'}</span></li>`;
    })
    .join('')}</ul>`;
}

// Selo pequeno ao lado do título: "4,1 ★★★★☆ 8 avaliações".
function homeReviewBadgeMarkup(summary) {
  if (!summary.total) return '';
  return `<p class="hr-badge"><strong>${escapeHtml(String(summary.average).replace('.', ','))}</strong>${homeReviewStars(summary.average)}<small>${summary.total} ${summary.total === 1 ? 'avaliação' : 'avaliações'}</small></p>`;
}

// Topo da janelinha de avaliação: média, estrelas e barras.
function homeReviewDialogSummaryMarkup(summary) {
  if (!summary.total)
    return '<div class="hr-dialog-summary hr-dialog-summary-empty"><p>Ainda não há avaliações. Seja a primeira pessoa a avaliar!</p></div>';
  return `<div class="hr-dialog-summary"><div class="hr-score"><strong>${escapeHtml(String(summary.average).replace('.', ','))}</strong><div>${homeReviewStars(summary.average, true)}<small>${summary.total} ${summary.total === 1 ? 'avaliação' : 'avaliações'}</small></div></div>${homeReviewBarsMarkup(summary)}</div>`;
}

function homeReviewCard(review, index, count) {
  const photos = (review.photos || [])
    .map((url) => safeImage(url))
    .filter(Boolean)
    .slice(0, 3);
  const product = review.product?.slug
    ? `<p class="hr-product">Sobre <a href="/produto/${encodeURIComponent(review.product.slug)}">${escapeHtml(review.product.title)}</a></p>`
    : '';
  const tags = (review.tags || []).slice(0, 1);
  return `<div class="hr-slide" role="group" aria-roledescription="slide" aria-label="Avaliação ${index + 1} de ${count}"><article class="hr-card"><header class="hr-card-head"><div class="pr-avatar" aria-hidden="true">${escapeHtml((review.customer_name || 'C')[0].toUpperCase())}</div><div><strong>${escapeHtml(review.customer_name)}</strong><time datetime="${escapeHtml(review.created_at || '')}">${escapeHtml(date(review.created_at))}</time></div></header><div class="hr-rating">${homeReviewStars(review.rating)}${review.verified_purchase ? '<span class="review-badge" title="Compra verificada"><span aria-hidden="true">✓</span> Verificada<span class="sr-only"> (compra verificada)</span></span>' : ''}</div>${product}<blockquote class="hr-comment">${escapeHtml(review.comment)}</blockquote>${photos.length || tags.length ? `<footer class="hr-card-foot">${photos.length ? `<div class="hr-photos">${photos.map((url) => `<img src="${escapeHtml(url)}" alt="Foto enviada por ${escapeHtml(review.customer_name)}" loading="lazy" decoding="async">`).join('')}</div>` : ''}${tags.length ? `<ul class="pr-item-tags">${tags.map((tag) => `<li>${escapeHtml(tag)}</li>`).join('')}</ul>` : ''}</footer>` : ''}</article></div>`;
}

function testimonialsSectionMarkup() {
  const reviews = (storeData.reviews || []).filter((review) => Number(review.rating) >= HOME_REVIEW_MIN_RATING);
  const summary = storeData.reviewSummary || {};
  const controls =
    reviews.length > 1
      ? `<div class="hr-controls" hidden><button type="button" data-hr-step="-1" aria-label="Avaliações anteriores" title="Avaliações anteriores">‹</button><button type="button" data-hr-step="1" aria-label="Próximas avaliações" title="Próximas avaliações">›</button><button type="button" data-hr-toggle aria-label="Pausar rotação automática" title="Pausar rotação automática">Ⅱ</button></div>`
      : '';
  const carousel = reviews.length
    ? `<div class="hr-carousel" role="region" aria-roledescription="carrossel" aria-label="Melhores avaliações dos clientes"><div class="hr-viewport"><div class="hr-track">${reviews.map((review, index) => homeReviewCard(review, index, reviews.length)).join('')}</div></div><div class="hr-dots" role="group" aria-label="Escolher avaliações" hidden></div><p class="sr-only" aria-live="polite" data-hr-status></p></div>`
    : '<div class="news-empty hr-empty"><strong>Ainda não há avaliações publicadas.</strong><span>Já comprou com a gente? Conte como foi e ajude outras pessoas a escolher.</span></div>';
  return `<section class="store-section testimonials-section" id="${REVIEW_SECTION_ID}" aria-labelledby="avaliacoes-titulo"><div class="section-head"><div><span class="section-kicker">QUEM CONHECE, RECOMENDA</span><h2 id="avaliacoes-titulo">O que dizem nossos clientes.</h2><p>As avaliações mais bem notadas, de clientes com conta confirmada e revisadas pela nossa equipe.</p></div><div class="hr-head-side">${homeReviewBadgeMarkup(summary)}${controls}</div></div>${carousel}<div class="hr-cta"><button type="button" class="store-button" data-review-open aria-haspopup="dialog">Avaliar a Criattiva <span aria-hidden="true">★</span></button></div></section>`;
}

// Carrossel: mostra 1, 2 ou 3 cartões conforme a largura, avança sozinho a cada 6 segundos,
// pausa com o mouse em cima, com o foco do teclado ou no botão Ⅱ, e aceita arrastar no celular.
function setupHomeReviewCarousel() {
  homeReviewCarouselCleanup?.();
  homeReviewCarouselCleanup = null;
  const section = $(`#${REVIEW_SECTION_ID}`),
    root = section && $('.hr-carousel', section);
  if (!root) return;
  const track = $('.hr-track', root),
    viewport = $('.hr-viewport', root),
    slides = $$('.hr-slide', track),
    dotsBox = $('.hr-dots', root),
    status = $('[data-hr-status]', root),
    controlsBox = $('.hr-controls', section),
    toggle = $('[data-hr-toggle]', section);
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let index = 0,
    visible = 1,
    maxIndex = 0,
    paused = reduced,
    hovering = false,
    timer = null;
  function update(announce) {
    track.style.transform = `translate3d(-${slides[index]?.offsetLeft || 0}px,0,0)`;
    slides.forEach((slide, position) => {
      const shown = position >= index && position < index + visible;
      slide.classList.toggle('is-visible', shown);
      slide.setAttribute('aria-hidden', String(!shown));
      slide.inert = !shown;
    });
    $$('button', dotsBox).forEach((dot, position) => dot.setAttribute('aria-current', String(position === index)));
    if (announce && status)
      status.textContent = `Mostrando ${visible > 1 ? `avaliações ${index + 1} a ${Math.min(index + visible, slides.length)}` : `avaliação ${index + 1}`} de ${slides.length}.`;
  }
  function measure() {
    const width = viewport.clientWidth;
    visible = Math.max(1, Math.min(4, slides.length, Math.floor((width + 16) / 276)));
    track.style.setProperty('--hr-visible', String(visible));
    maxIndex = Math.max(0, slides.length - visible);
    index = Math.min(index, maxIndex);
    if (controlsBox) controlsBox.hidden = maxIndex === 0;
    dotsBox.hidden = maxIndex === 0;
    if (dotsBox.children.length !== maxIndex + 1)
      dotsBox.innerHTML = Array.from(
        { length: maxIndex + 1 },
        (_, position) =>
          `<button type="button" data-hr-dot="${position}" aria-label="Ir para a avaliação ${position + 1}"></button>`,
      ).join('');
    update(false);
  }
  function stop() {
    if (timer) clearInterval(timer);
    timer = null;
  }
  function start() {
    stop();
    if (paused || hovering || maxIndex === 0 || document.hidden) return;
    timer = setInterval(() => go(index + 1, false), 6000);
  }
  function go(target, announce = true) {
    if (maxIndex === 0) return;
    index = (target + maxIndex + 1) % (maxIndex + 1);
    update(announce);
  }
  function updateToggle() {
    if (!toggle) return;
    const label = paused ? 'Retomar rotação automática' : 'Pausar rotação automática';
    toggle.textContent = paused ? '▶' : 'Ⅱ';
    toggle.setAttribute('aria-label', label);
    toggle.title = label;
    toggle.setAttribute('aria-pressed', String(paused));
  }
  function onClick(event) {
    const step = event.target.closest('[data-hr-step]'),
      dot = event.target.closest('[data-hr-dot]');
    if (step) {
      go(index + Number(step.dataset.hrStep));
      start();
    } else if (dot) {
      go(Number(dot.dataset.hrDot));
      start();
    } else if (event.target.closest('[data-hr-toggle]')) {
      paused = !paused;
      updateToggle();
      start();
    }
  }
  function pause() {
    hovering = true;
    stop();
  }
  function resume(event) {
    if (event.type === 'focusout' && root.contains(event.relatedTarget)) return;
    hovering = false;
    start();
  }
  let touchX = null;
  function touchStart(event) {
    touchX = event.touches[0].clientX;
  }
  function touchEnd(event) {
    if (touchX === null) return;
    const delta = event.changedTouches[0].clientX - touchX;
    touchX = null;
    if (Math.abs(delta) > 40) {
      go(index + (delta < 0 ? 1 : -1));
      start();
    }
  }
  function onKey(event) {
    if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return;
    event.preventDefault();
    go(index + (event.key === 'ArrowRight' ? 1 : -1));
  }
  function onResize() {
    measure();
    start();
  }
  function onVisibility() {
    document.hidden ? stop() : start();
  }
  section.addEventListener('click', onClick);
  root.addEventListener('mouseenter', pause);
  root.addEventListener('mouseleave', resume);
  root.addEventListener('focusin', pause);
  root.addEventListener('focusout', resume);
  root.addEventListener('touchstart', touchStart, { passive: true });
  root.addEventListener('touchend', touchEnd);
  root.addEventListener('keydown', onKey);
  window.addEventListener('resize', onResize, { passive: true });
  document.addEventListener('visibilitychange', onVisibility);
  measure();
  updateToggle();
  start();
  homeReviewCarouselCleanup = () => {
    stop();
    section.removeEventListener('click', onClick);
    window.removeEventListener('resize', onResize);
    document.removeEventListener('visibilitychange', onVisibility);
  };
}

// A avaliação da loja abre numa janelinha: no topo a média e as barras, embaixo o formulário
// (ou o convite para entrar na conta, para quem ainda não entrou).
function reviewDialog() {
  let dialog = $('#review-dialog');
  if (dialog) return dialog;
  dialog = document.createElement('dialog');
  dialog.id = 'review-dialog';
  dialog.className = 'hr-dialog';
  dialog.setAttribute('aria-labelledby', 'review-dialog-title');
  document.body.appendChild(dialog);
  dialog.addEventListener('click', (event) => {
    if (event.target === dialog || event.target.closest('[data-review-cancel]')) closeReviewForm();
    if (event.target.closest('[data-review-login]')) {
      reviewFormPending = true;
      closeReviewForm();
      openCustomerAccount('login');
    }
  });
  dialog.addEventListener('close', () => $(`#${REVIEW_SECTION_ID} [data-review-open]`)?.focus());
  return dialog;
}

function openReviewForm() {
  const dialog = reviewDialog();
  const summary = storeData.reviewSummary || {};
  let body;
  if (customerAccount) {
    const stars = [5, 4, 3, 2, 1]
      .map(
        (value) =>
          `<input type="radio" id="nota-${value}" name="rating" value="${value}" required><label for="nota-${value}" title="${value} ${value === 1 ? 'estrela' : 'estrelas'}">★<span class="sr-only">${value} de 5</span></label>`,
      )
      .join('');
    body = `<form id="review-form" class="review-form" novalidate><fieldset class="review-rating"><legend>Sua nota</legend><div class="review-stars-input">${stars}</div></fieldset><label class="review-label" for="review-comment">Como foi a sua experiência?</label><textarea id="review-comment" name="comment" required minlength="3" maxlength="2000" placeholder="Conte o que você comprou e o que achou."></textarea><p class="review-note">Sua avaliação aparece como <b>${escapeHtml(publicReviewName(customerAccount.name))}</b>, depois que a nossa equipe aprovar.</p><div class="review-actions"><button class="store-button" type="submit">Enviar avaliação</button><button class="text-link" type="button" data-review-cancel>Cancelar</button></div><p class="review-feedback" role="status" aria-live="polite" hidden></p></form>`;
  } else {
    body = `<div class="hr-dialog-login"><p>Para avaliar, entre na sua conta. Assim a gente sabe que a avaliação é de um cliente de verdade.</p><button type="button" class="store-button" data-review-login>Entrar para avaliar <span aria-hidden="true">→</span></button></div>`;
  }
  dialog.innerHTML = `<div class="hr-dialog-card"><header class="hr-dialog-head"><h2 id="review-dialog-title">Avalie a Criattiva</h2><button type="button" class="hr-dialog-close" data-review-cancel aria-label="Fechar">×</button></header>${homeReviewDialogSummaryMarkup(summary)}<div class="hr-dialog-body" data-review-form-slot>${body}</div></div>`;
  $('#review-form', dialog)?.addEventListener('submit', submitReview);
  if (!dialog.open) dialog.showModal();
  ($('#nota-5', dialog) || $('[data-review-login]', dialog))?.focus();
}

function closeReviewForm() {
  const dialog = $('#review-dialog');
  if (dialog?.open) dialog.close();
}

function showReviewFeedback(form, message, isError) {
  const feedback = $('.review-feedback', form);
  feedback.textContent = message;
  feedback.classList.toggle('error', isError);
  feedback.hidden = false;
}

async function submitReview(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const rating = form.elements.rating.value;
  const comment = form.elements.comment.value.trim();
  if (!rating) return showReviewFeedback(form, 'Escolha uma nota de 1 a 5 estrelas.', true);
  if (comment.length < 3) return showReviewFeedback(form, 'Escreva um comentário com pelo menos 3 letras.', true);
  const button = $('button[type=submit]', form);
  button.disabled = true;
  try {
    const response = await fetch('/api/v1/public/reviews', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': customerCsrfToken },
      body: JSON.stringify({ rating: Number(rating), comment }),
    });
    const data = await response.json().catch(() => ({}));
    if (response.status === 401) {
      reviewFormPending = true;
      closeReviewForm();
      openCustomerAccount('login');
      throw new Error('Sua sessão expirou. Entre de novo para enviar a avaliação.');
    }
    if (!response.ok) throw new Error(data.error || 'Não foi possível enviar sua avaliação agora.');
    const slot = form.closest('[data-review-form-slot]');
    slot.innerHTML = `<div class="review-sent" role="status"><strong>Obrigada pela avaliação!</strong><span>${escapeHtml(data.message || 'Ela aparece aqui assim que a nossa equipe aprovar.')}</span><button type="button" class="store-button" data-review-cancel>Fechar</button></div>`;
    $('[data-review-cancel]', slot).focus();
  } catch (error) {
    showReviewFeedback(form, error.message, true);
    button.disabled = false;
  }
}

function setupReviews() {
  const section = $(`#${REVIEW_SECTION_ID}`);
  if (!section) return;
  section.addEventListener('click', (event) => {
    if (event.target.closest('[data-review-open]')) openReviewForm();
  });
  setupHomeReviewCarousel();
}
