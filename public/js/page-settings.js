const escapeHtml = (value) =>
  String(value ?? '').replace(
    /[&<>"']/g,
    (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char],
  );
const safeHref = (value) => {
  const url = String(value || '').trim();
  return /^(https?:\/\/|mailto:|tel:|#|\/(?!\/))/.test(url) ? url : '#';
};

function renderMainMenu(menu) {
  const items = Array.isArray(menu?.items) ? menu.items : menu;
  if (!Array.isArray(items) || !items.length) return;

  const links = items
    .filter((item) => item.active !== false)
    .map((item) => {
      const url = /^\/?#sobre$/.test(String(item.url || '').trim()) ? '/sobre' : item.url;
      return '<a href="' + escapeHtml(safeHref(url)) + '">' + escapeHtml(item.label || 'Link') + '</a>';
    })
    .join('');
  document.querySelectorAll('.main-nav').forEach((nav) => {
    nav.innerHTML = links;
  });
}

function applyBranding(brand, companyName, useStoreTheme) {
  if (useStoreTheme) {
    const primary = String(brand.primaryColor || '').toLowerCase() === '#6844d6' ? '#01404f' : brand.primaryColor;
    if (/^#[0-9a-f]{6}$/i.test(primary || '')) document.documentElement.style.setProperty('--brand', primary);
  }
  if (brand.logo && /^(https?:\/\/|\/(?!\/))/.test(brand.logo)) {
    document.querySelectorAll('.store-brand').forEach((container) => {
      const logo = document.createElement('img');
      logo.src = brand.logo;
      logo.alt = companyName || 'Criattiva.sb';
      if (useStoreTheme) logo.className = 'store-logo';
      else logo.style.cssText = 'max-height:39px;max-width:180px;object-fit:contain';
      container.replaceChildren(logo);
    });
  }
  if (brand.favicon && /^(https?:\/\/|\/(?!\/))/.test(brand.favicon))
    document.querySelector('link[rel="icon"]').href = brand.favicon;
}

async function loadPageSettings({ useStoreTheme = false } = {}) {
  try {
    const response = await fetch('/api/v1/public/home');
    if (!response.ok) return;
    const { settings } = await response.json();
    if (!settings) return;
    renderMainMenu(settings.header_menu);
    applyBranding(settings.branding || {}, settings.company?.name, useStoreTheme);
  } catch {
    // Sem configurações, a página continua com o menu e a marca do HTML.
  }
}
