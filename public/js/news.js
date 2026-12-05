const formatNewsDate = (value) => (value ? new Intl.DateTimeFormat('pt-BR', { dateStyle: 'long' }).format(new Date(value)) : '');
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
function renderNewsCard(item, index) {
  const image = safeImage(item.image_url);
  return `<article class="news-card"><div class="news-image">${image ? `<img class="news-card-image" src="${escapeHtml(image)}" alt="${escapeHtml(item.title)}" loading="lazy">` : '✳'}</div><div class="news-copy"><small>${escapeHtml(item.category || 'Novidade')}</small><h3>${escapeHtml(item.title)}</h3><p>${escapeHtml(item.excerpt || 'Acompanhe os detalhes desta novidade da Criattiva.sb.')}</p><p class="news-date">${formatNewsDate(item.publish_at)}</p><button class="text-link" data-open-news="${index}">Ler novidade ↗</button></div></article>`;
}
async function loadNews() {
  try {
    const response = await fetch('/api/v1/public/news');
    if (!response.ok) throw new Error('Não foi possível carregar as novidades.');
    newsItems = await response.json();
    document.querySelector('#news-grid').innerHTML = newsItems.length
      ? newsItems.map(renderNewsCard).join('')
      : '<div class="store-loading" style="grid-column:1/-1">Estamos preparando novidades para compartilhar com você.</div>';
  } catch (error) {
    document.querySelector('#news-grid').innerHTML = `<p class="store-loading">${escapeHtml(error.message)}</p>`;
  }
}
document.addEventListener('click', (event) => {
  const button = event.target.closest('[data-open-news]');
  if (button) {
    const item = newsItems[Number(button.dataset.openNews)];
    if (!item) return;
    const image = safeImage(item.image_url);
    let modal = document.querySelector('#news-modal');
    if (!modal) {
      modal = document.createElement('div');
      modal.id = 'news-modal';
      modal.className = 'site-modal';
      document.body.append(modal);
    }
    modal.innerHTML = `<article class="site-modal-card"><button class="site-modal-close" data-close-news>×</button><span class="section-kicker">${escapeHtml(item.category || 'NOVIDADE')} · ${escapeHtml(formatNewsDate(item.publish_at))}</span><h2>${escapeHtml(item.title)}</h2>${image ? `<img class="page-cover news-modal-image" src="${escapeHtml(image)}" alt="${escapeHtml(item.title)}">` : ''}<p>${escapeHtml(item.body || item.excerpt || '')}</p>${item.video_url ? `<a class="text-link" href="${/^https?:\/\//.test(item.video_url) ? escapeHtml(item.video_url) : '#'}" target="_blank" rel="noreferrer">Assistir ao vídeo ↗</a>` : ''}</article>`;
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
loadNews();
loadPageSettings({ useStoreTheme: true });
