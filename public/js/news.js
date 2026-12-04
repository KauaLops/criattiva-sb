const esc = (value) =>
  String(value ?? '').replace(
    /[&<>"']/g,
    (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char],
  );
const date = (value) => (value ? new Intl.DateTimeFormat('pt-BR', { dateStyle: 'long' }).format(new Date(value)) : '');
let newsItems = [];
function safeImage(value) {
  const url = String(value || '').trim();
  if (url.startsWith('/') && !url.startsWith('//')) return url;
  try {
    const parsed = new URL(url);
    return ['http:', 'https:'].includes(parsed.protocol) ? parsed.href : '';
  } catch {
    return '';
  }
}
const safeHref = (value) => {
  const url = String(value || '').trim();
  return /^(https?:\/\/|mailto:|tel:|#|\/(?!\/))/.test(url) ? url : '#';
};
async function applySettings() {
  try {
    const result = await fetch('/api/v1/public/home').then((response) => response.json());
    const settings = result.settings || {},
      menu = settings.header_menu,
      items = Array.isArray(menu?.items) ? menu.items : Array.isArray(menu) ? menu : [];
    if (items.length)
      document.querySelectorAll('.main-nav').forEach(
        (nav) =>
          (nav.innerHTML = items
            .filter((item) => item.active !== false)
            .map(
              (item) =>
                `<a href="${esc(safeHref(/^\/?#sobre$/.test(String(item.url || '').trim()) ? '/sobre' : item.url))}">${esc(item.label || 'Link')}</a>`,
            )
            .join('')),
      );
    const brand = settings.branding || {};
    const primary = String(brand.primaryColor || '').toLowerCase() === '#6844d6' ? '#01404f' : brand.primaryColor;
    if (/^#[0-9a-f]{6}$/i.test(primary || '')) document.documentElement.style.setProperty('--brand', primary);
    if (brand.favicon && /^(https?:\/\/|\/(?!\/))/.test(brand.favicon))
      document.querySelector('link[rel="icon"]').href = brand.favicon;
  } catch {}
}
function card(item, index) {
  const image = safeImage(item.image_url);
  return `<article class="news-card"><div class="news-image">${image ? `<img class="news-card-image" src="${esc(image)}" alt="${esc(item.title)}" loading="lazy">` : '✳'}</div><div class="news-copy"><small>${esc(item.category || 'Novidade')}</small><h3>${esc(item.title)}</h3><p>${esc(item.excerpt || 'Acompanhe os detalhes desta novidade da Criattiva.sb.')}</p><p class="news-date">${date(item.publish_at)}</p><button class="text-link" data-open-news="${index}">Ler novidade ↗</button></div></article>`;
}
async function boot() {
  try {
    const response = await fetch('/api/v1/public/news');
    if (!response.ok) throw new Error('Não foi possível carregar as novidades.');
    newsItems = await response.json();
    document.querySelector('#news-grid').innerHTML = newsItems.length
      ? newsItems.map(card).join('')
      : '<div class="store-loading" style="grid-column:1/-1">Estamos preparando novidades para compartilhar com você.</div>';
    const result = await fetch('/api/v1/public/home').then((r) => r.json());
    const settings = result.settings || {},
      logo = settings.branding?.logo,
      company = settings.company || {};
    if (logo && /^(https?:\/\/|\/(?!\/))/.test(logo)) {
      document
        .querySelectorAll('.store-brand')
        .forEach(
          (brand) =>
            (brand.innerHTML = `<img class="store-logo" src="${esc(logo)}" alt="${esc(company.name || 'Criattiva.sb')}">`),
        );
    }
    if (settings.branding?.favicon && /^(https?:\/\/|\/(?!\/))/.test(settings.branding.favicon))
      document.querySelector('link[rel="icon"]').href = settings.branding.favicon;
  } catch (error) {
    document.querySelector('#news-grid').innerHTML = `<p class="store-loading">${esc(error.message)}</p>`;
  }
}
document.addEventListener('click', (event) => {
  const button = event.target.closest('[data-open-news]');
  if (button) {
    const item = newsItems[Number(button.dataset.openNews)];
    if (!item) return;
    let modal = document.querySelector('#news-modal');
    if (!modal) {
      modal = document.createElement('div');
      modal.id = 'news-modal';
      modal.className = 'site-modal';
      document.body.append(modal);
    }
    modal.innerHTML = `<article class="site-modal-card"><button class="site-modal-close" data-close-news>×</button><span class="section-kicker">${esc(item.category || 'NOVIDADE')} · ${esc(date(item.publish_at))}</span><h2>${esc(item.title)}</h2>${safeImage(item.image_url) ? `<img class="page-cover news-modal-image" src="${esc(safeImage(item.image_url))}" alt="${esc(item.title)}">` : ''}<p>${esc(item.body || item.excerpt || '')}</p>${item.video_url ? `<a class="text-link" href="${/^https?:\/\//.test(item.video_url) ? esc(item.video_url) : '#'}" target="_blank" rel="noreferrer">Assistir ao vídeo ↗</a>` : ''}</article>`;
    modal.classList.add('open');
    return;
  }
  if (event.target.closest('[data-close-news]') || event.target.id === 'news-modal')
    document.querySelector('#news-modal')?.classList.remove('open');
});
document.addEventListener(
  'error',
  (event) => {
    const image = event.target;
    if (!(image instanceof HTMLImageElement)) return;
    if (image.classList.contains('news-card-image')) image.replaceWith(document.createTextNode('✳'));
    else if (image.classList.contains('news-modal-image')) image.remove();
  },
  true,
);
boot();
applySettings();
