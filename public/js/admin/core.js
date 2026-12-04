// Painel: utilitários (escape de HTML, datas, dinheiro, avisos), chamada à API, login e navegação entre seções.
// Os arquivos de public/js/admin/ são scripts comuns carregados em ordem pelo HTML e compartilham o escopo global.

function esc(value) {
  return String(value ?? '').replace(
    /[&<>"']/g,
    (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char],
  );
}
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
function formatMoney(value) {
  return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(Number(value || 0));
}
function formatDate(value, time = false) {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '—';
  return new Intl.DateTimeFormat(
    'pt-BR',
    time ? { dateStyle: 'short', timeStyle: 'short' } : { dateStyle: 'short' },
  ).format(date);
}
function toast(message, type = 'success') {
  const node = document.createElement('div');
  node.className = `toast ${type}`;
  node.textContent = message;
  $('#toast-root').append(node);
  setTimeout(() => node.remove(), 3400);
}
async function api(url, options = {}) {
  const method = (options.method || 'GET').toUpperCase();
  const headers = new Headers(options.headers || {});
  if (options.body && !(options.body instanceof FormData)) headers.set('Content-Type', 'application/json');
  if (session.csrf && !['GET', 'HEAD'].includes(method)) headers.set('x-csrf-token', session.csrf);
  const response = await fetch(url, { ...options, method, headers, credentials: 'same-origin' });
  const data = response.status === 204 ? null : await response.json().catch(() => ({}));
  if (!response.ok) {
    if (response.status === 401 && session.admin) showLogin();
    throw new Error(data?.error || data?.detail || 'Não foi possível concluir a solicitação.');
  }
  return data;
}
function showLogin() {
  session = { admin: null, csrf: '' };
  $('#admin-app').classList.add('hidden');
  $('#admin-app').hidden = true;
  $('#auth-screen').classList.remove('hidden');
  $('#auth-screen').hidden = false;
}
function showApp(admin) {
  session.admin = admin;
  $('#auth-screen').classList.add('hidden');
  $('#auth-screen').hidden = true;
  $('#admin-app').classList.remove('hidden');
  $('#admin-app').hidden = false;
  $('#user-name').textContent = admin.name;
  $('#user-role').textContent = roleLabels[admin.role] || 'Equipe';
  $('#avatar').textContent = (admin.name || 'C').trim().charAt(0).toUpperCase();
  $$('[data-cap]').forEach((button) => {
    button.classList.toggle('hidden', !can(button.dataset.cap));
  });
  $('#main-content').innerHTML = '<div class="loading-state"><span class="spinner"></span>Carregando painel…</div>';
  navigate('dashboard');
}
function can(capability) {
  const role = session.admin?.role;
  return (
    role === 'principal' ||
    (role === 'conteudo' && ['dashboard', 'news', 'banners', 'pages', 'policies', 'about'].includes(capability)) ||
    (role === 'vendas' &&
      ['dashboard', 'products', 'categories', 'orders', 'quote_requests', 'customers', 'reviews'].includes(capability))
  );
}
function labelPage(page) {
  return (
    {
      dashboard: 'Dashboard',
      settings: 'Configurações da loja',
      about: 'Sobre Nós',
      admins: 'Administradores',
      audit: 'Histórico de atividades',
      trash: 'Lixeira',
    }[page] ||
    sectionInfo[page]?.[0] ||
    page
  );
}
async function navigate(page) {
  if (page !== 'dashboard' && !['settings', 'about', 'admins', 'audit', 'trash'].includes(page) && !configs[page])
    return;
  const nav = $(`.nav-item[data-page="${CSS.escape(page)}"]`);
  if (nav?.dataset.cap && !can(nav.dataset.cap)) {
    toast('Seu perfil não tem acesso a esta área.', 'error');
    return;
  }
  $$('.nav-item').forEach((item) => {
    item.classList.toggle('active', item.dataset.page === page);
    if (item.dataset.page === page) item.setAttribute('aria-current', 'page');
    else item.removeAttribute('aria-current');
  });
  $('#page-crumb').textContent = labelPage(page);
  $('#sidebar').classList.remove('open');
  $('#mobile-scrim').classList.remove('show');
  if (page === 'dashboard') return renderDashboard();
  if (page === 'settings') return renderSettings();
  if (page === 'about') return renderAbout();
  if (page === 'admins') return renderAdmins();
  if (page === 'audit') return renderAudit();
  if (page === 'trash') return renderTrash();
  renderResource(page);
}
function head(title, description, action = '') {
  return `<div class="page-head"><div><span class="eyebrow">CRIATTIVA.SB · PAINEL</span><h1>${esc(title)}</h1><p>${esc(description)}</p></div>${action ? `<div class="page-head-actions">${action}</div>` : ''}</div>`;
}
function button(text, attrs = '', cls = 'button button-primary') {
  return `<button class="${cls}" ${attrs}>${text}</button>`;
}
