// Loja: página Sobre Nós (/sobre). O conteúdo vem do painel (Sobre Nós) pela API /api/v1/public/about;
// endereço, contatos, horário e entrega vêm das configurações da loja. Usa o cabeçalho, o rodapé e a sacola da loja.
// Os arquivos de public/js/store/ compartilham o escopo global.

const ABOUT_PATH = /^\/sobre\/?$/;
const ABOUT_PREVIEW_KEY = 'criattiva-about-preview';
let aboutObserver = null;

function isAboutPage() {
  return ABOUT_PATH.test(location.pathname);
}

const ABOUT_ICONS = {
  brush:
    '<path d="M18.4 3.6a2 2 0 0 1 2.8 2.8l-8.5 8.5-3.6-.8.8-3.6Z"/><path d="M9.1 14.9c-1.8-.2-3.6 1-3.9 2.8-.3 1.6-1.3 2.4-2.7 2.6 3.2 1.6 7.7.7 8.2-2.6"/>',
  sparkle:
    '<path d="M12 3c.6 4.4 2.6 6.4 7 7-4.4.6-6.4 2.6-7 7-.6-4.4-2.6-6.4-7-7 4.4-.6 6.4-2.6 7-7Z"/><path d="M19 15.5c.3 1.6 1 2.3 2.5 2.5-1.5.3-2.2 1-2.5 2.5-.3-1.5-1-2.2-2.5-2.5 1.5-.2 2.2-.9 2.5-2.5Z"/>',
  chat: '<path d="M20 12.5a7.5 7.5 0 0 1-11 6.6L4 20.5l1.4-4.6A7.5 7.5 0 1 1 20 12.5Z"/><path d="M9 11.5h6M9 14.5h4"/>',
  heart: '<path d="M12 20s-7.5-4.4-7.5-10A4.3 4.3 0 0 1 12 7.3 4.3 4.3 0 0 1 19.5 10c0 5.6-7.5 10-7.5 10Z"/>',
  layers: '<path d="m12 3 9 5-9 5-9-5Z"/><path d="m3 13 9 5 9-5"/>',
  shield: '<path d="M12 3 5 6v5.5c0 4.4 3 7.9 7 9.5 4-1.6 7-5.1 7-9.5V6Z"/><path d="m9 12 2 2 4-4"/>',
  gift: '<rect x="3.5" y="8" width="17" height="4" rx="1"/><path d="M5 12v8h14v-8M12 8v12"/><path d="M12 8c-2-3.5-6-3.5-6-1s4 1 6 1c2 0 6 1.5 6-1s-4-2.5-6 1Z"/>',
  star: '<path d="m12 3.5 2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8-4.3-4.1 5.9-.9Z"/>',
  box: '<path d="m12 3 8 4.5v9L12 21l-8-4.5v-9Z"/><path d="m4 7.5 8 4.5 8-4.5M12 12v9"/>',
  truck:
    '<path d="M3 6h11v10H3zM14 9.5h4l3 3.5v3h-7"/><circle cx="7" cy="17.5" r="1.8"/><circle cx="17.5" cy="17.5" r="1.8"/>',
  leaf: '<path d="M5 19c0-8 5-13 15-14-1 10-6 15-14 15"/><path d="M5 19c3-4 6-6.5 9.5-8.5"/>',
  smile: '<circle cx="12" cy="12" r="8.5"/><path d="M8.5 14c1.8 2.2 5.2 2.2 7 0M9 9.5h.01M15 9.5h.01"/>',
  target: '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.5"/><circle cx="12" cy="12" r="1"/>',
  eye: '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12Z"/><circle cx="12" cy="12" r="3"/>',
  pin: '<path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11Z"/><circle cx="12" cy="10" r="2.4"/>',
  clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
  phone:
    '<path d="M6.6 3.5h2.6l1.3 4.2-1.9 1.4a11 11 0 0 0 6.3 6.3l1.4-1.9 4.2 1.3v2.6a2 2 0 0 1-2.2 2A16.5 16.5 0 0 1 4.6 5.7a2 2 0 0 1 2-2.2Z"/>',
};
const PROCESS_ICONS = ['chat', 'brush', 'heart', 'gift', 'truck'];

function aboutIcon(name, className = 'ab-icon') {
  return `<svg class="${className}" viewBox="0 0 24 24" aria-hidden="true" focusable="false">${ABOUT_ICONS[name] || ABOUT_ICONS.sparkle}</svg>`;
}
function aboutHead(section, id, align = '') {
  if (!section.kicker && !section.title) return '';
  return `<header class="ab-head ${align}" data-reveal>${section.kicker ? `<span class="section-kicker">${escapeHtml(section.kicker)}</span>` : ''}${section.title ? `<h2 id="${id}">${escapeHtml(section.title)}</h2>` : ''}</header>`;
}
function aboutImage(url, alt, attrs = 'loading="lazy" decoding="async"') {
  const src = safeImage(url);
  return src ? `<img src="${escapeHtml(src)}" alt="${escapeHtml(alt || '')}" ${attrs}>` : '';
}
function aboutLink(url, fallback = '#') {
  return escapeHtml(safeHref(url || fallback));
}
function companyLinks() {
  const company = storeData.settings.company || {};
  const whatsapp = company.whatsapp
    ? company.whatsapp.startsWith('http')
      ? company.whatsapp
      : `https://wa.me/${String(company.whatsapp)
          .replace(/\D/g, '')
          .replace(/^(?!55)(\d{10,11})$/, '55$1')}`
    : '';
  const instagram = company.instagram
    ? company.instagram.startsWith('http')
      ? company.instagram
      : `https://instagram.com/${String(company.instagram).replace('@', '')}`
    : '';
  return { company, whatsapp, instagram };
}

// ---------- Seções ----------

function aboutHeroSection(hero) {
  const image = aboutImage(hero.image, hero.imageAlt, 'fetchpriority="high" decoding="async"');
  return `<section class="ab-hero" aria-labelledby="ab-hero-title"><div class="ab-wrap ab-hero-grid"><div class="ab-hero-copy" data-reveal>${hero.kicker ? `<span class="section-kicker">${escapeHtml(hero.kicker)}</span>` : ''}<span class="ab-cmyk" aria-hidden="true"><i></i><i></i><i></i></span><h1 id="ab-hero-title">${escapeHtml(hero.title)}</h1>${hero.subtitle ? `<p class="ab-lead">${escapeHtml(hero.subtitle)}</p>` : ''}${hero.buttonText ? `<a class="store-button ab-hero-button" href="${aboutLink(hero.buttonUrl, '/#produtos')}">${escapeHtml(hero.buttonText)} <span aria-hidden="true">→</span></a>` : ''}</div>${image ? `<figure class="ab-hero-media" data-reveal><span class="ab-hero-shape ab-hero-shape-one" aria-hidden="true"></span><span class="ab-hero-shape ab-hero-shape-two" aria-hidden="true"></span><span class="ab-hero-dot ab-dot-c" aria-hidden="true"></span><span class="ab-hero-dot ab-dot-m" aria-hidden="true"></span><span class="ab-hero-dot ab-dot-y" aria-hidden="true"></span><div class="ab-hero-frame">${image}</div></figure>` : ''}</div></section>`;
}

function aboutStorySection(story) {
  const blocks = story.blocks
    .map((block, index) => {
      const image = aboutImage(block.image, block.imageAlt || block.title);
      return `<article class="ab-story-row ${image ? '' : 'ab-story-row-text'} ${index % 2 ? 'ab-story-row-reverse' : ''}" data-reveal>${image ? `<figure class="ab-story-media">${image}</figure>` : ''}<div class="ab-story-copy">${block.title ? `<h3>${escapeHtml(block.title)}</h3>` : ''}<p>${escapeHtml(block.text)}</p></div></article>`;
    })
    .join('');
  const timeline = story.timeline.length
    ? `<div class="ab-timeline" data-reveal>${story.timelineTitle ? `<h3 class="ab-subtitle" id="ab-timeline-title">${escapeHtml(story.timelineTitle)}</h3>` : ''}<div class="ab-timeline-track" role="tablist" aria-label="${escapeHtml(story.timelineTitle || 'Linha do tempo')}">${story.timeline
        .map(
          (item, index) =>
            `<button type="button" class="ab-timeline-year" role="tab" id="ab-year-${index}" aria-controls="ab-milestone-${index}" aria-selected="${index === 0}" tabindex="${index === 0 ? 0 : -1}" data-timeline="${index}"><span class="ab-timeline-dot" aria-hidden="true"></span>${escapeHtml(item.year)}</button>`,
        )
        .join('')}</div>${story.timeline
        .map((item, index) => {
          const image = aboutImage(item.image, item.title);
          return `<div class="ab-milestone ${image ? 'has-image' : ''}" role="tabpanel" id="ab-milestone-${index}" aria-labelledby="ab-year-${index}" ${index ? 'hidden' : ''}>${image ? `<figure>${image}</figure>` : ''}<div><span class="ab-milestone-year">${escapeHtml(item.year)}</span><h4>${escapeHtml(item.title)}</h4>${item.text ? `<p>${escapeHtml(item.text)}</p>` : ''}</div></div>`;
        })
        .join('')}</div>`
    : '';
  if (!story.intro && !blocks && !timeline) return '';
  return `<section class="ab-section ab-story" id="ab-historia" aria-labelledby="ab-story-title"><div class="ab-wrap">${aboutHead(story, 'ab-story-title')}${story.intro ? `<p class="ab-intro" data-reveal>${escapeHtml(story.intro)}</p>` : ''}${blocks ? `<div class="ab-story-list">${blocks}</div>` : ''}${timeline}</div></section>`;
}

function aboutEssenceSection(essence) {
  const cards = [
    essence.mission
      ? `<article class="ab-essence-card" data-reveal>${aboutIcon('target')}<h3>Nossa missão</h3><p>${escapeHtml(essence.mission)}</p></article>`
      : '',
    essence.vision
      ? `<article class="ab-essence-card" data-reveal>${aboutIcon('eye')}<h3>Nossa visão</h3><p>${escapeHtml(essence.vision)}</p></article>`
      : '',
    essence.values.length
      ? `<article class="ab-essence-card ab-essence-values" data-reveal>${aboutIcon('heart')}<h3>Nossos valores</h3><ul>${essence.values.map((value) => `<li>${escapeHtml(value)}</li>`).join('')}</ul></article>`
      : '',
  ].filter(Boolean);
  if (!cards.length) return '';
  return `<section class="ab-section ab-essence" aria-labelledby="ab-essence-title"><div class="ab-wrap">${aboutHead(essence, 'ab-essence-title', 'center')}<div class="ab-essence-grid ab-count-${cards.length}">${cards.join('')}</div></div></section>`;
}

function aboutDifferentialsSection(section) {
  if (!section.items.length) return '';
  return `<section class="ab-section ab-differentials" aria-labelledby="ab-diff-title"><div class="ab-wrap">${aboutHead(section, 'ab-diff-title')}<ul class="ab-diff-grid">${section.items
    .map(
      (item) =>
        `<li class="ab-diff-item" data-reveal><span class="ab-diff-icon">${aboutIcon(item.icon)}</span><div><h3>${escapeHtml(item.title)}</h3>${item.text ? `<p>${escapeHtml(item.text)}</p>` : ''}</div></li>`,
    )
    .join('')}</ul></div></section>`;
}

function aboutProcessSection(process) {
  if (!process.steps.length) return '';
  return `<section class="ab-section ab-process" aria-labelledby="ab-process-title"><div class="ab-wrap">${aboutHead(process, 'ab-process-title', 'center')}<div class="ab-process-wrap" data-process><span class="ab-process-line" aria-hidden="true"><span class="ab-process-fill"></span></span><ol class="ab-process-list" style="--steps:${process.steps.length}">${process.steps
    .map(
      (step, index) =>
        `<li class="ab-step" data-step><span class="ab-step-badge" aria-hidden="true">${aboutIcon(PROCESS_ICONS[index % PROCESS_ICONS.length])}</span><span class="ab-step-number">${String(index + 1).padStart(2, '0')}</span><h3>${escapeHtml(step.title)}</h3>${step.text ? `<p>${escapeHtml(step.text)}</p>` : ''}</li>`,
    )
    .join('')}</ol></div></div></section>`;
}

function initials(name) {
  return String(name || '')
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join('');
}
function aboutTeamSection(team) {
  if (!team.members.length && !team.welcome) return '';
  const members = team.members
    .map((member) => {
      const photo = aboutImage(member.photo, `Foto de ${member.name}`);
      return `<article class="ab-member" data-reveal><div class="ab-member-photo">${photo || `<span class="ab-member-initials" aria-hidden="true">${escapeHtml(initials(member.name))}</span>`}</div><h3>${escapeHtml(member.name)}</h3>${member.role ? `<span class="ab-member-role">${escapeHtml(member.role)}</span>` : ''}${member.bio ? `<p>${escapeHtml(member.bio)}</p>` : ''}</article>`;
    })
    .join('');
  const welcome = team.welcome
    ? `<blockquote class="ab-welcome" data-reveal><span class="ab-quote-mark" aria-hidden="true">“</span><p>${escapeHtml(team.welcome)}</p>${team.welcomeSignature ? `<footer>${escapeHtml(team.welcomeSignature)}</footer>` : ''}</blockquote>`
    : '';
  return `<section class="ab-section ab-team" aria-labelledby="ab-team-title"><div class="ab-wrap">${aboutHead(team, 'ab-team-title')}<div class="ab-team-layout ${welcome && members ? '' : 'ab-team-single'}">${welcome}${members ? `<div class="ab-member-grid">${members}</div>` : ''}</div></div></section>`;
}

function formatMetric(value, decimals) {
  return Number(value).toLocaleString('pt-BR', { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
}
function aboutNumbersSection(section, metrics) {
  if (!metrics.length) return '';
  return `<section class="ab-section ab-numbers" aria-labelledby="ab-numbers-title"><div class="ab-wrap">${aboutHead(section, 'ab-numbers-title', 'center')}<dl class="ab-metrics ab-count-${Math.min(metrics.length, 5)}">${metrics
    .map(
      (metric) =>
        `<div class="ab-metric" data-reveal><dt>${escapeHtml(metric.label)}</dt><dd><span class="ab-metric-value" data-count="${Number(metric.value)}" data-decimals="${metric.decimals || 0}">${formatMetric(metric.value, metric.decimals || 0)}</span>${metric.suffix ? `<small>${escapeHtml(metric.suffix)}</small>` : ''}</dd>${metric.detail ? `<span class="ab-metric-detail">${escapeHtml(metric.detail)}</span>` : ''}</div>`,
    )
    .join('')}</dl></div></section>`;
}

function aboutGallerySection(gallery) {
  if (!gallery.images.length) return '';
  return `<section class="ab-section ab-gallery" aria-labelledby="ab-gallery-title"><div class="ab-wrap">${aboutHead(gallery, 'ab-gallery-title')}<ul class="ab-gallery-grid ${gallery.images.length >= 5 ? 'ab-gallery-mosaic' : ''}">${gallery.images
    .map(
      (image, index) =>
        `<li class="ab-gallery-item" data-reveal><button type="button" class="ab-gallery-open" data-gallery-open="${index}" aria-label="Ampliar foto${image.caption ? `: ${escapeHtml(image.caption)}` : ` ${index + 1}`}">${aboutImage(image.url, image.alt || image.caption)}</button>${image.caption ? `<span class="ab-gallery-caption">${escapeHtml(image.caption)}</span>` : ''}</li>`,
    )
    .join(
      '',
    )}</ul></div><div class="ab-lightbox" id="ab-lightbox" role="dialog" aria-modal="true" aria-label="Foto ampliada" hidden><button type="button" class="ab-lightbox-close" data-lightbox-close aria-label="Fechar foto">×</button><button type="button" class="ab-lightbox-nav ab-lightbox-prev" data-lightbox-step="-1" aria-label="Foto anterior">‹</button><figure><img id="ab-lightbox-image" alt=""><figcaption id="ab-lightbox-caption"></figcaption></figure><button type="button" class="ab-lightbox-nav ab-lightbox-next" data-lightbox-step="1" aria-label="Próxima foto">›</button></div></section>`;
}

function aboutTestimonialsSection(section, reviews, summary) {
  if (!reviews.length) return '';
  const average = summary?.total ? String(summary.average).replace('.', ',') : '';
  return `<section class="ab-section ab-testimonials" aria-labelledby="ab-reviews-title"><div class="ab-wrap"><div class="ab-carousel-head">${aboutHead(section, 'ab-reviews-title')}<div class="ab-carousel-side">${average ? `<p class="ab-review-average"><strong>${escapeHtml(average)}</strong>${starsMarkup(Math.round(summary.average))}<small>${summary.total} ${summary.total === 1 ? 'avaliação' : 'avaliações'}</small></p>` : ''}${reviews.length > 1 ? `<div class="ab-carousel-controls"><button type="button" class="ab-carousel-button" data-carousel-step="-1" aria-label="Avaliações anteriores">←</button><button type="button" class="ab-carousel-button" data-carousel-step="1" aria-label="Próximas avaliações">→</button></div>` : ''}</div></div><div class="ab-carousel" role="region" aria-roledescription="carrossel" aria-label="Avaliações de clientes" tabindex="0"><div class="ab-carousel-track" id="ab-carousel-track">${reviews.map((review, index) => `<div class="ab-carousel-slide" role="group" aria-roledescription="slide" aria-label="${index + 1} de ${reviews.length}">${reviewCard(review)}</div>`).join('')}</div></div><p class="sr-only" id="ab-carousel-status" aria-live="polite"></p></div></section>`;
}

function deliveryOptions() {
  const methods = storeData.settings.shipping?.methods;
  const names = (Array.isArray(methods) ? methods : [])
    .map((item) => (typeof item === 'string' ? item : item?.name))
    .filter(Boolean);
  return names.length ? names : ['Entrega a domicílio', 'Busca na Loja'];
}
function aboutLocationSection(location) {
  const { company, whatsapp, instagram } = companyLinks();
  const address = String(company.address || '').trim();
  const query = address
    ? encodeURIComponent(/brasil/i.test(address) ? address : `${address.replace(/\bN[º°o.]?\s*(\d+)/gi, '$1')}, Brasil`)
    : '';
  const details = [
    address
      ? `<li>${aboutIcon('pin')}<div><strong>Endereço</strong><span>${escapeHtml(address)}</span><a class="ab-text-link" href="${escapeHtml(`https://www.google.com/maps/search/?api=1&query=${query}`)}" target="_blank" rel="noopener noreferrer">Como chegar ↗</a></div></li>`
      : '',
    company.hours
      ? `<li>${aboutIcon('clock')}<div><strong>Horário de atendimento</strong><span>${escapeHtml(company.hours)}</span></div></li>`
      : '',
    company.phone || company.whatsapp
      ? `<li>${aboutIcon('phone')}<div><strong>Atendimento</strong><span>${escapeHtml(company.phone || company.whatsapp)}</span>${company.email ? `<a class="ab-text-link" href="mailto:${escapeHtml(company.email)}">${escapeHtml(company.email)}</a>` : ''}</div></li>`
      : '',
    `<li>${aboutIcon('truck')}<div><strong>Entrega e retirada</strong><span>${deliveryOptions().map(escapeHtml).join(' · ')}</span></div></li>`,
  ].join('');
  const buttons = [
    whatsapp
      ? `<a class="store-button ab-whatsapp" href="${escapeHtml(safeHref(whatsapp))}" target="_blank" rel="noopener noreferrer">Chamar no WhatsApp</a>`
      : '',
    instagram
      ? `<a class="store-button ab-instagram" href="${escapeHtml(safeHref(instagram))}" target="_blank" rel="noopener noreferrer">Seguir no Instagram</a>`
      : '',
  ].join('');
  const map =
    location.showMap && address
      ? `<div class="ab-map" data-reveal>${storeMapMarkup(`https://www.google.com/maps?q=${query}&output=embed`, `Mapa com a localização da ${company.name || 'Criattiva.sb'}`)}</div>`
      : '';
  return `<section class="ab-section ab-location" aria-labelledby="ab-location-title"><div class="ab-wrap ab-location-grid ${map ? '' : 'ab-location-single'}"><div class="ab-location-copy" data-reveal>${aboutHead(location, 'ab-location-title')}${location.text ? `<p class="ab-intro">${escapeHtml(location.text)}</p>` : ''}<ul class="ab-location-list">${details}</ul>${buttons ? `<div class="ab-location-actions">${buttons}</div>` : ''}</div>${map}</div></section>`;
}

function aboutCtaSection(cta) {
  if (!cta.title) return '';
  const { whatsapp } = companyLinks();
  const secondaryUrl = cta.secondaryUrl || whatsapp || '/#contato';
  const external = /^https?:/.test(secondaryUrl) ? ' target="_blank" rel="noopener noreferrer"' : '';
  return `<section class="ab-cta" aria-labelledby="ab-cta-title"><div class="ab-wrap"><div class="ab-cta-card" data-reveal><span class="ab-cta-glow" aria-hidden="true"></span><span class="ab-cmyk" aria-hidden="true"><i></i><i></i><i></i></span><h2 id="ab-cta-title">${escapeHtml(cta.title)}</h2>${cta.text ? `<p>${escapeHtml(cta.text)}</p>` : ''}<div class="ab-cta-actions">${cta.primaryText ? `<a class="store-button ab-cta-primary" href="${aboutLink(cta.primaryUrl, '/#produtos')}">${escapeHtml(cta.primaryText)} <span aria-hidden="true">→</span></a>` : ''}${cta.secondaryText ? `<a class="ab-cta-secondary" href="${escapeHtml(safeHref(secondaryUrl))}"${external}>${escapeHtml(cta.secondaryText)}</a>` : ''}</div></div></div></section>`;
}

// ---------- Montagem da página ----------

function aboutPageMarkup(data) {
  const about = data.about;
  const builders = {
    hero: () => aboutHeroSection(about.hero),
    story: () => aboutStorySection(about.story),
    essence: () => aboutEssenceSection(about.essence),
    differentials: () => aboutDifferentialsSection(about.differentials),
    process: () => aboutProcessSection(about.process),
    team: () => aboutTeamSection(about.team),
    numbers: () => aboutNumbersSection(about.numbers, data.metrics || []),
    gallery: () => aboutGallerySection(about.gallery),
    testimonials: () => aboutTestimonialsSection(about.testimonials, data.reviews || [], data.reviewSummary),
    location: () => aboutLocationSection(about.location),
    cta: () => aboutCtaSection(about.cta),
  };
  return (about.sectionOrder || Object.keys(builders))
    .filter((key) => builders[key] && about.sections?.[key]?.enabled !== false)
    .map((key) => builders[key]())
    .join('');
}

// Prévia do painel: o administrador abre /sobre?previa=1 e vê o rascunho guardado no próprio navegador.
function previewContent(published) {
  if (new URLSearchParams(location.search).get('previa') !== '1') return null;
  try {
    const draft = JSON.parse(localStorage.getItem(ABOUT_PREVIEW_KEY) || 'null');
    if (!draft || typeof draft !== 'object') return null;
    const clean = structuredClone(draft);
    clean.story.blocks = (clean.story.blocks || []).filter((block) => block.text);
    clean.story.timeline = (clean.story.timeline || []).filter((item) => item.year && item.title);
    clean.essence.values = (clean.essence.values || []).filter(Boolean);
    clean.differentials.items = (clean.differentials.items || []).filter((item) => item.title);
    clean.process.steps = (clean.process.steps || []).filter((item) => item.title);
    clean.team.members = (clean.team.members || []).filter((member) => member.name);
    clean.gallery.images = (clean.gallery.images || []).filter((image) => image.url);
    return { ...published, about: { ...published.about, ...clean } };
  } catch {
    return null;
  }
}

async function renderAboutPage() {
  configureBrand(storeData.settings);
  renderNav();
  const main = $('#store-main');
  main.innerHTML = '<div class="store-loading">Contando a nossa história…</div>';
  try {
    const response = await fetch('/api/v1/public/about');
    const published = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(published.error || 'Não foi possível carregar a página agora.');
    const preview = previewContent(published);
    const data = preview || published;
    if (data.about.seo?.title) document.title = data.about.seo.title;
    main.innerHTML = `${preview ? '<div class="ab-preview-bar" role="status"><strong>Prévia</strong> Estas alterações ainda não foram publicadas. Feche esta aba e publique pelo painel.</div>' : ''}<div class="ab-page">${aboutPageMarkup(data)}</div>`;
    aboutGallery = (data.about.gallery?.images || []).filter((image) => safeImage(image.url));
    setupAboutPage();
  } catch (error) {
    main.innerHTML = `<section class="store-section"><div class="news-empty"><strong>${escapeHtml(error.message)}</strong><a class="store-button" href="/">Voltar para a loja</a></div></section>`;
  } finally {
    renderFooter();
  }
}

// ---------- Interações ----------

let aboutGallery = [],
  lightboxIndex = 0,
  lightboxReturn = null;
const reduceMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

function animateCounter(node) {
  const target = Number(node.dataset.count),
    decimals = Number(node.dataset.decimals) || 0;
  if (!Number.isFinite(target) || reduceMotion()) return;
  const start = performance.now(),
    duration = 1400;
  const tick = (now) => {
    const progress = Math.min(1, (now - start) / duration),
      eased = 1 - Math.pow(1 - progress, 3);
    node.textContent = formatMetric(target * eased, decimals);
    if (progress < 1) requestAnimationFrame(tick);
    else node.textContent = formatMetric(target, decimals);
  };
  requestAnimationFrame(tick);
}
function updateProcessProgress() {
  const wrap = $('[data-process]');
  if (!wrap) return;
  const steps = $$('[data-step]', wrap),
    middle = window.innerHeight * 0.62;
  let reached = 0;
  steps.forEach((step, index) => {
    const active = step.getBoundingClientRect().top < middle;
    step.classList.toggle('is-active', active);
    if (active) reached = index + 1;
  });
  wrap.style.setProperty('--progress', steps.length ? reached / steps.length : 0);
}
function setupAboutPage() {
  aboutObserver?.disconnect();
  const items = $$('[data-reveal], .ab-metric-value');
  if (reduceMotion() || !('IntersectionObserver' in window)) {
    items.forEach((item) => item.classList.add('is-visible'));
  } else {
    document.documentElement.classList.add('ab-motion');
    aboutObserver = new IntersectionObserver(
      (entries) =>
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          entry.target.classList.add('is-visible');
          if (entry.target.matches('.ab-metric-value')) animateCounter(entry.target);
          aboutObserver.unobserve(entry.target);
        }),
      { threshold: 0.15, rootMargin: '0px 0px -40px 0px' },
    );
    items.forEach((item) => aboutObserver.observe(item));
  }
  updateProcessProgress();
  window.addEventListener('scroll', updateProcessProgress, { passive: true });
  $('#ab-carousel-track')?.addEventListener('scroll', updateCarouselStatus, { passive: true });
}

function selectMilestone(index, focus = false) {
  const tabs = $$('.ab-timeline-year');
  if (!tabs.length) return;
  const next = (index + tabs.length) % tabs.length;
  tabs.forEach((tab, position) => {
    const selected = position === next;
    tab.setAttribute('aria-selected', String(selected));
    tab.tabIndex = selected ? 0 : -1;
    $(`#ab-milestone-${position}`).hidden = !selected;
  });
  if (focus) tabs[next].focus();
}

function moveCarousel(step) {
  const track = $('#ab-carousel-track');
  if (!track) return;
  const slide = track.querySelector('.ab-carousel-slide');
  const gap = parseFloat(getComputedStyle(track).columnGap) || 0;
  const width = slide ? slide.getBoundingClientRect().width + gap : track.clientWidth;
  const atEnd = track.scrollLeft + track.clientWidth >= track.scrollWidth - 4;
  const atStart = track.scrollLeft <= 4;
  let left = track.scrollLeft + step * width;
  if (step > 0 && atEnd) left = 0;
  if (step < 0 && atStart) left = track.scrollWidth;
  track.scrollTo({ left, behavior: reduceMotion() ? 'auto' : 'smooth' });
}
function updateCarouselStatus() {
  const track = $('#ab-carousel-track'),
    status = $('#ab-carousel-status');
  if (!track || !status) return;
  const slides = $$('.ab-carousel-slide', track);
  const visible = slides.filter((slide) => {
    const box = slide.getBoundingClientRect(),
      area = track.getBoundingClientRect();
    return box.left >= area.left - 4 && box.right <= area.right + 4;
  });
  if (!visible.length) return;
  const first = slides.indexOf(visible[0]) + 1,
    last = slides.indexOf(visible[visible.length - 1]) + 1;
  status.textContent = `Mostrando ${first === last ? `avaliação ${first}` : `avaliações ${first} a ${last}`} de ${slides.length}.`;
}

function openLightbox(index, trigger) {
  const box = $('#ab-lightbox');
  if (!box || !aboutGallery.length) return;
  lightboxReturn = trigger || document.activeElement;
  showLightboxImage(index);
  box.hidden = false;
  document.body.classList.add('ab-lightbox-open');
  $('.ab-lightbox-close', box).focus();
}
function showLightboxImage(index) {
  lightboxIndex = (index + aboutGallery.length) % aboutGallery.length;
  const image = aboutGallery[lightboxIndex];
  const node = $('#ab-lightbox-image');
  node.src = safeImage(image.url);
  node.alt = image.alt || image.caption || `Foto ${lightboxIndex + 1} dos bastidores`;
  $('#ab-lightbox-caption').textContent = image.caption || '';
  $$('.ab-lightbox-nav').forEach((button) => (button.hidden = aboutGallery.length < 2));
}
function closeLightbox() {
  const box = $('#ab-lightbox');
  if (!box || box.hidden) return;
  box.hidden = true;
  document.body.classList.remove('ab-lightbox-open');
  lightboxReturn?.focus?.();
}

document.addEventListener('click', (event) => {
  if (!isAboutPage()) return;
  const tab = event.target.closest('[data-timeline]');
  if (tab) return selectMilestone(Number(tab.dataset.timeline));
  const carousel = event.target.closest('[data-carousel-step]');
  if (carousel) return moveCarousel(Number(carousel.dataset.carouselStep));
  const open = event.target.closest('[data-gallery-open]');
  if (open) return openLightbox(Number(open.dataset.galleryOpen), open);
  const step = event.target.closest('[data-lightbox-step]');
  if (step) return showLightboxImage(lightboxIndex + Number(step.dataset.lightboxStep));
  if (event.target.closest('[data-lightbox-close]') || event.target.id === 'ab-lightbox') closeLightbox();
});
document.addEventListener('keydown', (event) => {
  if (!isAboutPage()) return;
  const box = $('#ab-lightbox');
  if (box && !box.hidden) {
    if (event.key === 'Escape') closeLightbox();
    else if (event.key === 'ArrowRight') showLightboxImage(lightboxIndex + 1);
    else if (event.key === 'ArrowLeft') showLightboxImage(lightboxIndex - 1);
    else if (event.key === 'Tab') {
      const focusable = $$('button:not([hidden])', box);
      const first = focusable[0],
        last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }
    return;
  }
  const tab = event.target.closest?.('.ab-timeline-year');
  if (tab && ['ArrowRight', 'ArrowLeft', 'Home', 'End'].includes(event.key)) {
    event.preventDefault();
    const tabs = $$('.ab-timeline-year'),
      current = tabs.indexOf(tab);
    const next =
      event.key === 'Home'
        ? 0
        : event.key === 'End'
          ? tabs.length - 1
          : current + (event.key === 'ArrowRight' ? 1 : -1);
    selectMilestone(next, true);
    return;
  }
  if (event.target.closest?.('.ab-carousel') && ['ArrowRight', 'ArrowLeft'].includes(event.key)) {
    event.preventDefault();
    moveCarousel(event.key === 'ArrowRight' ? 1 : -1);
  }
});
