// Loja: finalização do pedido, formas de pagamento e Pix.
// Os arquivos de public/js/store/ são scripts comuns carregados em ordem pelo HTML e compartilham o escopo global.

function renderCheckout() {
  if (customerAccount) {
    renderCheckoutForm();
    return;
  }
  checkoutPending = true;
  openCustomerAccount('login');
}
function renderCheckoutForm() {
  const content = $('#cart-content');
  const methodName = (value) =>
    String(value || '')
      .trim()
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .toLowerCase();
  const options = (value, fallback, excluded = []) => {
    const items = value?.methods;
    const blocked = excluded.map(methodName);
    const labels = Array.isArray(items)
      ? items
          .map((item) => (typeof item === 'string' ? item : item?.name))
          .filter(
            (item) =>
              item &&
              !blocked.some((prefix) => methodName(item) === prefix || methodName(item).startsWith(`${prefix} `)),
          )
      : [];
    return labels.length ? labels : Array.isArray(fallback) ? fallback : [fallback];
  };
  const shipping = options(storeData.settings.shipping, 'A combinar', ['pix', 'cartao', 'dinheiro']),
    configuredPayments = options(
      storeData.settings.payments,
      ['Pix', 'Cartão', 'Dinheiro'],
      ['entrega', 'retirada', 'busca na loja'],
    );
  let payments =
    configuredPayments.length === 1 && configuredPayments[0].trim().toLocaleLowerCase('pt-BR') === 'a combinar'
      ? ['Pix', 'Cartão', 'Dinheiro']
      : configuredPayments;
  checkoutShippingTotal = null;
  checkoutShippingDistance = null;
  content.innerHTML = `<button class="checkout-back" type="button" data-back-cart>← Voltar para a sacola</button><form id="checkout-form" class="checkout-form"><h3>Seus dados</h3><input name="name" required placeholder="Nome completo" value="${escapeHtml(customerAccount.name)}" autocomplete="name"><input name="email" type="email" value="${escapeHtml(customerAccount.email)}" readonly><input name="phone" required placeholder="WhatsApp / telefone" value="${escapeHtml(customerAccount.phone || '')}" autocomplete="tel"><h3>Entrega</h3><input class="full" name="street" required placeholder="Rua / avenida" value="${escapeHtml(customerAccount.address?.street || '')}"><input name="number" placeholder="Número" value="${escapeHtml(customerAccount.address?.number || '')}"><input name="zip" autocomplete="postal-code" inputmode="numeric" maxlength="9" placeholder="CEP" value="${escapeHtml(customerAccount.address?.zip || '')}"><input name="neighborhood" placeholder="Bairro" value="${escapeHtml(customerAccount.address?.neighborhood || '')}"><input name="city" required placeholder="Cidade" value="${escapeHtml(customerAccount.address?.city || '')}"><input name="state" placeholder="UF" value="${escapeHtml(customerAccount.address?.state || '')}"><input class="full" name="complement" placeholder="Complemento (opcional)" value="${escapeHtml(customerAccount.address?.complement || '')}"><select class="full checkout-select" name="shippingMethod" required>${shipping.map((item) => `<option value="${escapeHtml(item)}">${escapeHtml(item)}</option>`).join('')}</select><p id="shipping-status" class="full checkout-note" role="status" aria-live="polite">Digite o CEP para calcular o frete.</p><button id="shipping-retry" class="shipping-retry full" type="button" hidden>Tentar calcular frete novamente</button><div class="checkout-summary full"><div><span>Subtotal</span><strong id="checkout-subtotal">${money(cartTotal())}</strong></div><div><span>Frete</span><strong id="shipping-fee">Informe o CEP</strong></div><div class="checkout-grand-total"><span>Total do pedido</span><strong id="checkout-total">—</strong></div></div><h3>Pagamento</h3><select class="full checkout-select" name="paymentMethod" required><option value="" disabled selected>Selecione a forma de pagamento</option>${payments.map((item) => `<option value="${escapeHtml(item)}">${escapeHtml(item)}</option>`).join('')}</select><div id="payment-note" class="full checkout-note">Após enviar o pedido, os dados para pagamento serão exibidos aqui.</div><button class="store-button full" type="submit" disabled>Confirmar pedido <span>→</span></button><p class="checkout-feedback full" role="status" aria-live="polite" hidden></p></form>`;
  const checkoutForm = $('#checkout-form');
  checkoutForm?.addEventListener('submit', placeOrder);
  $('[name="zip"]', checkoutForm)?.addEventListener('input', scheduleShippingQuote);
  $('[name="zip"]', checkoutForm)?.addEventListener('blur', updateShippingQuote);
  $('[name="shippingMethod"]', checkoutForm)?.addEventListener('change', updateShippingQuote);
  $('#shipping-retry', checkoutForm)?.addEventListener('click', updateShippingQuote);
  $('[name="paymentMethod"]', checkoutForm)?.addEventListener('change', updatePaymentNote);
  updateShippingQuote();
}
function updatePaymentNote() {
  const form = $('#checkout-form');
  if (!form) return;
  const note = $('#payment-note', form),
    method = $('[name="paymentMethod"]', form)?.value || '';
  if (!note) return;
  if (isPixPayment(method)) {
    note.textContent = 'Após confirmar o pedido, aparecerão o QR Code e o código Pix com o valor exato.';
    return;
  }
  note.textContent = method
    ? 'A equipe confirmará os detalhes de pagamento após receber o pedido.'
    : 'Após enviar o pedido, os dados para pagamento serão exibidos aqui.';
}
function pixPaymentMarkup(pix) {
  const rawQr = String(pix?.qr_code || ''),
    qrImage = /^data:image\/(?:png|svg\+xml);base64,[A-Za-z0-9+/=]+$/.test(rawQr) ? rawQr : safeImage(rawQr);
  if (!qrImage || !pix?.payload) return '';
  return `<section class="pix-payment-card" aria-label="Pagamento via Pix"><div class="pix-payment-copy"><span class="eyebrow">PAGAMENTO VIA PIX</span><h4>Escaneie para pagar</h4><p>Confira o valor e o recebedor no aplicativo do seu banco. A equipe confirmará o pagamento manualmente.</p><p class="pix-shop-key"><strong>Chave Pix da loja</strong><br>${escapeHtml(pix.pix_key || '')}</p><details class="pix-paste-details"><summary>Copiar código Pix</summary><p>${escapeHtml(pix.payload)}</p><button type="button" class="pix-copy-button" data-copy-pix="${escapeHtml(pix.payload)}">Copiar código</button></details></div><img class="pix-qr-code" src="${escapeHtml(qrImage)}" alt="QR Code Pix da loja para este pedido"></section><p class="pix-pending-note">O pedido já foi enviado à loja. A equipe confirmará o pagamento pelo painel.</p>`;
}
async function copyPixValue(button) {
  const value = button.dataset.copyPix || '',
    original = button.textContent;
  try {
    if (navigator.clipboard?.writeText) await navigator.clipboard.writeText(value);
    else {
      const field = document.createElement('textarea');
      field.value = value;
      field.setAttribute('readonly', '');
      field.style.position = 'fixed';
      field.style.opacity = '0';
      document.body.append(field);
      field.select();
      const copied = document.execCommand('copy');
      field.remove();
      if (!copied) throw new Error('copy failed');
    }
    button.textContent = 'Copiado';
    setTimeout(() => {
      if (button.isConnected) button.textContent = original;
    }, 1600);
  } catch {
    button.textContent = 'Não foi possível copiar';
    setTimeout(() => {
      if (button.isConnected) button.textContent = original;
    }, 2200);
  }
}
async function placeOrder(event) {
  event.preventDefault();
  const form = event.currentTarget,
    button = $('button[type="submit"]', form),
    feedback = $('.checkout-feedback', form),
    body = Object.fromEntries(new FormData(form));
  const items = cart.map((line) => ({
    id: line.id,
    quantity: line.quantity,
    customizations: line.customizations || {},
  }));
  if (checkoutShippingTotal === null) {
    feedback.textContent = 'Calcule o frete antes de confirmar o pedido.';
    feedback.classList.add('error');
    feedback.hidden = false;
    return;
  }
  feedback.hidden = true;
  feedback.classList.remove('error');
  button.disabled = true;
  button.textContent = 'Enviando pedido…';
  const controller = new AbortController(),
    timeout = setTimeout(() => controller.abort(), 30000);
  try {
    const result = await fetch('/api/v1/public/orders', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': customerCsrfToken },
      signal: controller.signal,
      body: JSON.stringify({
        customer: {
          name: body.name,
          email: body.email,
          phone: body.phone,
          address: {
            street: body.street,
            number: body.number,
            zip: body.zip,
            neighborhood: body.neighborhood,
            city: body.city,
            state: body.state,
            complement: body.complement,
          },
        },
        shippingMethod: body.shippingMethod || 'A combinar',
        paymentMethod: body.paymentMethod,
        items,
      }),
    });
    const data = await result.json().catch(() => ({}));
    if (!result.ok) throw new Error(data.error || data.detail || 'Não foi possível enviar seu pedido.');
    cart = [];
    customerOrders = null;
    customerOrdersError = '';
    saveCart();
    const pixOrder = isPixPayment(body.paymentMethod);
    const stateMessage = pixOrder
      ? 'Faça o pagamento pelo QR Code ou pelo código Pix abaixo. A loja confirmará o recebimento manualmente.'
      : 'Seu pedido foi registrado e enviado à loja.';
    $('#cart-content').innerHTML =
      `<div class="checkout-success"><span class="success-mark">✓</span><span class="eyebrow">${pixOrder ? 'PAGAMENTO VIA PIX' : 'PEDIDO REGISTRADO'}</span><h3>${pixOrder ? 'Pague com Pix' : 'Pedido registrado'}</h3><p>${escapeHtml(stateMessage)}</p><p><strong>${escapeHtml(data.order_number)}</strong><br>Subtotal: ${money(data.subtotal)}<br>Frete: ${money(data.shipping_total)}<br>Total: ${money(data.total)}<br>Pagamento: ${escapeHtml(body.paymentMethod)}</p>${pixOrder ? pixPaymentMarkup(data.pix) : ''}<button class="store-button" data-close-cart>Continuar na loja</button></div>`;
  } catch (error) {
    feedback.textContent =
      error.name === 'AbortError'
        ? 'A confirmação demorou mais que o esperado. Confira em Pedidos se o pedido foi registrado antes de tentar novamente.'
        : error.message || 'Não foi possível enviar seu pedido. Confira sua conexão e tente novamente.';
    feedback.classList.add('error');
    feedback.hidden = false;
    button.disabled = false;
    button.innerHTML = 'Confirmar pedido <span>→</span>';
  } finally {
    clearTimeout(timeout);
  }
}
