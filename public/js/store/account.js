// Loja: conta do cliente (entrar, criar conta, código por e-mail, Google, pedidos e perfil).
// Os arquivos de public/js/store/ são scripts comuns carregados em ordem pelo HTML e compartilham o escopo global.

async function loadCustomerSession() {
  try {
    const response = await fetch('/api/v1/store/auth/me');
    if (response.ok) {
      const data = await response.json();
      customerAccount = data.account;
      customerCsrfToken = data.csrfToken;
      updateCustomerAccountButton();
    }
  } catch {}
}
function googleAvatarUrl(value) {
  const url = safeImage(value);
  if (!url) return '';
  try {
    return new URL(url).hostname.toLowerCase().endsWith('googleusercontent.com') ? url : '';
  } catch {
    return '';
  }
}
function customerAvatarMarkup(size = '') {
  const photo = googleAvatarUrl(customerAccount?.avatar_url),
    initials = String(customerAccount?.name || 'C')
      .trim()
      .split(/\s+/)
      .slice(0, 2)
      .map((part) => part[0] || '')
      .join('')
      .toUpperCase();
  return `<span class="customer-avatar ${size}">${photo ? `<img src="${escapeHtml(photo)}" alt="Foto de ${escapeHtml(customerAccount?.name || 'cliente')}" referrerpolicy="no-referrer">` : `<span class="customer-avatar-initials">${escapeHtml(initials || 'C')}</span>`}</span>`;
}
function updateCustomerAccountButton() {
  const button = $('#customer-account-trigger');
  if (!button) return;
  if (customerAccount) {
    button.classList.add('has-customer');
    button.innerHTML = customerAvatarMarkup();
    button.title = `Conta de ${customerAccount.name}`;
    button.setAttribute('aria-label', `Conta de ${customerAccount.name}`);
  } else {
    button.classList.remove('has-customer');
    button.textContent = 'Login';
    button.title = 'Entrar na sua conta';
    button.setAttribute('aria-label', 'Login');
  }
}
function openCustomerAccount(mode = customerAccount ? 'profile' : 'login') {
  customerAuthMode = mode;
  accountView = 'profile';
  renderCustomerAuth();
  const modal = $('#account-modal');
  modal.classList.add('open');
  modal.setAttribute('aria-hidden', 'false');
  document.body.classList.add('account-modal-open');
  setTimeout(() => $('#account-modal-content input:not([readonly])')?.focus(), 30);
}
function closeCustomerAccount(keepCheckout = false) {
  const modal = $('#account-modal');
  modal.classList.remove('open');
  modal.setAttribute('aria-hidden', 'true');
  document.body.classList.remove('account-modal-open');
  $('.account-dialog')?.classList.remove('account-dialog-profile');
  if (!keepCheckout) {
    checkoutPending = false;
    reviewFormPending = false;
    productReviewPending = false;
  }
  $('#customer-account-trigger')?.focus();
}
function customerAuthMarkup(message = '') {
  const mode = customerAuthMode,
    verify = mode === 'verify',
    register = mode === 'register',
    recovery = mode === 'recovery',
    reset = mode === 'reset',
    login = mode === 'login';
  const title = verify
    ? 'Confirme seu e-mail'
    : recovery
      ? 'Recuperar senha'
      : reset
        ? 'Redefina sua senha'
        : register
          ? 'Crie sua conta'
          : 'Bem-vindo(a) à Criattiva';
  const intro = verify
    ? `Enviamos um código para ${escapeHtml(verificationEmail)}.`
    : recovery
      ? 'Informe seu e-mail para receber um código de recuperação.'
      : reset
        ? `Digite o código enviado para ${escapeHtml(verificationEmail)} e escolha uma nova senha.`
        : register
          ? 'Crie sua conta para acompanhar pedidos e comprar na Criattiva.'
          : 'Entre para concluir suas compras e acompanhar seus pedidos.';
  const nameField = register
    ? '<label class="account-field"><span>Nome</span><input name="name" required maxlength="160" autocomplete="name" placeholder="Seu nome completo"></label>'
    : '';
  const emailField =
    verify || reset
      ? `<label class="account-field"><span>E-mail</span><input name="email" type="email" value="${escapeHtml(verificationEmail)}" readonly></label>`
      : `<label class="account-field"><span>E-mail</span><input name="email" type="email" required maxlength="254" autocomplete="email" placeholder="Email" value="${mode === 'recovery' ? escapeHtml(verificationEmail) : ''}"></label>`;
  const passwordField =
    login || register || reset
      ? `<label class="account-field"><span>${register ? 'Crie uma senha' : 'Senha'}</span><div class="account-password-field"><input id="customer-password-input" name="password" type="password" required minlength="12" maxlength="72" autocomplete="${register || reset ? 'new-password' : 'current-password'}" placeholder="${register ? 'Mínimo de 12 caracteres' : 'Senha'}"><button type="button" data-toggle-password aria-label="Mostrar senha"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/></svg></button></div></label>`
      : '';
  const codeField =
    verify || reset
      ? '<label class="account-field"><span>Código de confirmação</span><input name="code" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" required autocomplete="one-time-code" placeholder="6 números"></label>'
      : '';
  const submitText = verify
    ? 'Confirmar e continuar'
    : recovery
      ? 'Enviar código'
      : reset
        ? 'Redefinir senha'
        : register
          ? 'Criar conta'
          : 'Entrar';
  const switching = login
    ? '<p class="account-switch-copy">Ainda não tem conta? <button type="button" data-auth-mode="register">Criar conta</button></p>'
    : register
      ? '<p class="account-switch-copy">Já tem uma conta? <button type="button" data-auth-mode="login">Entrar</button></p>'
      : `<p class="account-switch-copy"><button type="button" data-auth-mode="login">Voltar ao Login</button></p>`;
  const google =
    login || register
      ? '<div class="account-divider"><span>ou</span></div><div id="google-signin" class="google-signin"></div><p class="customer-auth-feedback" id="google-auth-feedback" role="status" aria-live="polite"></p>'
      : '';
  return `<div class="account-modal-layout"><div class="account-modal-main"><div class="account-modal-brand"><img src="/assets/criattiva-logo-horizontal.png" alt="Criattiva Gráfica &amp; Personalizados"><span>GRÁFICA &amp; PERSONALIZADOS</span></div><span class="eyebrow">SUA CONTA CRIATTIVA</span><h2 id="account-modal-title">${title}</h2><p class="account-modal-intro">${intro}</p><form id="customer-auth-form" data-mode="${mode}" class="customer-auth-form">${nameField}${emailField}${codeField}${passwordField}${login ? '<button class="account-forgot" type="button" data-auth-mode="recovery">Esqueceu sua senha?</button>' : ''}<button class="account-submit" type="submit">${submitText}</button><p class="customer-auth-feedback" id="customer-auth-feedback" role="status" aria-live="polite">${escapeHtml(message)}</p></form>${google}${switching}<p class="account-terms">Ao continuar, você concorda com os termos e a política de privacidade da Criattiva.</p></div><aside class="account-modal-aside"><div class="account-aside-decoration account-aside-decoration-one"></div><div class="account-aside-decoration account-aside-decoration-two"></div><div class="account-aside-content"><div class="account-aside-mark">C<span>✦</span></div><span class="eyebrow">CRIATIVIDADE EM CADA DETALHE</span><h3>Uma loja feita para suas ideias.</h3><p>Entre para acompanhar seus pedidos e descobrir produtos personalizados para momentos especiais.</p><div class="account-aside-swatches"><i></i><i></i><i></i></div></div></aside></div>`;
}
function customerSupportMarkup() {
  const company = storeData.settings.company || {},
    raw = String(company.whatsapp || '').trim(),
    digits = raw.replace(/\D/g, ''),
    whatsapp = raw.startsWith('http') ? raw : digits ? `https://wa.me/${digits}` : '',
    href = whatsapp || (company.email ? `mailto:${company.email}` : company.phone ? `tel:${company.phone}` : '');
  if (!href) return '';
  return `<a class="account-help-link" href="${escapeHtml(safeHref(href))}" ${/^https?:\/\//i.test(href) ? 'target="_blank" rel="noopener noreferrer"' : ''}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 11.5a7.5 7.5 0 0 1-11.2 6.5L4 19l1.2-4.2A7.5 7.5 0 1 1 20 11.5Z"/><path d="M9 9.2c.5 2.1 2.1 3.7 4.2 4.2"/></svg>Precisa de ajuda? Fale com a gente</a>`;
}
function customerAccountProfileMarkup() {
  const itemCount = cart.reduce((sum, item) => sum + Number(item.quantity || 0), 0),
    bagCount = itemCount
      ? `<span class="account-cart-badge">${itemCount} ${itemCount === 1 ? 'item' : 'itens'}</span>`
      : '';
  const connection = customerAccount.google_connected
    ? '<span class="account-provider-mark">G</span>Conectado com o Google'
    : '<span class="account-provider-mark account-provider-mark-check">✓</span>Conta Criattiva verificada';
  return `<section class="account-profile"><header class="account-profile-header"><span class="eyebrow">SUA CONTA</span>${customerAvatarMarkup('large')}<h2 id="account-modal-title">Olá, ${escapeHtml(customerAccount.name)}!</h2><p class="account-profile-email">${escapeHtml(customerAccount.email)}</p><span class="account-provider-chip">${connection}</span></header><div class="account-profile-actions"><button class="account-submit" type="button" data-cart-from-account><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 8h14l1 12H4L5 8Z"/><path d="M9 9V7a3 3 0 0 1 6 0v2"/></svg><span>Ver minha sacola</span>${bagCount}</button><button class="account-secondary-action" type="button" data-customer-logout><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M10 4H5v16h5M15 8l4 4-4 4M19 12H9"/></svg>Sair da conta</button></div><nav class="account-menu" aria-label="Opções da conta"><button class="account-menu-row" type="button" data-account-view="orders"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m4 7 8-4 8 4v10l-8 4-8-4V7Z"/><path d="m4 7 8 4 8-4M12 11v10"/></svg><span>Meus pedidos</span><svg class="account-menu-chevron" viewBox="0 0 24 24" aria-hidden="true"><path d="m9 6 6 6-6 6"/></svg></button><button class="account-menu-row" type="button" data-account-view="details"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/></svg><span>Dados pessoais</span><svg class="account-menu-chevron" viewBox="0 0 24 24" aria-hidden="true"><path d="m9 6 6 6-6 6"/></svg></button><button class="account-menu-row" type="button" data-account-view="address"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 10c0 5-8 11-8 11S4 15 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.5"/></svg><span>Endereço de entrega</span><svg class="account-menu-chevron" viewBox="0 0 24 24" aria-hidden="true"><path d="m9 6 6 6-6 6"/></svg></button><button class="account-menu-row" type="button" data-account-view="security"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m12 3 8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6l8-3Z"/><path d="m9 12 2 2 4-4"/></svg><span>Segurança e privacidade</span><svg class="account-menu-chevron" viewBox="0 0 24 24" aria-hidden="true"><path d="m9 6 6 6-6 6"/></svg></button></nav><div class="account-profile-footer">${customerSupportMarkup()}</div></section>`;
}
function customerAccountSubpageMarkup() {
  const title =
    accountView === 'orders'
      ? 'Meus pedidos'
      : accountView === 'details'
        ? 'Dados pessoais'
        : accountView === 'address'
          ? 'Endereço de entrega'
          : 'Segurança e privacidade';
  let body = '';
  if (accountView === 'orders') {
    if (customerOrdersLoading) body = '<div class="account-empty-state">Carregando seus pedidos…</div>';
    else if (customerOrdersError)
      body = `<div class="account-empty-state"><p>${escapeHtml(customerOrdersError)}</p><button class="account-retry" type="button" data-retry-orders>Tentar novamente</button></div>`;
    else if (!customerOrders?.length)
      body =
        '<div class="account-empty-state"><span class="account-empty-icon">✳</span><strong>Seus pedidos aparecerão aqui</strong><p>Quando você fizer uma compra nesta conta, poderá acompanhar o histórico por aqui.</p></div>';
    else
      body = `<div class="account-order-list">${customerOrders
        .map((order) => {
          const status = String(order.status || 'Recebido')
            .replace(/[_-]+/g, ' ')
            .replace(/^./, (letter) => letter.toUpperCase());
          return `<article class="account-order-card"><div class="account-order-heading"><strong>Pedido #${escapeHtml(order.order_number)}</strong><time>${escapeHtml(date(order.created_at))}</time></div><div class="account-order-summary"><span class="account-order-status">${escapeHtml(status)}</span><strong>${money(order.total)}</strong></div></article>`;
        })
        .join('')}</div>`;
  } else if (accountView === 'details') {
    body = `<div class="account-data-list"><div><span>Nome</span><strong>${escapeHtml(customerAccount.name || '—')}</strong></div><div><span>E-mail</span><strong>${escapeHtml(customerAccount.email || '—')}</strong></div><div><span>Telefone</span><strong>${escapeHtml(customerAccount.phone || 'Ainda não informado')}</strong></div></div>`;
  } else if (accountView === 'address') {
    const address = customerAccount.address || {},
      lines = [
        [address.street, address.number].filter(Boolean).join(', '),
        [address.neighborhood, address.city, address.state].filter(Boolean).join(' · '),
        address.zip ? `CEP ${address.zip}` : '',
        address.complement || '',
      ].filter(Boolean);
    body = lines.length
      ? `<div class="account-saved-address">${lines.map((line) => `<p>${escapeHtml(line)}</p>`).join('')}</div>`
      : '<div class="account-empty-state"><span class="account-empty-icon">⌖</span><strong>Nenhum endereço salvo</strong><p>Seu endereço será guardado quando você finalizar um pedido.</p></div>';
  } else {
    body = `<div class="account-security-card"><span class="account-security-check">✓</span><div><strong>E-mail verificado</strong><p>${customerAccount.google_connected ? 'Sua conta está conectada ao Google.' : 'Sua conta Criattiva está protegida pelo e-mail verificado.'}</p></div></div>${customerAccount.google_connected ? '<a class="account-security-link" href="https://myaccount.google.com/security" target="_blank" rel="noopener noreferrer">Gerenciar segurança da conta Google ↗</a>' : ''}`;
  }
  return `<section class="account-profile account-profile-subpage"><button class="account-back-link" type="button" data-account-view="profile"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m15 18-6-6 6-6"/></svg>Minha conta</button><span class="eyebrow">SUA CONTA</span><h2 id="account-modal-title">${title}</h2>${body}</section>`;
}
async function loadCustomerOrders() {
  if (customerOrdersLoading) return;
  customerOrdersLoading = true;
  customerOrdersError = '';
  renderCustomerAuth();
  try {
    const response = await fetch('/api/v1/store/auth/orders');
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.error || 'Não foi possível carregar seus pedidos.');
    customerOrders = Array.isArray(data.orders) ? data.orders : [];
  } catch (error) {
    customerOrdersError = error.message || 'Não foi possível carregar seus pedidos.';
  } finally {
    customerOrdersLoading = false;
    renderCustomerAuth();
  }
}
function renderCustomerAuth(message = '') {
  const content = $('#account-modal-content');
  if (!content) return;
  const profile = customerAuthMode === 'profile' && customerAccount;
  $('.account-dialog')?.classList.toggle('account-dialog-profile', Boolean(profile));
  if (profile) {
    content.innerHTML = accountView === 'profile' ? customerAccountProfileMarkup() : customerAccountSubpageMarkup();
    return;
  }
  content.innerHTML = customerAuthMarkup(message);
  if (customerAuthMode === 'login' || customerAuthMode === 'register') renderGoogleSignIn();
}
async function renderGoogleSignIn() {
  const target = $('#google-signin');
  if (!target) return;
  try {
    if (!googleClientId) {
      const config = await fetch('/api/v1/store/auth/config').then((r) => r.json());
      googleClientId = config.google_client_id || '';
    }
    const currentTarget = $('#google-signin');
    if (!currentTarget) return;
    if (!googleClientId) {
      currentTarget.innerHTML = '<small>O acesso com Google será ativado após configurar o Client ID.</small>';
      return;
    }
    if (!window.google?.accounts?.id) {
      currentTarget.innerHTML = '<small>Carregando acesso com Google…</small>';
      const identityScript = $('script[src*="accounts.google.com/gsi/client"]');
      if (identityScript && !identityScript.dataset.customerAuthListener) {
        identityScript.dataset.customerAuthListener = 'true';
        identityScript.addEventListener(
          'load',
          () => {
            if ($('#google-signin')) renderGoogleSignIn();
          },
          { once: true },
        );
        identityScript.addEventListener(
          'error',
          () => {
            const slot = $('#google-signin');
            if (slot) slot.innerHTML = '<small>Não foi possível carregar o acesso com Google agora.</small>';
          },
          { once: true },
        );
      }
      return;
    }
    window.google.accounts.id.initialize({
      client_id: googleClientId,
      callback: async (result) => {
        const feedback = $('#google-auth-feedback');
        try {
          const response = await fetch('/api/v1/store/auth/google', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ credential: result.credential }),
          });
          const data = await response.json().catch(() => ({}));
          if (!response.ok) throw new Error(data.error || 'Não foi possível entrar com o Google.');
          acceptCustomerSession(data);
        } catch (error) {
          if (feedback) feedback.textContent = error.message;
        }
      },
    });
    window.google.accounts.id.renderButton(currentTarget, {
      theme: 'outline',
      size: 'large',
      shape: 'pill',
      text: 'continue_with',
      locale: 'pt-BR',
      width: Math.max(180, Math.min(320, currentTarget.clientWidth || 320)),
    });
  } catch {
    const currentTarget = $('#google-signin');
    if (currentTarget) currentTarget.innerHTML = '<small>Não foi possível carregar o acesso com Google agora.</small>';
  }
}
function acceptCustomerSession(data) {
  if (customerAccount?.id !== data.account?.id) {
    customerOrders = null;
    customerOrdersError = '';
  }
  customerAccount = data.account;
  customerCsrfToken = data.csrfToken;
  updateCustomerAccountButton();
  const continueCheckout = checkoutPending;
  closeCustomerAccount(true);
  if (continueCheckout) {
    checkoutPending = false;
    renderCheckoutForm();
  }
  if (reviewFormPending && typeof openReviewForm === 'function') {
    reviewFormPending = false;
    openReviewForm();
  }
  if (productReviewPending && typeof openProductReviewForm === 'function') {
    productReviewPending = false;
    openProductReviewForm();
  }
}
async function submitCustomerAuth(event) {
  event.preventDefault();
  // O evento vem do listener em document; currentTarget seria o document, e não o formulário.
  const form = event.target,
    mode = form.dataset.mode,
    feedback = $('#customer-auth-feedback'),
    button = form.querySelector('button[type="submit"]'),
    values = Object.fromEntries(new FormData(form));
  if (feedback) feedback.textContent = '';
  if (button) {
    button.disabled = true;
    button.textContent = 'Aguarde…';
  }
  const endpoint =
    mode === 'register'
      ? '/api/v1/store/auth/register'
      : mode === 'verify'
        ? '/api/v1/store/auth/verify'
        : mode === 'recovery'
          ? '/api/v1/store/auth/password/recovery'
          : mode === 'reset'
            ? '/api/v1/store/auth/password/reset'
            : '/api/v1/store/auth/login';
  try {
    const response = await fetch(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(values),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok)
      throw new Error(data.error || data.detail || 'Não foi possível concluir. Confira os dados e tente novamente.');
    if (mode === 'register' || mode === 'recovery') {
      customerAuthMode = mode === 'register' ? 'verify' : 'reset';
      verificationEmail = data.email || values.email;
      renderCustomerAuth(data.message);
      return;
    }
    if (mode === 'reset') {
      customerAuthMode = 'login';
      verificationEmail = '';
      renderCustomerAuth(data.message);
      return;
    }
    if (mode === 'verify' || mode === 'login') {
      acceptCustomerSession(data);
      return;
    }
  } catch (error) {
    if (feedback) feedback.textContent = error.message;
  } finally {
    if (button && button.isConnected) {
      button.disabled = false;
      button.textContent =
        mode === 'verify'
          ? 'Confirmar e continuar'
          : mode === 'recovery'
            ? 'Enviar código'
            : mode === 'reset'
              ? 'Redefinir senha'
              : mode === 'register'
                ? 'Criar conta'
                : 'Entrar';
    }
  }
}
async function logoutCustomer() {
  try {
    await fetch('/api/v1/store/auth/logout', { method: 'POST', headers: { 'X-CSRF-Token': customerCsrfToken } });
  } catch {}
  customerAccount = null;
  customerCsrfToken = '';
  customerOrders = null;
  customerOrdersError = '';
  checkoutPending = false;
  updateCustomerAccountButton();
  closeCustomerAccount();
}
