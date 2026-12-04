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
  content.innerHTML = `<button class="checkout-back" type="button" data-back-cart>← Voltar para a sacola</button><form id="checkout-form" class="checkout-form"><h3>Seus dados</h3><input name="name" required placeholder="Nome completo" value="${escapeHtml(customerAccount.name)}" autocomplete="name"><input name="email" type="email" value="${escapeHtml(customerAccount.email)}" readonly><input name="phone" required placeholder="WhatsApp / telefone" value="${escapeHtml(customerAccount.phone || '')}" autocomplete="tel"><h3>Entrega</h3><input class="full" name="street" required placeholder="Rua / avenida" value="${escapeHtml(customerAccount.address?.street || '')}"><input name="number" placeholder="Número" value="${escapeHtml(customerAccount.address?.number || '')}"><input name="zip" autocomplete="postal-code" inputmode="numeric" maxlength="9" placeholder="CEP" value="${escapeHtml(customerAccount.address?.zip || '')}"><input name="neighborhood" placeholder="Bairro" value="${escapeHtml(customerAccount.address?.neighborhood || '')}"><input name="city" required placeholder="Cidade" value="${escapeHtml(customerAccount.address?.city || '')}"><input name="state" placeholder="UF" value="${escapeHtml(customerAccount.address?.state || '')}"><input class="full" name="complement" placeholder="Complemento (opcional)" value="${escapeHtml(customerAccount.address?.complement || '')}"><select class="full checkout-select" name="shippingMethod" required>${shipping.map((item) => `<option value="${escapeHtml(item)}">${escapeHtml(item)}</option>`).join('')}</select><p id="shipping-status" class="full checkout-note" role="status" aria-live="polite">Digite o CEP para calcular o frete.</p><button id="shipping-retry" class="shipping-retry full" type="button" hidden>Tentar calcular frete novamente</button><div class="checkout-summary full"><div><span>Subtotal</span><strong id="checkout-subtotal">${money(cartTotal())}</strong></div><div><span>Frete</span><strong id="shipping-fee">Informe o CEP</strong></div><div class="checkout-grand-total"><span>Total do pedido</span><strong id="checkout-total">—</strong></div></div><h3>Pagamento</h3><select class="full checkout-select" name="paymentMethod" required><option value="" disabled selected>Selecione a forma de pagamento</option>${payments.map((item) => `<option value="${escapeHtml(item)}">${escapeHtml(item)}${isCardMaintenance(item) ? ' (em manutenção)' : ''}</option>`).join('')}</select><div id="payment-note" class="full checkout-note" role="status" aria-live="polite">Após enviar o pedido, os dados para pagamento serão exibidos aqui.</div><fieldset id="cash-change" class="full cash-change" hidden><legend>Vai precisar de troco?</legend><p class="cash-change-hint">Se for pagar em dinheiro, diga para quanto precisa de troco, assim a gente já leva certinho.</p><div class="cash-change-options"><label><input type="radio" name="needsChange" value="nao" checked> Não, vou pagar o valor exato</label><label><input type="radio" name="needsChange" value="sim"> Sim, preciso de troco</label></div><label class="cash-change-amount" hidden><span>Troco para quanto?</span><input name="cashChangeFor" inputmode="decimal" maxlength="12" placeholder="Ex.: 100,00"></label></fieldset><button class="store-button full" type="submit" disabled>Confirmar pedido <span>→</span></button><p class="checkout-feedback full" role="status" aria-live="polite" hidden></p></form>`;
  const checkoutForm = $('#checkout-form');
  checkoutForm?.addEventListener('submit', placeOrder);
  $('[name="zip"]', checkoutForm)?.addEventListener('input', scheduleShippingQuote);
  $('[name="zip"]', checkoutForm)?.addEventListener('blur', () => {
    if (shippingQuoteTimer !== null) updateShippingQuote();
  });
  $('[name="shippingMethod"]', checkoutForm)?.addEventListener('change', updateShippingQuote);
  $('#shipping-retry', checkoutForm)?.addEventListener('click', updateShippingQuote);
  $('[name="paymentMethod"]', checkoutForm)?.addEventListener('change', updatePaymentNote);
  checkoutForm
    ?.querySelectorAll('[name="needsChange"]')
    .forEach((input) => input.addEventListener('change', updateCashChange));
  updateShippingQuote();
}
// Cartão em manutenção (CARD_PAYMENTS_MAINTENANCE no servidor): a opção aparece, mas não deixa finalizar.
function isCardMaintenance(method) {
  return Boolean(storeData?.settings?.cardMaintenance) && methodKey(method).startsWith('cartao');
}
function isCashPayment(method) {
  return methodKey(method).startsWith('dinheiro');
}
function checkoutPaymentBlocked() {
  return isCardMaintenance($('#checkout-form [name="paymentMethod"]')?.value || '');
}
function updateCashChange() {
  const form = $('#checkout-form');
  if (!form) return;
  const box = $('#cash-change', form),
    method = $('[name="paymentMethod"]', form)?.value || '',
    amount = $('.cash-change-amount', form),
    needs = $('[name="needsChange"]:checked', form)?.value === 'sim';
  if (!box) return;
  box.hidden = !isCashPayment(method);
  amount.hidden = box.hidden || !needs;
  const input = $('[name="cashChangeFor"]', form);
  input.required = !amount.hidden;
  if (amount.hidden) input.value = '';
}
function updatePaymentNote() {
  const form = $('#checkout-form');
  if (!form) return;
  const note = $('#payment-note', form),
    method = $('[name="paymentMethod"]', form)?.value || '',
    button = $('button[type="submit"]', form);
  if (!note) return;
  updateCashChange();
  const blocked = isCardMaintenance(method);
  note.classList.toggle('checkout-maintenance', blocked);
  if (button && !button.textContent.startsWith('Enviando')) button.disabled = blocked || checkoutShippingTotal === null;
  if (blocked) {
    note.innerHTML =
      '<strong>Pagamento com cartão em manutenção.</strong> Estamos terminando essa parte da loja. Por enquanto, escolha Pix ou dinheiro para finalizar o pedido.';
    return;
  }
  if (isCashPayment(method)) {
    note.textContent = 'Você paga em dinheiro na entrega ou na retirada do pedido.';
    return;
  }
  if (isPixPayment(method)) {
    note.textContent = storeData?.settings?.pixAutomatic
      ? 'Após confirmar o pedido, aparecerão o QR Code e o código Pix com o valor exato. A confirmação do pagamento é automática.'
      : 'Após confirmar o pedido, aparecerão o QR Code e o código Pix com o valor exato.';
    return;
  }
  if (isOnlineCardPayment(method)) {
    note.textContent =
      'Depois de confirmar o pedido, você digita o cartão num formulário seguro do Mercado Pago. A loja não vê nem guarda os dados do cartão.';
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
  const automatic = Boolean(pix.automatic),
    instructions = automatic
      ? 'Confira o valor no aplicativo do seu banco. A confirmação é automática: assim que o Pix cair, o pedido segue para a nossa equipe.'
      : 'Confira o valor e o recebedor no aplicativo do seu banco. A equipe confirmará o pagamento manualmente.',
    shopKey = automatic
      ? ''
      : `<p class="pix-shop-key"><strong>Chave Pix da loja</strong><br>${escapeHtml(pix.pix_key || '')}</p>`,
    pending = automatic
      ? '<p class="pix-pending-note" id="pix-payment-status" role="status" aria-live="polite">Aguardando o pagamento do Pix… Você pode fechar esta janela: o pedido fica em Pedidos na sua conta.</p>'
      : '<p class="pix-pending-note">O pedido já foi enviado à loja. A equipe confirmará o pagamento pelo painel.</p>';
  return `<section class="pix-payment-card" aria-label="Pagamento via Pix"><div class="pix-payment-copy"><span class="eyebrow">PAGAMENTO VIA PIX</span><h4>Escaneie para pagar</h4><p>${instructions}</p>${shopKey}<details class="pix-paste-details"${automatic ? ' open' : ''}><summary>Copiar código Pix</summary><p>${escapeHtml(pix.payload)}</p><button type="button" class="pix-copy-button" data-copy-pix="${escapeHtml(pix.payload)}">Copiar código</button></details></div><img class="pix-qr-code" src="${escapeHtml(qrImage)}" alt="QR Code Pix para este pedido"></section>${pending}`;
}
// Pix do Mercado Pago: o webhook confirma o pagamento no servidor; aqui só acompanhamos o pedido na conta do cliente.
const PIX_POLL_INTERVAL_MS = 5000;
const PIX_POLL_LIMIT_MS = 30 * 60 * 1000;
let pixPollTimer = null;
function watchPixPayment(orderNumber) {
  clearTimeout(pixPollTimer);
  const startedAt = Date.now();
  const check = async () => {
    const status = $('#pix-payment-status');
    if (!status || !status.isConnected) return;
    try {
      const response = await fetch('/api/v1/store/auth/orders');
      const data = await response.json().catch(() => ({}));
      const order = (Array.isArray(data.orders) ? data.orders : []).find((item) => item.order_number === orderNumber);
      if (order?.payment_status === 'pago') {
        status.textContent = 'Pagamento confirmado! Seu pedido já está com a nossa equipe.';
        status.classList.add('pix-paid');
        customerOrders = null;
        return;
      }
      if (order?.status === 'cancelado') {
        status.textContent = 'O prazo do Pix acabou e o pedido foi cancelado. Faça um novo pedido quando quiser.';
        return;
      }
    } catch {
      // Sem conexão agora: tenta de novo no próximo ciclo.
    }
    if (Date.now() - startedAt < PIX_POLL_LIMIT_MS) pixPollTimer = setTimeout(check, PIX_POLL_INTERVAL_MS);
    else
      status.textContent =
        'Ainda não recebemos a confirmação. Se você já pagou, ela aparecerá em Pedidos na sua conta.';
  };
  pixPollTimer = setTimeout(check, PIX_POLL_INTERVAL_MS);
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
  if (isCardMaintenance(body.paymentMethod)) {
    feedback.textContent = 'O pagamento com cartão está em manutenção. Escolha Pix ou dinheiro.';
    feedback.classList.add('error');
    feedback.hidden = false;
    return;
  }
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
        cashChangeFor: isCashPayment(body.paymentMethod) && body.needsChange === 'sim' ? body.cashChangeFor : '',
        items,
      }),
    });
    const data = await result.json().catch(() => ({}));
    if (!result.ok) throw new Error(data.error || data.detail || 'Não foi possível enviar seu pedido.');
    cart = [];
    customerOrders = null;
    customerOrdersError = '';
    saveCart();
    if (data.card) {
      renderCardPayment(data);
      return;
    }
    const pixOrder = isPixPayment(body.paymentMethod);
    const automaticPix = pixOrder && Boolean(data.pix?.automatic);
    const stateMessage = automaticPix
      ? 'Faça o pagamento pelo QR Code ou pelo código Pix abaixo. A confirmação é automática.'
      : pixOrder
        ? 'Faça o pagamento pelo QR Code ou pelo código Pix abaixo. A loja confirmará o recebimento manualmente.'
        : 'Seu pedido foi registrado e enviado à loja.';
    $('#cart-content').innerHTML =
      `<div class="checkout-success"><span class="success-mark">✓</span><span class="eyebrow">${pixOrder ? 'PAGAMENTO VIA PIX' : 'PEDIDO REGISTRADO'}</span><h3>${pixOrder ? 'Pague com Pix' : 'Pedido registrado'}</h3><p>${escapeHtml(stateMessage)}</p><p><strong>${escapeHtml(data.order_number)}</strong><br>Subtotal: ${money(data.subtotal)}<br>Frete: ${money(data.shipping_total)}<br>Total: ${money(data.total)}<br>Pagamento: ${escapeHtml(body.paymentMethod)}</p>${pixOrder ? pixPaymentMarkup(data.pix) : ''}<button class="store-button" data-close-cart>Continuar na loja</button></div>`;
    if (automaticPix) watchPixPayment(data.order_number);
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

// Pagamento com cartão pelo Mercado Pago (Card Payment Brick). Os campos do cartão são do Mercado Pago:
// o número, a validade e o código de segurança nunca passam pela loja. O servidor recebe só um token.
const MERCADOPAGO_SDK = 'https://sdk.mercadopago.com/js/v2';
let mercadoPagoSdk = null;
let cardPaymentBrick = null;

function isOnlineCardPayment(method) {
  return Boolean(storeData?.settings?.cardOnline) && methodKey(method).startsWith('cartao');
}
function methodKey(value) {
  return String(value || '')
    .trim()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase();
}
function loadMercadoPagoSdk() {
  if (window.MercadoPago) return Promise.resolve();
  mercadoPagoSdk ||= new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = MERCADOPAGO_SDK;
    script.onload = resolve;
    script.onerror = () => {
      mercadoPagoSdk = null;
      reject(new Error('Não foi possível carregar o formulário de pagamento. Confira sua conexão.'));
    };
    document.head.append(script);
  });
  return mercadoPagoSdk;
}
async function renderCardPayment(order) {
  await cardPaymentBrick?.unmount?.();
  cardPaymentBrick = null;
  $('#cart-content').innerHTML =
    `<section class="card-payment" aria-labelledby="card-payment-title"><span class="eyebrow">PAGAMENTO COM CARTÃO</span><h3 id="card-payment-title">Pague o pedido ${escapeHtml(order.order_number)}</h3><p class="card-payment-total">Total: <strong>${money(order.total)}</strong></p><p class="card-payment-note">Os dados do cartão vão direto para o Mercado Pago, com segurança. A loja não vê nem guarda essas informações.</p><div id="card-payment-brick" class="card-payment-brick"><p class="card-payment-loading">Carregando o formulário seguro…</p></div><p class="checkout-feedback" id="card-payment-feedback" role="alert" hidden></p><p class="card-payment-later">Se preferir, feche esta janela: o pedido fica guardado aguardando pagamento, e a loja pode combinar outra forma com você.</p></section>`;
  const feedback = $('#card-payment-feedback');
  const showError = (message) => {
    feedback.textContent = message;
    feedback.hidden = false;
  };
  try {
    await loadMercadoPagoSdk();
    const mp = new window.MercadoPago(order.card.public_key, { locale: 'pt-BR' });
    cardPaymentBrick = await mp.bricks().create('cardPayment', 'card-payment-brick', {
      initialization: { amount: order.card.amount, payer: { email: customerAccount?.email || '' } },
      customization: {
        paymentMethods: { maxInstallments: 12 },
        visual: { style: { customVariables: { baseColor: '#01404f', borderRadiusMedium: '10px' } } },
      },
      callbacks: {
        onReady: () => {},
        onError: () => showError('O formulário de pagamento teve um problema. Recarregue a página e tente de novo.'),
        onSubmit: (formData) => submitCardPayment(order, formData, showError),
      },
    });
  } catch (error) {
    $('#card-payment-brick').innerHTML = '';
    showError(error.message || 'Não foi possível abrir o formulário de pagamento.');
  }
}
async function submitCardPayment(order, formData, showError) {
  $('#card-payment-feedback').hidden = true;
  const response = await fetch(`/api/v1/public/orders/${encodeURIComponent(order.card.order_id)}/card-payment`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': customerCsrfToken },
    body: JSON.stringify(formData),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    showError(data.error || 'Não foi possível concluir o pagamento. Tente novamente.');
    // Rejeitar a promessa devolve o formulário ao estado de edição, para tentar com outro cartão.
    throw new Error(data.error || 'payment failed');
  }
  await cardPaymentBrick?.unmount?.();
  cardPaymentBrick = null;
  const approved = data.status === 'approved';
  $('#cart-content').innerHTML =
    `<div class="checkout-success"><span class="success-mark${approved ? '' : ' is-pending'}">${approved ? '✓' : '…'}</span><span class="eyebrow">${approved ? 'PAGAMENTO APROVADO' : 'PAGAMENTO EM ANÁLISE'}</span><h3>${approved ? 'Pedido pago!' : 'Quase lá'}</h3><p>${escapeHtml(data.message || '')}</p><p><strong>${escapeHtml(order.order_number)}</strong><br>Total: ${money(order.total)}</p><button class="store-button" data-close-cart>Continuar na loja</button></div>`;
}
