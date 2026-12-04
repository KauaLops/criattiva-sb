// Painel: tela de configurações da loja (identidade, página inicial, pagamentos, entrega, menu...).
// Os arquivos de public/js/admin/ são scripts comuns carregados em ordem pelo HTML e compartilham o escopo global.

async function renderSettings() {
  main.innerHTML = '<div class="loading-state"><span class="spinner"></span>Carregando configurações…</div>';
  try {
    const rows = await api('/api/v1/admin/settings');
    currentSettings = Object.fromEntries(rows.map((row) => [row.key, row.value]));
    const cards = Object.entries(settingsSchemas)
      .map(([key, schema]) => {
        const value = currentSettings[key] || {};
        const content = schema.builder
          ? renderSettingsBuilder(key, value)
          : schema.json
            ? `<div class="field-group"><label for="setting-${key}">Conteúdo JSON</label><textarea class="field-control textarea code" data-setting-json="${key}" id="setting-${key}" spellcheck="false">${esc(JSON.stringify(value, null, 2))}</textarea></div>`
            : schema.fields
                .map(([field, label, type]) => renderSettingField(key, field, label, type, value[field]))
                .join('');
        const orderEditor =
          key === 'home'
            ? `<div class="field-group full"><label>Ordem das seções da página inicial</label><div class="order-list" id="home-order">${(Array.isArray(
                value.sectionOrder,
              )
                ? mergeSectionOrder(value.sectionOrder, Object.keys(homeSectionNames))
                : Object.keys(homeSectionNames)
              )
                .filter((name) => homeSectionNames[name])
                .map(
                  (name) =>
                    `<div class="order-item" data-section-key="${name}"><b>${esc(homeSectionNames[name])}</b><span><button type="button" class="button button-small button-secondary" data-order-move="up" aria-label="Mover para cima">↑</button> <button type="button" class="button button-small button-secondary" data-order-move="down" aria-label="Mover para baixo">↓</button></span></div>`,
                )
                .join(
                  '',
                )}</div><span class="field-hint">As seções desativadas continuam ocultas mesmo se aparecerem nesta lista.</span></div>`
            : '';
        return `<section class="settings-card"><h2>${esc(schema.title)}</h2><p>${esc(schema.desc)}</p><div class="settings-fields">${content}${orderEditor}</div><button class="button button-primary button-small" data-save-setting="${key}">Salvar ${esc(schema.title.toLocaleLowerCase('pt-BR'))}</button></section>`;
      })
      .join('');
    main.innerHTML = `${head('Configurações da loja', 'Atualize conteúdo comercial, aparência e informações públicas da Criattiva.sb.')}<div class="settings-note">As alterações são salvas no PostgreSQL e passam a aparecer na loja pública assim que você salvar.</div><div class="settings-grid settings-masonry">${cards}</div>`;
    bindImagePreviews(main);
  } catch (error) {
    main.innerHTML = `<div class="empty-table"><h3>Não foi possível carregar as configurações</h3><p>${esc(error.message)}</p></div>`;
  }
}
function renderSettingField(group, key, label, type, value) {
  const id = `setting-${group}-${key}`;
  if (type === 'boolean')
    return `<label class="check-field field-group"><input type="checkbox" data-setting="${group}" data-key="${key}" ${value ? 'checked' : ''}><span>${esc(label)}</span></label>`;
  const control =
    type === 'textarea'
      ? `<textarea class="field-control textarea" id="${id}" data-setting="${group}" data-key="${key}">${esc(value || '')}</textarea>`
      : type === 'image'
        ? `<div class="upload-row"><input class="field-control" id="${id}" data-setting="${group}" data-key="${key}" data-image-url type="text" inputmode="url" value="${esc(value || '')}" placeholder="https://… ou /uploads/imagem.jpg"><label class="button button-small button-secondary upload-button">Enviar arquivo<input type="file" accept="image/png,image/jpeg,image/webp,image/gif" data-upload-setting="${group}.${key}"></label></div><div class="image-preview" data-image-preview></div>`
        : `<input class="field-control" id="${id}" data-setting="${group}" data-key="${key}" type="${type}" value="${esc(value || '')}">`;
  return `<div class="field-group"><label for="${id}">${esc(label)}</label>${control}</div>`;
}
function renderSettingsBuilder(key, value) {
  if (key === 'header_menu') {
    const items = Array.isArray(value?.items) ? value.items : Array.isArray(value) ? value : [];
    return `<div class="settings-builder" data-builder="menu">${items.map((item) => menuItemRow(item)).join('')}</div><button class="button button-small button-secondary" type="button" data-add-setting-row="menu">＋ Adicionar item ao menu</button>`;
  }
  if (key === 'payments' || key === 'shipping') {
    let methods = Array.isArray(value?.methods) ? value.methods : [];
    const methodName = (method) =>
      String(typeof method === 'string' ? method : method?.name || '')
        .trim()
        .normalize('NFD')
        .replace(/[\u0300-\u036f]/g, '')
        .toLowerCase();
    const crossMethods = key === 'payments' ? ['entrega', 'retirada', 'busca na loja'] : ['pix', 'cartao', 'dinheiro'];
    methods = methods.filter(
      (method) =>
        !crossMethods.some((prefix) => methodName(method) === prefix || methodName(method).startsWith(`${prefix} `)),
    );
    if (!methods.length)
      methods = key === 'payments' ? ['Pix', 'Cartão', 'Dinheiro'] : ['Entrega a domicílio', 'Busca na Loja'];
    if (
      key === 'shipping' &&
      methods.length === 1 &&
      String(typeof methods[0] === 'string' ? methods[0] : methods[0]?.name || '')
        .trim()
        .toLocaleLowerCase('pt-BR') === 'a combinar'
    )
      methods = ['Entrega a domicílio', 'Busca na Loja'];
    if (key === 'shipping' && methods.length > 1)
      methods = methods.map((method) => (methodName(method) === 'a combinar' ? 'Entrega a domicílio' : method));
    if (
      key === 'shipping' &&
      methods.length === 1 &&
      ['busca na loja', 'buscar na loja', 'retirada na loja'].includes(methodName(methods[0]))
    )
      methods = ['Entrega a domicílio', methods[0]];
    if (
      key === 'payments' &&
      methods.length === 1 &&
      String(typeof methods[0] === 'string' ? methods[0] : methods[0]?.name || '')
        .trim()
        .toLocaleLowerCase('pt-BR') === 'a combinar'
    )
      methods = ['Pix', 'Cartão', 'Dinheiro'];
    const shippingSettings =
      key === 'shipping'
        ? `<div class="shipping-settings-fields"><div class="field-group"><label>CEP de origem da loja</label><input class="field-control" data-shipping-setting="originZip" inputmode="numeric" autocomplete="postal-code" maxlength="9" value="${esc(value?.originZip || '58580000')}" placeholder="Ex.: 58580-000"><span class="field-hint">Serra Branca: 58580-000. Entrega na mesma cidade: R$ 2,00. Outras cidades até 40 km estimados: R$ 8,00; acima disso, + R$ 0,50 por km excedente.</span></div></div>`
        : '';
    const paymentSettings =
      key === 'payments'
        ? `<div class="shipping-settings-fields"><div class="field-group"><label>Chave Pix da loja</label><input class="field-control" data-pix-setting="pixKey" value="${esc(value?.pixKey || '')}" placeholder="CNPJ, e-mail, telefone ou chave aleatória"></div><div class="field-group"><label>Nome do recebedor</label><input class="field-control" data-pix-setting="pixReceiverName" value="${esc(value?.pixReceiverName || '')}" placeholder="Nome do titular da conta"></div><div class="field-group"><label>Cidade da conta Pix</label><input class="field-control" data-pix-setting="pixCity" value="${esc(value?.pixCity || '')}" placeholder="Cidade da conta"></div><span class="field-hint">O QR Code e o código Pix serão gerados para o valor exato de cada pedido. A equipe confirma o pagamento manualmente.</span></div>`
        : '';
    return `<div class="settings-builder" data-builder="methods">${methods.map((method) => methodRow(typeof method === 'string' ? method : method?.name || '')).join('')}</div><button class="button button-small button-secondary" type="button" data-add-setting-row="methods">＋ Adicionar opção</button>${paymentSettings}${shippingSettings}`;
  }
  return `<div class="field-group"><label for="message-order-received">Mensagem após receber pedido</label><textarea id="message-order-received" class="field-control textarea" data-message-key="orderReceived">${esc(value?.orderReceived || 'Recebemos seu pedido. Nossa equipe entrará em contato.')}</textarea></div>`;
}
function menuItemRow(item = {}) {
  return `<div class="settings-builder-row menu-row" data-menu-row><div class="field-group"><label>Nome no menu</label><input class="field-control" data-menu-label value="${esc(item.label || '')}" placeholder="Ex.: Sobre"></div><div class="field-group"><label>Link</label><input class="field-control" data-menu-url value="${esc(item.url || '')}" placeholder="/pagina/sobre ou https://…"></div><label class="check-field"><input type="checkbox" data-menu-active ${item.active === false ? '' : 'checked'}><span>Visível</span></label><div class="builder-actions"><button type="button" class="button button-small button-secondary" data-order-move="up">↑</button><button type="button" class="button button-small button-secondary" data-order-move="down">↓</button><button type="button" class="button button-small button-danger" data-remove-setting-row>Remover</button></div></div>`;
}
function methodRow(value = '') {
  return `<div class="settings-builder-row method-row"><div class="field-group"><label>Nome da opção</label><input class="field-control" data-method-name value="${esc(value)}" placeholder="Ex.: Pix"></div><button type="button" class="button button-small button-danger" data-remove-setting-row>Remover</button></div>`;
}
async function saveSetting(key) {
  const schema = settingsSchemas[key];
  const value = { ...(currentSettings[key] || {}) };
  const card = $(`[data-save-setting="${CSS.escape(key)}"]`)?.closest('.settings-card');
  if (!card) {
    toast('Não foi possível localizar esta configuração.', 'error');
    return;
  }
  if (schema.builder === 'menu')
    value.items = $$('.menu-row', card)
      .map((row, index) => ({
        label: $('[data-menu-label]', row).value.trim(),
        url: $('[data-menu-url]', row).value.trim(),
        active: $('[data-menu-active]', row).checked,
        order: index,
      }))
      .filter((item) => item.label && item.url);
  else if (schema.builder === 'methods') {
    const methods = $$('.method-row [data-method-name]', card)
      .map((input) => input.value.trim())
      .filter(Boolean);
    if (!methods.length) {
      toast('Cadastre pelo menos uma opção.', 'error');
      return;
    }
    value.methods = methods;
    if (key === 'payments') {
      card.querySelectorAll('[data-pix-setting]').forEach((field) => {
        value[field.dataset.pixSetting] = field.value.trim();
      });
      card.querySelectorAll('[data-setting="payments"]').forEach((field) => {
        value[field.dataset.key] = field.value.trim();
      });
    }
    if (key === 'shipping') {
      card.querySelectorAll('[data-shipping-setting]').forEach((field) => {
        value[field.dataset.shippingSetting] = field.value.replace(/\D/g, '');
      });
    }
  } else if (schema.builder === 'messages') value.orderReceived = $('[data-message-key="orderReceived"]').value.trim();
  else if (schema.json) {
    try {
      Object.assign(value, JSON.parse($(`[data-setting-json="${key}"]`, card).value));
    } catch {
      toast('O JSON informado não é válido.', 'error');
      return;
    }
  } else
    $$(`[data-setting="${key}"]`, card).forEach((field) => {
      value[field.dataset.key] = field.type === 'checkbox' ? field.checked : field.value;
    });
  if (key === 'home')
    value.sectionOrder = $$('#home-order [data-section-key]', card).map((item) => item.dataset.sectionKey);
  try {
    await api(`/api/v1/admin/settings/${key}`, { method: 'PUT', body: JSON.stringify({ value }) });
    currentSettings[key] = value;
    toast('Configuração salva.');
  } catch (error) {
    toast(error.message, 'error');
  }
}
async function uploadSetting(input) {
  const [group, key] = input.dataset.uploadSetting.split('.');
  const form = new FormData();
  form.append('image', input.files[0]);
  try {
    const result = await api('/api/v1/admin/media', { method: 'POST', body: form });
    const target = $(`[data-setting="${group}"][data-key="${key}"]`);
    target.value = result.url;
    target.dispatchEvent(new Event('input', { bubbles: true }));
    toast('Imagem enviada.');
  } catch (error) {
    toast(error.message, 'error');
  }
  input.value = '';
}

function bindImagePreviews(root = document) {
  $$('[data-image-url]', root).forEach((input) => {
    const preview = input.closest('.field-group')?.querySelector('[data-image-preview]');
    if (!preview) return;
    const render = () => {
      preview.replaceChildren();
      const value = input.value.trim();
      if (!value) return;
      const url = safeImage(value);
      if (!url) {
        preview.textContent = 'Informe um link direto da imagem ou envie um arquivo do computador.';
        return;
      }
      const image = document.createElement('img');
      image.alt = 'Prévia da imagem de capa';
      image.loading = 'lazy';
      image.addEventListener(
        'error',
        () => {
          preview.textContent =
            'A imagem não carregou. Use o endereço direto do arquivo ou envie a imagem do computador.';
        },
        { once: true },
      );
      image.src = url;
      preview.append(image);
    };
    input.addEventListener('input', render);
    render();
  });
}

// Junta a ordem salva com as seções novas. Cada seção nova entra depois da que vem antes dela na ordem padrão.
function mergeSectionOrder(saved, defaults) {
  const order = [...new Set(saved)];
  defaults.forEach((key, index) => {
    if (order.includes(key)) return;
    const previous = order.indexOf(defaults[index - 1]);
    order.splice(previous >= 0 ? previous + 1 : order.length, 0, key);
  });
  return order;
}
