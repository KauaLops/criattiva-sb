const esc = (value) =>
  String(value ?? '').replace(
    /[&<>"']/g,
    (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char],
  );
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
    const brand = settings.branding || {},
      company = settings.company || {};
    if (brand.logo && /^(https?:\/\/|\/(?!\/))/.test(brand.logo))
      document
        .querySelectorAll('.store-brand')
        .forEach(
          (item) =>
            (item.innerHTML = `<img class="store-logo" src="${esc(brand.logo)}" alt="${esc(company.name || 'Criattiva.sb')}">`),
        );
    if (brand.favicon && /^(https?:\/\/|\/(?!\/))/.test(brand.favicon))
      document.querySelector('link[rel="icon"]').href = brand.favicon;
  } catch {}
}
async function boot() {
  const slug = decodeURIComponent(location.pathname.split('/').pop() || '');
  try {
    const response = await fetch(`/api/v1/public/pages/${encodeURIComponent(slug)}`);
    const page = await response.json();
    if (!response.ok) throw new Error(page.error || 'Página não encontrada.');
    document.title = `${page.title} · Criattiva.sb`;
    document.querySelector('#page-content').innerHTML =
      `<div class="section-kicker">CRIATTIVA.SB</div><h1>${esc(page.title)}</h1>${page.image_url ? `<img class="page-cover" src="${esc(page.image_url)}" alt="${esc(page.title)}">` : ''}<div class="page-body">${esc(page.content)}</div>`;
    const result = await fetch('/api/v1/public/home').then((r) => r.json());
    const settings = result.settings || {},
      logo = settings.branding?.logo,
      company = settings.company || {};
    if (logo && /^(https?:\/\/|\/(?!\/))/.test(logo))
      document
        .querySelectorAll('.store-brand')
        .forEach(
          (brand) =>
            (brand.innerHTML = `<img src="${esc(logo)}" alt="${esc(company.name || 'Criattiva.sb')}" style="max-height:39px;max-width:180px;object-fit:contain">`),
        );
    if (settings.branding?.favicon && /^(https?:\/\/|\/(?!\/))/.test(settings.branding.favicon))
      document.querySelector('link[rel="icon"]').href = settings.branding.favicon;
  } catch (error) {
    document.querySelector('#page-content').innerHTML =
      `<h1>Não encontramos esta página.</h1><p class="inner-lead">${esc(error.message)}</p><a class="store-button" href="/">Voltar para a loja</a>`;
  }
}
boot();
applySettings();
