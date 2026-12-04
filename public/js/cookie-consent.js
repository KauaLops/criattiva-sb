// Aviso de cookies (LGPD). A loja só usa cookies essenciais (carrinho, login e segurança), que não dependem de aceite.
// O único opcional é o mapa do Google (rodapé e página Sobre Nós): ele só carrega depois que a pessoa aceita.
// A escolha fica salva neste navegador e pode ser mudada em "Preferências de cookies", no rodapé.

const COOKIE_CONSENT_KEY = 'criattiva-cookies';
const COOKIE_CONSENT_VERSION = 1;

function cookieConsent() {
  try {
    const saved = JSON.parse(localStorage.getItem(COOKIE_CONSENT_KEY) || 'null');
    return saved && saved.version === COOKIE_CONSENT_VERSION ? saved : null;
  } catch {
    return null;
  }
}

function cookieConsentAllows(category) {
  return category === 'essential' || Boolean(cookieConsent()?.[category]);
}

function saveCookieConsent(choices) {
  const value = { version: COOKIE_CONSENT_VERSION, maps: Boolean(choices.maps), savedAt: new Date().toISOString() };
  try {
    localStorage.setItem(COOKIE_CONSENT_KEY, JSON.stringify(value));
  } catch {
    // Sem localStorage (modo privado antigo): vale só para esta visita.
  }
  applyCookieConsent();
  document.dispatchEvent(new CustomEvent('cookie-consent', { detail: value }));
}

function cookieEscape(value) {
  return String(value ?? '').replace(
    /[&<>"']/g,
    (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char],
  );
}

// Mapa que respeita a escolha: com aceite vira o iframe do Google; sem aceite, um quadro com o botão "Mostrar mapa".
function consentMapMarkup(src, title, className = '') {
  const attrs = `data-consent-map data-src="${cookieEscape(src)}" data-title="${cookieEscape(title)}"`;
  if (cookieConsentAllows('maps'))
    return `<div class="consent-map ${cookieEscape(className)}" ${attrs}><iframe title="${cookieEscape(title)}" src="${cookieEscape(src)}" loading="lazy" referrerpolicy="no-referrer-when-downgrade"></iframe></div>`;
  return `<div class="consent-map consent-map-blocked ${cookieEscape(className)}" ${attrs}><div class="consent-map-note"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21s-7-6.1-7-11.5A7 7 0 0 1 19 9.5C19 14.9 12 21 12 21Z"/><circle cx="12" cy="9.5" r="2.5"/></svg><p>O mapa é do Google e usa cookies dele.</p><button type="button" data-consent-allow-maps>Mostrar mapa</button></div></div>`;
}

function applyCookieConsent() {
  if (!cookieConsentAllows('maps')) return;
  document.querySelectorAll('.consent-map-blocked[data-consent-map]').forEach((box) => {
    box.classList.remove('consent-map-blocked');
    box.innerHTML = `<iframe title="${cookieEscape(box.dataset.title)}" src="${cookieEscape(box.dataset.src)}" loading="lazy" referrerpolicy="no-referrer-when-downgrade"></iframe>`;
  });
}

let cookieBannerReturnFocus = null;

function openCookieBanner(detailed = false) {
  closeCookieBanner(false);
  const current = cookieConsent();
  const policyLink =
    typeof showPolicy === 'function'
      ? ' <button type="button" class="cookie-link" data-policy="cookies">Política de Cookies</button>'
      : '';
  const banner = document.createElement('section');
  banner.id = 'cookie-banner';
  banner.className = 'cookie-banner';
  banner.setAttribute('role', 'dialog');
  banner.setAttribute('aria-modal', 'false');
  banner.setAttribute('aria-labelledby', 'cookie-banner-title');
  banner.setAttribute('aria-describedby', 'cookie-banner-text');
  banner.innerHTML = `<div class="cookie-card"><div class="cookie-icon" aria-hidden="true">🍪</div><div class="cookie-copy"><h2 id="cookie-banner-title">A gente usa cookies</h2><p id="cookie-banner-text">Usamos cookies essenciais para o carrinho, o login e a segurança da loja. Com o seu aceite, também mostramos o mapa do Google, que usa cookies dele.${policyLink}</p><form class="cookie-options" ${detailed ? '' : 'hidden'}><label class="cookie-option"><input type="checkbox" checked disabled><span><strong>Essenciais</strong><small>Carrinho, login e segurança. Sempre ativos.</small></span></label><label class="cookie-option"><input type="checkbox" name="maps" ${current?.maps ? 'checked' : ''}><span><strong>Mapa do Google</strong><small>Mostra onde a loja fica, no rodapé e na página Sobre Nós.</small></span></label></form></div><div class="cookie-actions">${detailed ? '<button type="button" class="cookie-btn cookie-btn-primary" data-cookie-save>Salvar escolhas</button>' : '<button type="button" class="cookie-btn cookie-btn-primary" data-cookie-accept>Aceitar todos</button>'}<button type="button" class="cookie-btn" data-cookie-essential>Só os essenciais</button>${detailed ? '' : '<button type="button" class="cookie-link" data-cookie-customize>Personalizar</button>'}</div></div>`;
  document.body.appendChild(banner);
  requestAnimationFrame(() => banner.classList.add('is-open'));
  if (detailed || current) {
    cookieBannerReturnFocus = document.activeElement;
    banner.querySelector(detailed ? 'input[name="maps"]' : '[data-cookie-accept]')?.focus();
  }
}

function closeCookieBanner(restoreFocus = true) {
  const banner = document.getElementById('cookie-banner');
  if (!banner) return;
  banner.remove();
  if (restoreFocus && cookieBannerReturnFocus?.isConnected) cookieBannerReturnFocus.focus();
  cookieBannerReturnFocus = null;
}

document.addEventListener('click', (event) => {
  const target = event.target;
  if (!(target instanceof Element)) return;
  if (target.closest('[data-cookie-accept]')) {
    saveCookieConsent({ maps: true });
    closeCookieBanner();
  } else if (target.closest('[data-cookie-essential]')) {
    saveCookieConsent({ maps: false });
    closeCookieBanner();
  } else if (target.closest('[data-cookie-save]')) {
    const form = document.querySelector('#cookie-banner .cookie-options');
    saveCookieConsent({ maps: form?.elements.maps.checked });
    closeCookieBanner();
  } else if (target.closest('[data-cookie-customize]')) {
    openCookieBanner(true);
  } else if (target.closest('[data-cookie-settings]')) {
    openCookieBanner(true);
  } else if (target.closest('[data-consent-allow-maps]')) {
    saveCookieConsent({ maps: true });
    closeCookieBanner(false);
  }
});

document.addEventListener('keydown', (event) => {
  // Esc fecha só quando a pessoa abriu as preferências de novo; na primeira visita é preciso escolher.
  if (event.key === 'Escape' && document.getElementById('cookie-banner') && cookieConsent()) closeCookieBanner();
});

function startCookieConsent() {
  if (!cookieConsent()) openCookieBanner(false);
}

// Espera o resto da página carregar (o link da Política de Cookies depende de main.js).
if (document.readyState === 'complete') startCookieConsent();
else document.addEventListener('DOMContentLoaded', startCookieConsent);
