// Loja: identidade visual, menu, página inicial, vitrines, carrosséis, novidades e rodapé.
// Os arquivos de public/js/store/ são scripts comuns carregados em ordem pelo HTML e compartilham o escopo global.

function brandMarkup(settings, dark = false) {
  const company = settings.company || {},
    branding = settings.branding || {},
    customLogo = safeImage(branding.logo),
    logo =
      customLogo || (dark ? '/assets/criattiva-logo-horizontal-petroleo.png' : '/assets/criattiva-logo-horizontal.png');
  return `<img class="store-logo" src="${escapeHtml(logo)}" alt="${escapeHtml(company.name || 'Criattiva.sb')}">`;
}
function configureBrand(settings) {
  const brand = settings.branding || {},
    primary = String(brand.primaryColor || '').toLowerCase() === '#6844d6' ? '#01404f' : brand.primaryColor,
    soft = String(brand.secondaryColor || '').toLowerCase() === '#e9dcff' ? '#e4f1f1' : brand.secondaryColor,
    paper = String(brand.backgroundColor || '').toLowerCase() === '#fbf9ff' ? '#fbfdfd' : brand.backgroundColor;
  if (/^#[0-9a-f]{6}$/i.test(primary || '')) document.documentElement.style.setProperty('--brand', primary);
  if (/^#[0-9a-f]{6}$/i.test(soft || '')) document.documentElement.style.setProperty('--soft', soft);
  if (/^#[0-9a-f]{6}$/i.test(paper || '')) document.documentElement.style.setProperty('--paper', paper);
  $('#store-brand').innerHTML = brandMarkup(settings);
  let favicon = $('link[rel="icon"]');
  if (!favicon) {
    favicon = document.createElement('link');
    favicon.rel = 'icon';
    document.head.append(favicon);
  }
  favicon.href = safeImage(brand.favicon) || '/assets/criattiva-favicon.png?v=criattiva-brand-1';
  const seo = settings.seo || {};
  if (seo.title) document.title = seo.title;
  if (seo.description) {
    const meta = $('meta[name="description"]');
    if (meta) meta.content = seo.description;
  }
}
// A antiga seção "Sobre" da home virou a página /sobre: links antigos do menu continuam funcionando.
function menuUrl(url) {
  return /^\/?#sobre$/.test(String(url || '').trim()) ? '/sobre' : url;
}
function renderNav() {
  const custom = storeData.settings.header_menu;
  const nav = $('#main-nav');
  const items = Array.isArray(custom) ? custom : Array.isArray(custom?.items) ? custom.items : [];
  let links = items
    .filter((item) => item.active !== false)
    .sort((a, b) => (a.order || 0) - (b.order || 0))
    .map((item) => `<a href="${escapeHtml(safeHref(menuUrl(item.url)))}">${escapeHtml(item.label || 'Link')}</a>`)
    .join('');
  if (!links)
    links =
      '<a href="/#produtos">Produtos</a><a href="/#novidades">Novidades</a><a href="/sobre">Sobre Nós</a><a href="/#contato">Contato</a>';
  nav.innerHTML = links;
}
function renderHome() {
  const { settings, products, news, categories } = storeData;
  configureBrand(settings);
  renderNav();
  const company = settings.company || {},
    home = settings.home || {};
  homeSettings = home;
  homeBanners = (storeData.banners || []).filter((item) => item.placement === 'home');
  const banner = homeBanners[0];
  if (settings.maintenance?.enabled) {
    $('#store-main').innerHTML =
      `<section class="maintenance"><div><div class="section-kicker">CRIATTIVA.SB</div><h1>Estamos preparando novidades ✦</h1><p>${escapeHtml(settings.maintenance.message || 'Voltamos em breve!')}</p>${company.email ? `<a class="store-button" href="mailto:${escapeHtml(company.email)}">Fale com a gente</a>` : ''}</div></section>`;
    renderFooter();
    return;
  }
  const heroTitle = home.title || 'Feito com carinho, pensado para você';
  const heroDescription =
    home.description || 'Peças criativas e personalizadas para deixar cada momento ainda mais especial.';
  const summary = storeData.reviewSummary || {};
  const heroRating = summary.total
    ? `<a class="hero-rating" href="#avaliacoes"><span class="hero-rating-stars" aria-hidden="true">★★★★★</span><strong>${escapeHtml(String(summary.average).replace('.', ','))}</strong> de 5 em ${summary.total} ${summary.total === 1 ? 'avaliação' : 'avaliações'}</a>`
    : '';
  const heroQuote =
    home.showQuote !== false ? '<a class="hero-secondary" href="#orcamento">Pedir um orçamento</a>' : '';
  const hero = `<section class="hero" id="hero"><div class="hero-inner"><div class="hero-copy" data-reveal><div class="section-kicker">CRIATIVIDADE EM CADA DETALHE</div><span class="hero-cmyk" aria-hidden="true"><i></i><i></i><i></i></span><h1 id="hero-title">${escapeHtml(banner?.title || heroTitle)}</h1><p id="hero-description">${escapeHtml(banner?.description || heroDescription)}</p><a id="hero-button" class="store-button" href="${escapeHtml(safeHref(banner?.button_url || home.buttonUrl || '#produtos'))}">${escapeHtml(banner?.button_text || home.buttonText || 'Conheça os produtos')} <span>→</span></a>${heroQuote}${heroRating ? `<div class="hero-proof">${heroRating}</div>` : ''}</div><figure class="hero-media" data-reveal><span class="hero-shape hero-shape-one" aria-hidden="true"></span><span class="hero-shape hero-shape-two" aria-hidden="true"></span><span class="hero-dot hero-dot-c" aria-hidden="true"></span><span class="hero-dot hero-dot-m" aria-hidden="true"></span><span class="hero-dot hero-dot-y" aria-hidden="true"></span><img class="hero-art" src="/assets/logo-criattiva-quadrado-petroleo.jpeg" alt="Criattiva Gráfica &amp; Personalizados" fetchpriority="high"></figure><div class="hero-controls"><button data-hero-step="-1" aria-label="Banner anterior">‹</button><button data-hero-step="1" aria-label="Próximo banner">›</button></div></div></section>`;
  const chips = `<button class="filter-chip selected" data-category="all">Tudo</button>${categories.map((category) => `<button class="filter-chip" data-category="${escapeHtml(category.id)}">${escapeHtml(category.name)}</button>`).join('')}`;
  const productSection =
    home.showProducts !== false
      ? `<section class="store-section" id="produtos"><div class="section-head"><div><span class="section-kicker">PEÇAS COM PERSONALIDADE</span><h2>${escapeHtml(home.productsTitle || 'Feitas para encantar.')}</h2><p>${escapeHtml(home.productsDescription || 'Encontre algo especial para você ou para presentear.')}</p></div></div>${placementBanner('products')}<div class="filters">${chips}</div><div class="product-grid" id="product-grid">${renderProducts()}</div></section>`
      : '';
  const activeNews = news.filter((item) => item.featured).slice(0, 3).length
    ? news.filter((item) => item.featured).slice(0, 3)
    : news.slice(0, 3);
  const newsSection =
    home.showNews !== false
      ? `<section class="store-section" id="novidades"><div class="section-head"><div><span class="section-kicker">DO NOSSO ATELIÊ</span><h2>${escapeHtml(home.newsTitle || 'Novidades por aqui.')}</h2><p>${escapeHtml(home.newsDescription || 'Novas ideias e coleções para acompanhar de perto.')}</p></div><a href="/novidades" class="text-link">Ver todas as novidades ↗</a></div>${placementBanner('news')}<div class="news-grid">${activeNews.length ? activeNews.map(newsCard).join('') : '<div class="news-empty"><strong>Em breve, novidades cheias de criatividade.</strong><span>Enquanto isso, conte sua ideia para a gente.</span><a class="text-link" href="#orcamento">Pedir um orçamento →</a></div>'}</div></section>`
      : '';
  const reviewsSection =
    home.showReviews !== false
      ? `<section class="store-section product-carousel-section" id="product-showcase" data-product-carousel-root role="region" aria-roledescription="carrossel" aria-label="Produtos em destaque"><div class="section-head product-carousel-head"><div><span class="section-kicker">ESCOLHAS DA CRIATTIVA</span><h2>Produtos que inspiram.</h2><p>Ideias criativas e personalizadas, feitas com carinho.</p></div><div class="product-carousel-controls"><button type="button" data-product-carousel-step="-1" aria-label="Produtos anteriores" title="Produtos anteriores" hidden>‹</button><button type="button" data-product-carousel-step="1" aria-label="Próximos produtos" title="Próximos produtos" hidden>›</button><button type="button" data-product-carousel-toggle aria-label="Pausar rotação automática" title="Pausar rotação automática" hidden>Ⅱ</button></div></div>${products.length ? `<div class="product-carousel-viewport"><div class="product-carousel-track">${products.map((product, index) => `<div class="product-carousel-slide" role="group" aria-roledescription="slide" aria-label="Produto ${index + 1} de ${products.length}">${productCardMarkup(product)}</div>`).join('')}</div></div>` : '<p class="product-carousel-empty">Estamos preparando produtos especiais para você.</p>'}</section>`
      : '';
  const promoSection =
    home.showQuote !== false
      ? `<section class="store-section promo-section"><div class="promo-strip"><span class="promo-glow" aria-hidden="true"></span><div><span class="section-kicker">UM PRESENTE COM SIGNIFICADO</span><h2>${escapeHtml(home.promoTitle || 'Tem uma ideia em mente?')}</h2><p>${escapeHtml(home.promoDescription || 'A gente ajuda a transformar em algo especial.')}</p></div><svg class="promo-mug-icon" viewBox="0 0 64 64" aria-hidden="true"><path d="M12 17h31v21a11 11 0 0 1-11 11h-9a11 11 0 0 1-11-11V17Z"/><path d="M43 22h5a8 8 0 0 1 0 16h-5"/><path d="M9 54h43"/><path d="M19 10v3M28 7v6M37 10v3"/></svg><a href="#orcamento" class="store-button">Pedir um orçamento <span>→</span></a></div></section>`
      : '';
  const whatsappRaw = String(company.whatsapp || '').trim(),
    whatsappDigits = whatsappRaw.replace(/\D/g, ''),
    whatsappHref = whatsappRaw.startsWith('http')
      ? whatsappRaw
      : whatsappDigits
        ? `https://wa.me/${whatsappDigits}`
        : '';
  const instagramRaw = String(company.instagram || '').trim(),
    instagramName = instagramRaw
      .replace(/^@/, '')
      .replace(/^https?:\/\/(www\.)?instagram\.com\//i, '')
      .replace(/\/$/, ''),
    instagramHref = instagramRaw.startsWith('http')
      ? instagramRaw
      : instagramName
        ? `https://instagram.com/${encodeURIComponent(instagramName)}`
        : '';
  const contactCards = [
    whatsappHref
      ? `<a class="contact-channel contact-channel-whatsapp" href="${escapeHtml(safeHref(whatsappHref))}" target="_blank" rel="noopener noreferrer"><span class="contact-channel-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.768.966-.94 1.164-.173.198-.347.223-.644.074-.297-.149-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.074-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.67-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479s1.065 2.875 1.213 3.074c.149.198 2.095 3.2 5.076 4.487.709.306 1.262.489 1.694.626.712.226 1.36.194 1.872.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347z"/><path d="M12.05 0C5.495 0 .16 5.334.157 11.89c0 2.096.547 4.142 1.588 5.946L.057 24l6.315-1.658a11.88 11.88 0 0 0 5.683 1.448h.005c6.554 0 11.89-5.334 11.893-11.89A11.82 11.82 0 0 0 12.05 0zm-.005 21.79h-.004a9.87 9.87 0 0 1-5.031-1.378l-.361-.214-3.741.982.999-3.648-.235-.374a9.86 9.86 0 0 1-1.511-5.26c.001-5.45 4.437-9.884 9.893-9.884a9.83 9.83 0 0 1 6.985 2.896 9.82 9.82 0 0 1 2.892 6.988c-.003 5.45-4.44 9.886-9.886 9.886z"/></svg></span><span class="contact-channel-copy"><strong>WhatsApp</strong><small>Fale diretamente com a nossa equipe</small></span><span class="contact-channel-arrow" aria-hidden="true">↗</span></a>`
      : '',
    instagramHref
      ? `<a class="contact-channel contact-channel-instagram" href="${escapeHtml(safeHref(instagramHref))}" target="_blank" rel="noopener noreferrer"><span class="contact-channel-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle class="contact-icon-dot" cx="17.5" cy="6.8" r="1"/></svg></span><span class="contact-channel-copy"><strong>Instagram</strong><small>Acompanhe novidades e bastidores</small></span><span class="contact-channel-arrow" aria-hidden="true">↗</span></a>`
      : '',
    company.email
      ? `<a class="contact-channel contact-channel-email" href="mailto:${escapeHtml(company.email)}"><span class="contact-channel-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="m4 7 8 6 8-6"/></svg></span><span class="contact-channel-copy"><strong>E-mail</strong><small>${escapeHtml(company.email)}</small></span><span class="contact-channel-arrow" aria-hidden="true">↗</span></a>`
      : '',
  ]
    .filter(Boolean)
    .join('');
  const contactSection = `<section class="contact-section" id="contato"><div class="contact-inner"><div class="contact-heading"><span class="section-kicker">VAMOS CONVERSAR?</span><h2>Fale com a Criattiva.</h2><p>Escolha o canal que for melhor para você.</p></div><div class="contact-channel-grid">${contactCards || '<p class="contact-empty">Os canais de atendimento serão adicionados em breve.</p>'}</div></div></section>`;
  const quoteSection =
    home.showQuote !== false
      ? `<section class="quote-section" id="orcamento"><div class="quote-inner"><span class="section-kicker">VAMOS CRIAR ALGO ESPECIAL?</span><h2>${escapeHtml(home.quoteTitle || 'Conte sua ideia para a gente.')}</h2><p>${escapeHtml(home.quoteDescription || 'Envie sua solicitação de orçamento e nossa equipe conversa com você.')}</p><form id="quote-form" class="quote-form"><input name="name" required placeholder="Seu nome"><input name="email" type="email" required placeholder="Seu e-mail"><input name="phone" placeholder="Telefone / WhatsApp"><textarea name="details" required minlength="8" placeholder="O que você está imaginando?"></textarea><button class="store-button" type="submit">Solicitar orçamento <span>→</span></button><p class="quote-feedback full" role="status" aria-live="polite" hidden></p></form></div></section>`
      : '';
  const sections = {
    products: productSection,
    promo: promoSection,
    news: newsSection,
    testimonials: testimonialsSectionMarkup(),
    reviews: reviewsSection,
    contact: contactSection,
    quote: quoteSection,
  };
  const defaults = ['products', 'promo', 'news', 'testimonials', 'reviews', 'contact', 'quote'];
  const configured = Array.isArray(home.sectionOrder) ? home.sectionOrder : [];
  const order = mergeSectionOrder(configured, defaults).filter((key) => Object.hasOwn(sections, key) && sections[key]);
  const contactIndex = order.indexOf('contact');
  if (contactIndex >= 0) {
    order.splice(contactIndex, 1);
    const quoteIndex = order.indexOf('quote');
    order.splice(quoteIndex >= 0 ? quoteIndex : order.length, 0, 'contact');
  }
  $('#store-main').innerHTML = `<div class="home-modern">${hero}${order.map((key) => sections[key]).join('')}</div>`;
  $('#quote-form')?.addEventListener('submit', submitQuote);
  setupReviews();
  setupHeroCarousel();
  setupProductCarousel();
  setupHomeReveal();
  renderFooter();
}
// Animação suave ao rolar, como na página Sobre Nós. Só marca o que já existe na tela agora:
// cartões criados depois (filtro de categoria, por exemplo) aparecem direto.
let homeRevealObserver = null;
function setupHomeReveal() {
  homeRevealObserver?.disconnect();
  const root = $('.home-modern');
  if (!root || window.matchMedia('(prefers-reduced-motion: reduce)').matches || !('IntersectionObserver' in window))
    return;
  const items = $$(
    '.hero-copy, .hero-media, .section-head, .product-grid .product-card, .news-card, .news-empty, .review-card, .hr-carousel, .hr-cta, .promo-strip, .contact-heading, .contact-channel, .quote-inner > *',
    root,
  );
  root.classList.add('home-motion');
  homeRevealObserver = new IntersectionObserver(
    (entries) =>
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add('is-visible');
        homeRevealObserver.unobserve(entry.target);
      }),
    { threshold: 0.12, rootMargin: '0px 0px -40px 0px' },
  );
  items.forEach((item, index) => {
    item.setAttribute('data-reveal', '');
    item.style.setProperty('--reveal-delay', `${(index % 4) * 70}ms`);
    homeRevealObserver.observe(item);
  });
}
// Junta a ordem salva no painel com as seções que ainda não estão nela. Uma seção nova entra logo depois
// da seção que vem antes dela na ordem padrão, em vez de ir para o fim da página.
function mergeSectionOrder(saved, defaults) {
  const order = [...new Set(saved)];
  defaults.forEach((key, index) => {
    if (order.includes(key)) return;
    const previous = order.indexOf(defaults[index - 1]);
    order.splice(previous >= 0 ? previous + 1 : order.length, 0, key);
  });
  return order;
}
function setupHeroCarousel() {
  if (heroTimer) clearInterval(heroTimer);
  heroIndex = 0;
  updateHero();
  if (homeBanners.length > 1)
    heroTimer = setInterval(() => {
      heroIndex = (heroIndex + 1) % homeBanners.length;
      updateHero();
    }, 6000);
}
function setupProductCarousel() {
  if (productCarouselTimer) clearInterval(productCarouselTimer);
  productCarouselTimer = null;
  productCarouselIndex = 0;
  const root = $('[data-product-carousel-root]');
  if (!root) return;
  const track = $('.product-carousel-track', root);
  if (!track) return;
  const slides = $$('.product-carousel-slide', track),
    controls = $$('[data-product-carousel-step]', root),
    toggle = $('[data-product-carousel-toggle]', root);
  if (!slides.length) return;
  let visibleCount = 1,
    maxIndex = 0,
    paused = false;
  function update() {
    const offset = slides[productCarouselIndex]?.offsetLeft || 0;
    track.style.transform = `translate3d(-${offset}px,0,0)`;
    slides.forEach((slide, index) => {
      const visible = index >= productCarouselIndex && index < productCarouselIndex + visibleCount;
      slide.classList.toggle('is-visible', visible);
      slide.classList.toggle('is-current', index === productCarouselIndex);
      slide.setAttribute('aria-hidden', String(!visible));
      slide.inert = !visible;
    });
  }
  function updateToggle() {
    if (!toggle) return;
    const label = paused ? 'Retomar rotação automática' : 'Pausar rotação automática';
    toggle.textContent = paused ? '▶' : 'Ⅱ';
    toggle.setAttribute('aria-label', label);
    toggle.title = label;
    toggle.setAttribute('aria-pressed', String(paused));
  }
  function measure() {
    const capacity = window.innerWidth <= 600 ? 2 : window.innerWidth <= 850 ? 3 : 4;
    visibleCount = slides.length === 1 ? 1 : Math.min(capacity, slides.length - 1);
    track.style.setProperty('--carousel-visible', String(visibleCount));
    track.dataset.visible = String(visibleCount);
    maxIndex = Math.max(0, slides.length - visibleCount);
    productCarouselIndex = Math.min(productCarouselIndex, maxIndex);
    controls.forEach((button) => (button.hidden = maxIndex === 0));
    if (toggle) toggle.hidden = maxIndex === 0;
    update();
  }
  function stop() {
    if (productCarouselTimer) clearInterval(productCarouselTimer);
    productCarouselTimer = null;
  }
  function start() {
    stop();
    if (paused || maxIndex === 0 || document.hidden) return;
    productCarouselTimer = window.setInterval(() => move(1), 5000);
  }
  function move(step) {
    if (maxIndex === 0) return;
    productCarouselIndex = (productCarouselIndex + step + maxIndex + 1) % (maxIndex + 1);
    update();
  }
  controls.forEach((button) =>
    button.addEventListener('click', () => {
      move(Number(button.dataset.productCarouselStep));
      start();
    }),
  );
  toggle?.addEventListener('click', () => {
    paused = !paused;
    updateToggle();
    paused ? stop() : start();
  });
  document.addEventListener('visibilitychange', () => (document.hidden ? stop() : start()));
  window.addEventListener(
    'resize',
    () => {
      measure();
      start();
    },
    { passive: true },
  );
  measure();
  updateToggle();
  start();
}
function updateHero() {
  const hero = $('#hero');
  if (!hero) return;
  const banner = homeBanners[heroIndex];
  const image = safeImage(banner?.image_url);
  hero.classList.toggle('has-image', Boolean(image));
  hero.style.backgroundImage = image ? `url("${image.replaceAll('"', '%22')}")` : '';
  $('#hero-title').textContent = banner?.title || homeSettings.title || 'Feito com carinho, pensado para você';
  $('#hero-description').textContent =
    banner?.description ||
    homeSettings.description ||
    'Peças criativas e personalizadas para deixar cada momento ainda mais especial.';
  const link = $('#hero-button');
  link.href = safeHref(banner?.button_url || homeSettings.buttonUrl || '#produtos');
  link.innerHTML = `${escapeHtml(banner?.button_text || homeSettings.buttonText || 'Conheça os produtos')} <span>→</span>`;
  $$('.hero-controls button', hero).forEach((button) => (button.hidden = homeBanners.length < 2));
}
function renderProductCard(product) {
  const image = imageFrom(product),
    category = storeData.categories.find((item) => item.id === product.category_id);
  const unavailable = Number(product.stock) === 0 && !product.made_to_order;
  return `<article class="product-card"><a class="product-photo" href="${escapeHtml(productHref(product))}" aria-label="Ver detalhes de ${escapeHtml(product.title)}">${image ? `<img src="${escapeHtml(image)}" alt="${escapeHtml(product.title)}" loading="lazy">` : '<span class="product-placeholder">✿</span>'}${product.compare_at_price && Number(product.compare_at_price) > Number(product.price) ? '<span class="product-tag">OFERTA</span>' : ''}</a><div class="product-info"><span class="product-category">${escapeHtml(category?.name || 'Criattiva')}</span><h3 class="product-name"><a href="${escapeHtml(productHref(product))}">${escapeHtml(product.title)}</a></h3><div class="product-description">${escapeHtml(product.description || 'Feito com carinho, especialmente para você.')}</div><div class="product-bottom"><div class="product-price">${money(product.price)}${product.compare_at_price && Number(product.compare_at_price) > Number(product.price) ? ` <del>${money(product.compare_at_price)}</del>` : ''}</div><button class="add-cart" data-add="${escapeHtml(product.id)}" aria-label="Adicionar ${escapeHtml(product.title)} à sacola" ${unavailable ? 'disabled title="Indisponível"' : ''}>${unavailable ? '−' : '+'}</button></div></div></article>`;
}
function productCardMarkup(product) {
  return renderProductCard(product);
}
function renderProducts() {
  const list = storeData.products.filter(
    (product) => categoryFilter === 'all' || product.category_id === categoryFilter,
  );
  if (!list.length)
    return '<div class="store-loading" style="grid-column:1/-1;padding:30px">Nenhum produto disponível nesta categoria por enquanto.</div>';
  return list.map(renderProductCard).join('');
}
function newsCard(item) {
  const image = safeImage(item.image_url);
  return `<article class="news-card"><div class="news-image">${image ? `<img class="news-card-image" src="${escapeHtml(image)}" alt="${escapeHtml(item.title)}" loading="lazy">` : '✳'}</div><div class="news-copy"><small>${escapeHtml(item.category || 'Novidade')}</small><h3>${escapeHtml(item.title)}</h3><p>${escapeHtml(item.excerpt || 'Acompanhe os detalhes desta novidade da Criattiva.sb.')}</p><p class="news-date">${date(item.publish_at)}</p></div></article>`;
}
function placementBanner(placement) {
  const banner = (storeData.banners || []).find((item) => item.placement === placement);
  if (!banner) return '';
  const image = safeImage(banner.image_url);
  return `<a class="placement-banner" href="${escapeHtml(safeHref(banner.button_url || '#'))}" ${image ? `style="background-image:url('${escapeHtml(image.replaceAll("'", '%27'))}')"` : ''}><span>${escapeHtml(banner.title)}</span>${banner.description ? `<small>${escapeHtml(banner.description)}</small>` : ''}</a>`;
}

// O mapa do Google só carrega com o aceite de cookies (cookie-consent.js); sem aceite, aparece o botão "Mostrar mapa".
function storeMapMarkup(src, title) {
  if (typeof consentMapMarkup === 'function') return consentMapMarkup(src, title);
  return `<iframe title="${escapeHtml(title)}" src="${escapeHtml(src)}" loading="lazy" referrerpolicy="no-referrer-when-downgrade"></iframe>`;
}
// Mapa do Google com o endereço cadastrado no painel. Sem endereço, nada aparece.
function footerMap(address) {
  if (!address) return '';
  // "N52" ou "Nº 52" confundem a busca do Google; o número sozinho e o país deixam o pin mais preciso.
  const searchable = address.replace(/\bN[º°o.]?\s*(\d+)/gi, '$1');
  const query = encodeURIComponent(/brasil/i.test(searchable) ? searchable : `${searchable}, Brasil`);
  return `<div class="footer-map">${storeMapMarkup(`https://www.google.com/maps?q=${query}&output=embed`, 'Mapa com a localização da loja')}<a class="footer-link footer-map-link" href="${escapeHtml(`https://www.google.com/maps/search/?api=1&query=${query}`)}" target="_blank" rel="noopener noreferrer">Como chegar ↗</a></div>`;
}
async function renderFooter() {
  const company = storeData.settings.company || {},
    footer = storeData.settings.footer || {},
    paymentCopy =
      footer.paymentMethods === 'Pix, cartão e transferência' ? 'Pix, cartão e dinheiro' : footer.paymentMethods;
  let policies = [];
  try {
    policies = await fetch('/api/v1/public/policies').then((r) => r.json());
  } catch {}
  const instagram = company.instagram
    ? company.instagram.startsWith('http')
      ? company.instagram
      : `https://instagram.com/${company.instagram.replace('@', '')}`
    : '';
  const whatsapp = company.whatsapp
    ? company.whatsapp.startsWith('http')
      ? company.whatsapp
      : `https://wa.me/${company.whatsapp.replace(/\D/g, '')}`
    : '';
  const currentYear = new Date().getFullYear();
  $('#store-footer').innerHTML = `<div class="footer-inner"><div class="footer-main">
    <section class="footer-brand-block"><a href="/" class="store-brand" aria-label="${escapeHtml(company.name || 'Criattiva.sb')} — página inicial">${brandMarkup(storeData.settings, true)}</a><p class="footer-about">${escapeHtml(footer.about || 'Criatividade em cada detalhe.')}</p>${footerMap(company.address)}</section>
    <nav class="footer-column" aria-label="Navegação no rodapé"><h2 class="footer-heading">Explore</h2><a class="footer-link" href="/">Início</a><a class="footer-link" href="/#produtos">Produtos</a><a class="footer-link" href="/novidades">Novidades</a><a class="footer-link" href="/sobre">Sobre Nós</a></nav>
    <section class="footer-column"><h2 class="footer-heading">Atendimento</h2><div class="footer-link-list">${company.email ? `<a class="footer-link" href="mailto:${escapeHtml(company.email)}"><span class="footer-link-label">E-mail</span>${escapeHtml(company.email)}</a>` : ''}${company.phone ? `<a class="footer-link" href="tel:${escapeHtml(company.phone)}"><span class="footer-link-label">Telefone</span>${escapeHtml(company.phone)}</a>` : ''}${whatsapp ? `<a class="footer-link" href="${escapeHtml(safeHref(whatsapp))}" target="_blank" rel="noreferrer"><span class="footer-link-label">WhatsApp</span>Fale com a nossa equipe ↗</a>` : ''}${instagram ? `<a class="footer-link" href="${escapeHtml(safeHref(instagram))}" target="_blank" rel="noreferrer"><span class="footer-link-label">Instagram</span>Acompanhe a Criattiva ↗</a>` : ''}${company.email || company.phone || whatsapp || instagram ? '' : '<a class="footer-link" href="/#orcamento">Fale com a gente pelo formulário ↗</a>'}</div>${company.hours ? `<p class="footer-detail"><span class="footer-link-label">Horário de atendimento</span>${escapeHtml(company.hours)}</p>` : ''}</section>
    <section class="footer-column"><h2 class="footer-heading">Informações</h2>${paymentCopy ? `<p class="footer-detail"><span class="footer-link-label">Pagamento</span>${escapeHtml(paymentCopy)}</p>` : ''}${footer.shipping ? `<p class="footer-detail"><span class="footer-link-label">Entrega</span>${escapeHtml(footer.shipping)}</p>` : ''}${company.address ? `<p class="footer-detail"><span class="footer-link-label">Endereço</span>${escapeHtml(company.address)}</p>` : ''}<div class="policy-links">${policies.map((policy) => `<button data-policy="${escapeHtml(policy.policy_key)}">${escapeHtml(policy.title)}</button>`).join('')}<button type="button" data-cookie-settings>Preferências de cookies</button></div></section>
  </div><div class="footer-bottom"><span>© ${currentYear} ${escapeHtml(company.name || 'Criattiva.sb')}. Todos os direitos reservados.</span><span>${company.cnpj ? `CNPJ ${escapeHtml(company.cnpj)} · ` : ''}Feito com carinho, pela Criattiva.sb.</span></div></div>`;
}
