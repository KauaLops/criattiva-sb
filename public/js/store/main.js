// Loja: orçamento, políticas, eventos da página e início da loja. Carregado por último.
// Os arquivos de public/js/store/ são scripts comuns carregados em ordem pelo HTML e compartilham o escopo global.

async function submitQuote(event) {
  event.preventDefault();
  const form = event.currentTarget,
    button = $('button[type="submit"]', form),
    feedback = $('.quote-feedback', form),
    controller = new AbortController(),
    timeout = setTimeout(() => controller.abort(), 20000);
  feedback.hidden = true;
  feedback.classList.remove('error');
  button.disabled = true;
  button.textContent = 'Enviando solicitação…';
  try {
    const data = Object.fromEntries(new FormData(form));
    const response = await fetch('/api/v1/public/quotes', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
      signal: controller.signal,
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(result.error || result.detail || 'Não foi possível enviar a solicitação.');
    form.reset();
    feedback.textContent = result.message || 'Recebemos sua solicitação. Nossa equipe entrará em contato.';
    feedback.hidden = false;
  } catch (error) {
    feedback.textContent =
      error.name === 'AbortError'
        ? 'A solicitação demorou mais que o esperado. Verifique sua conexão e tente novamente.'
        : error.message || 'Não foi possível enviar a solicitação.';
    feedback.classList.add('error');
    feedback.hidden = false;
  } finally {
    clearTimeout(timeout);
    button.disabled = false;
    button.innerHTML = 'Solicitar orçamento <span>→</span>';
  }
}
async function showPolicy(key) {
  try {
    const rows = await fetch('/api/v1/public/policies').then((r) => r.json());
    const policy = rows.find((item) => item.policy_key === key);
    if (!policy) return;
    const modal = $('#site-modal');
    modal.innerHTML = `<article class="site-modal-card"><button class="site-modal-close" type="button" data-close-site-modal aria-label="Fechar">×</button><span class="section-kicker">ATUALIZADO EM ${escapeHtml(date(policy.updated_at))}</span><h2>${escapeHtml(policy.title)}</h2><p>${escapeHtml(policy.content)}</p></article>`;
    modal.classList.add('open');
    modal.setAttribute('aria-hidden', 'false');
  } catch {}
}
async function boot() {
  loadCart();
  updateCartCount();
  await loadCustomerSession();
  try {
    const response = await fetch('/api/v1/public/home');
    if (!response.ok) throw new Error('A loja não está disponível no momento.');
    storeData = await response.json();
    const productSlug = currentProductSlug();
    const maintenance = storeData.settings?.maintenance?.enabled;
    if (productSlug && !maintenance) await renderProductPage(productSlug);
    else if (isAboutPage() && !maintenance) await renderAboutPage();
    else renderHome();
  } catch (error) {
    $('#store-main').innerHTML =
      `<div class="maintenance"><div><h1>Estamos ajustando a vitrine.</h1><p>${escapeHtml(error.message)}</p><a class="store-button" href="/">Tentar novamente</a></div></div>`;
  }
}
document.addEventListener('click', (event) => {
  if (event.target.closest('#customer-account-trigger')) {
    openCustomerAccount();
    return;
  }
  if (event.target.closest('[data-close-account]')) {
    closeCustomerAccount();
    return;
  }
  const authMode = event.target.closest('[data-auth-mode]');
  if (authMode) {
    const nextMode = authMode.dataset.authMode;
    if (nextMode === 'recovery') verificationEmail = $('#customer-auth-form [name="email"]')?.value?.trim() || '';
    else if (nextMode === 'login' || nextMode === 'register') verificationEmail = '';
    customerAuthMode = nextMode;
    renderCustomerAuth();
    return;
  }
  const accountViewButton = event.target.closest('[data-account-view]');
  if (accountViewButton) {
    accountView = accountViewButton.dataset.accountView;
    renderCustomerAuth();
    if (accountView === 'orders' && (customerOrders === null || customerOrdersError)) loadCustomerOrders();
    return;
  }
  if (event.target.closest('[data-retry-orders]')) {
    customerOrders = null;
    loadCustomerOrders();
    return;
  }
  const passwordToggle = event.target.closest('[data-toggle-password]');
  if (passwordToggle) {
    const input = $('#customer-password-input');
    if (input) {
      input.type = input.type === 'password' ? 'text' : 'password';
      passwordToggle.setAttribute('aria-label', input.type === 'password' ? 'Mostrar senha' : 'Ocultar senha');
    }
    return;
  }
  if (event.target.closest('[data-cart-from-account]')) {
    closeCustomerAccount();
    openCart();
    renderCart();
    return;
  }
  if (event.target.closest('[data-customer-logout]')) {
    logoutCustomer();
    return;
  }
  const copyPix = event.target.closest('[data-copy-pix]');
  if (copyPix) {
    copyPixValue(copyPix);
    return;
  }
  const add = event.target.closest('[data-add]');
  if (add) {
    addToCart(add.dataset.add);
    return;
  }
  const category = event.target.closest('[data-category]');
  if (category) {
    categoryFilter = category.dataset.category;
    $$('.filter-chip').forEach((item) => item.classList.toggle('selected', item === category));
    $('#product-grid').innerHTML = renderProducts();
    return;
  }
  const heroStep = event.target.closest('[data-hero-step]');
  if (heroStep && homeBanners.length > 1) {
    heroIndex = (heroIndex + Number(heroStep.dataset.heroStep) + homeBanners.length) % homeBanners.length;
    updateHero();
    return;
  }
  const close = event.target.closest('[data-close-cart]');
  if (close) {
    closeCart();
    return;
  }
  const qty = event.target.closest('[data-qty]');
  if (qty) {
    let custom = {};
    try {
      custom = JSON.parse(qty.dataset.custom || '{}');
    } catch {}
    const line = cart.find(
      (item) => item.id === qty.dataset.id && JSON.stringify(item.customizations || {}) === JSON.stringify(custom),
    );
    if (line) {
      const product = storeData.products.find((item) => item.id === line.id);
      const total = cart.filter((item) => item.id === line.id).reduce((sum, item) => sum + item.quantity, 0);
      if (Number(qty.dataset.qty) > 0 && total >= (product.made_to_order ? 50 : Number(product.stock))) {
        alert('A quantidade disponível para este produto foi atingida.');
        return;
      }
      line.quantity += Number(qty.dataset.qty);
      if (line.quantity < 1) cart = cart.filter((item) => item !== line);
      saveCart();
      renderCart();
    }
    return;
  }
  const remove = event.target.closest('[data-remove]');
  if (remove) {
    let custom = {};
    try {
      custom = JSON.parse(remove.dataset.custom || '{}');
    } catch {}
    cart = cart.filter(
      (item) =>
        !(item.id === remove.dataset.remove && JSON.stringify(item.customizations || {}) === JSON.stringify(custom)),
    );
    saveCart();
    renderCart();
    return;
  }
  if (event.target.closest('[data-checkout]')) {
    renderCheckout();
    return;
  }
  if (event.target.closest('[data-back-cart]')) {
    renderCart();
    return;
  }
  const policy = event.target.closest('[data-policy]');
  if (policy) {
    showPolicy(policy.dataset.policy);
    return;
  }
  if (event.target.closest('[data-close-site-modal]') || event.target.id === 'site-modal') {
    const modal = $('#site-modal');
    modal.classList.remove('open');
    modal.setAttribute('aria-hidden', 'true');
    return;
  }
  if (event.target.closest('#cart-trigger')) {
    openCart();
    renderCart();
    return;
  }
  if (event.target.closest('#mobile-nav-toggle')) {
    $('#main-nav').classList.toggle('open');
    return;
  }
});
document.addEventListener('submit', (event) => {
  if (event.target.id === 'customer-auth-form') {
    submitCustomerAuth(event);
    return;
  }
  if (event.target.id === 'custom-product-form') {
    event.preventDefault();
    const body = Object.fromEntries(new FormData(event.target));
    putInCart(event.target.dataset.product, body);
    $('#site-modal').classList.remove('open');
    $('#site-modal').setAttribute('aria-hidden', 'true');
  }
});
document.addEventListener('keydown', (event) => {
  if (event.key !== 'Escape') return;
  if ($('#account-modal')?.classList.contains('open')) closeCustomerAccount();
  const siteModal = $('#site-modal');
  if (siteModal?.classList.contains('open')) {
    siteModal.classList.remove('open');
    siteModal.setAttribute('aria-hidden', 'true');
  }
});
document.addEventListener(
  'error',
  (event) => {
    const image = event.target;
    if (image instanceof HTMLImageElement && image.matches('.news-card-image'))
      image.replaceWith(document.createTextNode('✳'));
  },
  true,
);
boot();
