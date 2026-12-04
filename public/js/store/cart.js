// Loja: carrinho, personalização de produtos e cálculo de frete.
// Os arquivos de public/js/store/ são scripts comuns carregados em ordem pelo HTML e compartilham o escopo global.

function updateCartCount() {
  const count = cart.reduce((sum, item) => sum + item.quantity, 0);
  $('#cart-count').textContent = count;
}
function addToCart(id) {
  const product = storeData.products.find((item) => item.id === id);
  if (!product) return;
  const options = Array.isArray(product.custom_options)
    ? product.custom_options.filter((option) => option && option.name)
    : [];
  if (options.length) {
    showCustomization(product, options);
    return;
  }
  putInCart(id, {});
}
function putInCart(id, customizations) {
  const product = storeData.products.find((item) => item.id === id);
  if (!product) return;
  const same = (line) =>
    line.id === id && JSON.stringify(line.customizations || {}) === JSON.stringify(customizations || {});
  const existing = cart.find(same);
  const totalForProduct = cart.filter((line) => line.id === id).reduce((sum, line) => sum + line.quantity, 0);
  const limit = product.made_to_order ? 50 : Number(product.stock);
  if (totalForProduct >= limit) {
    alert('A quantidade disponível para este produto foi atingida.');
    return;
  }
  if (existing) existing.quantity++;
  else cart.push({ id, quantity: 1, customizations });
  saveCart();
  openCart();
  renderCart();
}
function showCustomization(product, options) {
  const modal = $('#site-modal');
  const controls = options
    .map((option, index) => {
      const name = String(option.name || `Opção ${index + 1}`);
      const required = option.required !== false;
      const id = `custom-${index}`;
      let control;
      if (option.type === 'select' && Array.isArray(option.options))
        control = `<select class="field-control" name="${escapeHtml(name)}" ${required ? 'required' : ''}><option value="">Escolha uma opção</option>${option.options.map((item) => `<option value="${escapeHtml(item)}">${escapeHtml(item)}</option>`).join('')}</select>`;
      else if (option.type === 'textarea')
        control = `<textarea class="field-control textarea" name="${escapeHtml(name)}" maxlength="1000" ${required ? 'required' : ''} placeholder="Sua personalização"></textarea>`;
      else
        control = `<input class="field-control" name="${escapeHtml(name)}" maxlength="250" ${required ? 'required' : ''} placeholder="Informe ${escapeHtml(name.toLocaleLowerCase('pt-BR'))}">`;
      return `<div class="field-group"><label for="${id}">${escapeHtml(name)}${required ? ' *' : ''}</label>${control}</div>`;
    })
    .join('');
  modal.innerHTML = `<article class="site-modal-card"><button class="site-modal-close" type="button" data-close-site-modal aria-label="Fechar">×</button><span class="section-kicker">FEITO DO SEU JEITO</span><h2>${escapeHtml(product.title)}</h2><p>Escolha as opções de personalização para este produto.</p><form id="custom-product-form" data-product="${escapeHtml(product.id)}" class="checkout-form">${controls}<button class="store-button full">Adicionar à sacola · ${money(product.price)}</button></form></article>`;
  modal.classList.add('open');
  modal.setAttribute('aria-hidden', 'false');
}
function cartTotal() {
  return cart.reduce((sum, line) => {
    const product = storeData.products.find((item) => item.id === line.id);
    return sum + (product ? Number(product.price) * line.quantity : 0);
  }, 0);
}
function refreshCheckoutTotals(freightStatus = 'Informe o CEP') {
  const subtotal = $('#checkout-subtotal'),
    freight = $('#shipping-fee'),
    total = $('#checkout-total');
  if (subtotal) subtotal.textContent = money(cartTotal());
  if (freight) freight.textContent = checkoutShippingTotal === null ? freightStatus : money(checkoutShippingTotal);
  if (total) total.textContent = checkoutShippingTotal === null ? '—' : money(cartTotal() + checkoutShippingTotal);
  updatePaymentNote();
}
function pickupShippingMethod(value) {
  const method = normalizedMethod(value);
  return ['retirada', 'retirar', 'buscar na loja', 'busca na loja', 'pickup'].some((prefix) =>
    method.startsWith(prefix),
  );
}
async function updateShippingQuote() {
  clearTimeout(shippingQuoteTimer);
  shippingQuoteTimer = null;
  shippingQuoteController?.abort();
  const form = $('#checkout-form');
  if (!form) return;
  const requestId = ++shippingQuoteRequest,
    method = $('[name="shippingMethod"]', form)?.value || '',
    zipInput = $('[name="zip"]', form),
    status = $('#shipping-status'),
    retry = $('#shipping-retry'),
    button = $('button[type="submit"]', form),
    pickup = pickupShippingMethod(method),
    zip = String(zipInput?.value || '').replace(/\D/g, '');
  if (zipInput) zipInput.required = !pickup;
  checkoutShippingTotal = null;
  checkoutShippingDistance = null;
  refreshCheckoutTotals(pickup || zip.length === 8 ? 'Calculando…' : 'Informe o CEP');
  if (retry) retry.hidden = true;
  if (button) {
    button.disabled = true;
    button.textContent = 'Calculando frete…';
  }
  if (!pickup && zip.length !== 8) {
    if (status) status.textContent = 'Digite o CEP de destino para calcular o frete.';
    if (button) button.textContent = 'Confirmar pedido →';
    return;
  }
  if (status) status.textContent = 'Calculando frete…';
  const controller = new AbortController();
  shippingQuoteController = controller;
  // Origem e destino podem exigir consultas de reserva e busca de coordenadas.
  const timeout = setTimeout(() => controller.abort(), 24000);
  try {
    const response = await fetch('/api/v1/public/shipping-quote', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal: controller.signal,
      body: JSON.stringify({ address: { zip }, shippingMethod: method }),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.error || data.detail || 'Não foi possível calcular o frete.');
    if (requestId !== shippingQuoteRequest) return;
    const fee = Number(data.shipping_total);
    if (!Number.isFinite(fee) || fee < 0) throw new Error('A cotação retornou um valor de frete inválido.');
    checkoutShippingTotal = fee;
    checkoutShippingDistance = data.distance_km;
    if (data.city) {
      $('[name="city"]', form).value = data.city;
      $('[name="state"]', form).value = data.state || '';
    }
    if (status)
      status.textContent =
        data.distance_km === null
          ? `${data.message} Frete: ${money(checkoutShippingTotal)}.`
          : `${data.message} Distância aproximada: ${Number(data.distance_km).toLocaleString('pt-BR')} km. Frete: ${money(checkoutShippingTotal)}.`;
    refreshCheckoutTotals();
    if (button) {
      button.disabled = checkoutPaymentBlocked();
      button.innerHTML = 'Confirmar pedido <span>→</span>';
    }
  } catch (error) {
    if (requestId !== shippingQuoteRequest) return;
    if (status)
      status.textContent =
        error.name === 'AbortError'
          ? 'A cotação do frete demorou. Verifique sua conexão e tente calcular novamente.'
          : error.message || 'Não foi possível calcular o frete.';
    if (retry) retry.hidden = false;
    if (button) {
      button.disabled = true;
      button.innerHTML = 'Confirmar pedido <span>→</span>';
    }
    refreshCheckoutTotals('Indisponível');
  } finally {
    clearTimeout(timeout);
    if (shippingQuoteController === controller) shippingQuoteController = null;
  }
}
function scheduleShippingQuote(event) {
  clearTimeout(shippingQuoteTimer);
  shippingQuoteController?.abort();
  shippingQuoteRequest++;
  checkoutShippingTotal = null;
  checkoutShippingDistance = null;
  const complete = event.target.value.replace(/\D/g, '').length === 8;
  refreshCheckoutTotals(complete ? 'Calculando…' : 'Informe o CEP');
  const form = $('#checkout-form'),
    button = $('button[type="submit"]', form),
    status = $('#shipping-status'),
    retry = $('#shipping-retry');
  if (button) {
    button.disabled = true;
    button.textContent = 'Calculando frete…';
  }
  if (status) status.textContent = complete ? 'Calculando frete…' : 'Aguardando o CEP completo para calcular o frete…';
  if (retry) retry.hidden = true;
  shippingQuoteTimer = setTimeout(updateShippingQuote, 450);
}
function renderCart() {
  cart = cart.filter((line) => storeData.products.some((product) => product.id === line.id));
  saveCart();
  const content = $('#cart-content');
  if (!cart.length) {
    content.innerHTML =
      '<div class="cart-empty"><i>✿</i><h3>Sua sacola está esperando.</h3><p>Explore a vitrine e escolha algo feito para encantar.</p><button class="store-button" data-close-cart>Continuar explorando</button></div>';
    return;
  }
  const lines = cart
    .map((line) => {
      const product = storeData.products.find((item) => item.id === line.id);
      const image = imageFrom(product);
      const custom = Object.entries(line.customizations || {})
        .map(([key, value]) => `${key}: ${value}`)
        .join(' · ');
      return `<div class="cart-item"><img class="cart-thumb" src="${escapeHtml(image || 'data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 80 80%22%3E%3Crect width=%2280%22 height=%2280%22 rx=%2214%22 fill=%22%23f2edf8%22/%3E%3Ctext x=%2238%22 y=%2254%22 text-anchor=%22middle%22 font-size=%2240%22 fill=%22%23b8a6e1%22%3E%E2%9C%BF%3C/text%3E%3C/svg%3E')}" alt=""><div><b>${escapeHtml(product.title)}</b><small>${money(product.price)}</small>${custom ? `<small>${escapeHtml(custom)}</small>` : ''}<div class="quantity-control"><button data-qty="-1" data-id="${escapeHtml(line.id)}" data-custom="${escapeHtml(JSON.stringify(line.customizations || {}))}">−</button><span>${line.quantity}</span><button data-qty="1" data-id="${escapeHtml(line.id)}" data-custom="${escapeHtml(JSON.stringify(line.customizations || {}))}">+</button></div></div><button class="close-cart" data-remove="${escapeHtml(line.id)}" data-custom="${escapeHtml(JSON.stringify(line.customizations || {}))}" title="Remover">×</button></div>`;
    })
    .join('');
  content.innerHTML = `${lines}<div class="cart-total"><span>Subtotal</span><span>${money(cartTotal())}</span></div><p class="cart-note">Escolha o pagamento e a entrega ao finalizar o pedido. Nossa equipe confirmará os detalhes.</p><button class="store-button cart-checkout" data-checkout>Continuar para identificação <span>→</span></button>`;
}
function openCart() {
  $('#cart-layer').classList.add('open');
  $('#cart-layer').setAttribute('aria-hidden', 'false');
}
function closeCart() {
  $('#cart-layer').classList.remove('open');
  $('#cart-layer').setAttribute('aria-hidden', 'true');
}
