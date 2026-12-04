// Painel: listas paginadas, busca e filtros, formulários de cadastro e envio de imagens.
// Os arquivos de public/js/admin/ são scripts comuns carregados em ordem pelo HTML e compartilham o escopo global.

async function renderResource(resource, keepState = false) {
  if (ordersRefreshTimer) {
    clearInterval(ordersRefreshTimer);
    ordersRefreshTimer = null;
  }
  clearTimeout(searchTimer);
  if (!keepState || listState.resource !== resource)
    listState = { resource, page: 1, q: '', filters: {}, total: 0, pages: 1 };
  activeResource = resource;
  const cfg = configs[resource];
  const [title, description, noun] = sectionInfo[resource];
  const add = cfg.create ? button(`＋ Adicionar ${noun}`, `data-create="${resource}"`) : '';
  main.innerHTML = `${head(title, description, add)}<div class="table-panel"><div class="table-tools"><span class="field-hint" id="table-count" aria-live="polite">Carregando registros…</span><div class="table-filters">${filterControls(resource)}<input class="search-box" type="search" id="table-search" aria-label="Buscar ${esc(noun)}" placeholder="Buscar ${esc(noun)}…" value="${esc(listState.q)}"></div></div><div class="table-scroll" id="table-container"></div><nav class="table-pager" id="table-pager" aria-label="Paginação"></nav></div>`;
  try {
    if (resource === 'products') {
      try {
        categories = await api('/api/v1/admin/categories');
      } catch {
        categories = [];
      }
    }
    await loadPage();
    if (resource === 'orders')
      ordersRefreshTimer = setInterval(async () => {
        if (activeResource !== 'orders' || $('#modal-root')?.innerHTML.trim()) return;
        try {
          await loadPage();
        } catch {}
      }, 10000);
  } catch (error) {
    showListError(error);
  }
}
function filterControls(resource) {
  return (listFilters[resource] || [])
    .map(
      ([name, label, options]) =>
        `<select class="search-box" data-list-filter="${esc(name)}" aria-label="${esc(label)}"><option value="">${esc(label)}: todos</option>${options
          .map((option) => {
            const [value, text] = Array.isArray(option) ? option : [option, statusLabel(option)];
            return `<option value="${esc(value)}"${listState.filters[name] === value ? ' selected' : ''}>${esc(text)}</option>`;
          })
          .join('')}</select>`,
    )
    .join('');
}
function hasListFilter() {
  return Boolean(listState.q) || Object.values(listState.filters).some((value) => value !== '');
}
// Busca uma página na API. Respostas antigas (de uma busca já substituída) são descartadas.
async function loadPage() {
  const resource = listState.resource;
  const ticket = ++listRequest;
  const params = new URLSearchParams({ page: String(listState.page), per_page: String(PER_PAGE) });
  if (listState.q) params.set('q', listState.q);
  for (const [name, value] of Object.entries(listState.filters)) if (value !== '') params.set(name, value);
  const data = await api(`/api/v1/admin/${resource}?${params}`);
  if (ticket !== listRequest || resource !== activeResource) return;
  if (data.total && data.page > data.pages) {
    listState.page = data.pages;
    return loadPage();
  }
  Object.assign(listState, { page: data.page, total: data.total, pages: data.pages });
  currentRows = data.items;
  drawTable(resource, currentRows);
  drawPager();
}
function showListError(error) {
  const container = $('#table-container');
  if (container)
    container.innerHTML = `<div class="empty-table"><h3>Não foi possível carregar os registros</h3><p>${esc(error.message)}</p></div>`;
}
async function reloadList() {
  try {
    await loadPage();
  } catch (error) {
    toast(error.message, 'error');
  }
}
function drawPager() {
  const pager = $('#table-pager');
  if (!pager) return;
  const { page, pages } = listState;
  pager.innerHTML =
    pages > 1
      ? `<button class="button button-small button-secondary" data-list-page="${page - 1}"${page <= 1 ? ' disabled' : ''}>‹ Anterior</button><span class="field-hint">Página ${page} de ${pages}</span><button class="button button-small button-secondary" data-list-page="${page + 1}"${page >= pages ? ' disabled' : ''}>Próxima ›</button>`
      : '';
}
function fieldDisplay(resource, row, field) {
  let value = row[field];
  if (field === 'category_name') value = categories.find((category) => category.id === row.category_id)?.name || '—';
  if (['price', 'total', 'compare_at_price'].includes(field)) return formatMoney(value);
  if (['created_at', 'updated_at', 'publish_at', 'starts_at', 'ends_at'].includes(field)) return formatDate(value);
  if (['active', 'approved', 'featured'].includes(field))
    return `<span class="status-pill ${value ? 'good' : 'warning'}">${value ? 'Sim' : 'Não'}</span>`;
  if (field === 'status' || field === 'payment_status')
    return `<span class="status-pill ${statusClass(value)}">${esc(statusLabel(value))}</span>`;
  if (resource === 'banners' && field === 'placement')
    return `<strong>${esc(BANNER_PLACEMENTS.find(([key]) => key === value)?.[1] || value || '—')}</strong>`;
  if (field === 'rating')
    return `<span style="color:#d69237">${'★'.repeat(Number(value) || 0)}${'☆'.repeat(5 - (Number(value) || 0))}</span>`;
  if (resource === 'reviews' && field === 'photos') {
    const photos = (Array.isArray(value) ? value : []).map((url) => safeImage(url)).filter(Boolean);
    return photos.length
      ? `<span class="review-photo-thumbs">${photos.map((url, index) => `<a href="${esc(url)}" target="_blank" rel="noopener" title="Abrir foto ${index + 1} em outra aba"><img src="${esc(url)}" alt="Foto ${index + 1} enviada pelo cliente" loading="lazy"></a>`).join('')}</span>`
      : '—';
  }
  if (resource === 'reviews' && field === 'tags')
    return Array.isArray(value) && value.length
      ? `<span class="review-tag-list">${value.map((tag) => `<span>${esc(tag)}</span>`).join('')}</span>`
      : '—';
  if (field === 'stock' && Number(value) === 0) return '<span class="status-pill bad">Sem estoque</span>';
  if (field === 'comment' || field === 'description' || field === 'email')
    return `<span title="${esc(value)}">${esc(String(value || '—').slice(0, 64))}${String(value || '').length > 64 ? '…' : ''}</span>`;
  return `<strong>${esc(value ?? '—')}</strong>`;
}
function statusLabel(value) {
  return (
    {
      draft: 'Rascunho',
      scheduled: 'Agendada',
      published: 'Publicada',
      aguardando_pagamento: 'Aguardando pagamento',
      recebido: 'Recebido',
      em_producao: 'Em produção',
      enviado: 'Enviado',
      concluido: 'Concluído',
      cancelado: 'Cancelado',
      pendente: 'Pendente',
      pago: 'Pago',
      reembolsado: 'Reembolsado',
      nova: 'Nova',
      em_atendimento: 'Em atendimento',
      respondida: 'Respondida',
      arquivada: 'Arquivada',
    }[value] ||
    value ||
    '—'
  );
}
function statusClass(value) {
  return ['published', 'pago', 'concluido', 'respondida'].includes(value)
    ? 'good'
    : ['cancelado', 'reembolsado', 'arquivada'].includes(value)
      ? 'bad'
      : ['draft', 'scheduled', 'nova', 'recebido', 'aguardando_pagamento'].includes(value)
        ? 'warning'
        : '';
}
function drawTable(resource, rows) {
  const cfg = configs[resource];
  const filtered = hasListFilter();
  const count = $('#table-count');
  if (count) count.textContent = `${listState.total} ${listState.total === 1 ? 'registro' : 'registros'}`;
  const container = $('#table-container');
  if (!container) return;
  if (!rows.length) {
    container.innerHTML = `<div class="empty-table"><div class="empty-icon">${resource === 'products' ? '▧' : resource === 'news' ? '✳' : '✧'}</div><h3>${filtered ? 'Nenhum resultado encontrado' : 'Ainda não há registros'}</h3><p>${filtered ? 'Experimente outro termo de busca ou outro filtro.' : 'Os registros que você adicionar aparecerão aqui.'}</p>${cfg.create && !filtered ? button(`＋ Adicionar ${sectionInfo[resource][2]}`, `data-create="${resource}"`) : ''}</div>`;
    return;
  }
  const columns = cfg.columns;
  container.innerHTML = `<table><thead><tr>${columns.map((c) => `<th>${esc(c[1])}</th>`).join('')}<th class="table-actions-head">Ações</th></tr></thead><tbody>${rows.map((row) => `<tr>${columns.map(([field]) => `<td>${fieldDisplay(resource, row, field)}</td>`).join('')}<td><div class="row-actions">${resource === 'policies' ? `<button class="button button-small button-secondary" data-versions="${esc(row.id)}">Versões</button>` : ''}${resource === 'products' ? `<button class="button button-small button-secondary" data-duplicate="${esc(row.id)}">Duplicar</button>` : ''}${resource === 'orders' ? `<button class="button button-small button-secondary" data-order-details="${esc(row.id)}">Detalhes</button>` : ''}${resource === 'customers' ? `<button class="button button-small button-secondary" data-customer-orders="${esc(row.id)}">Compras</button>` : ''}${cfg.create && resource !== 'orders' && resource !== 'reviews' ? `<button class="button button-small button-secondary" data-edit="${esc(row.id)}">Editar</button>` : cfg.fields.length ? `<button class="button button-small button-secondary" data-edit="${esc(row.id)}">Atualizar</button>` : ''}${!cfg.noDelete && resource !== 'orders' ? `<button class="button button-small button-danger" data-delete="${esc(row.id)}" title="Mover para a lixeira">Excluir</button>` : ''}</div></td></tr>`).join('')}</tbody></table>`;
}
function formatInputValue(type, value) {
  if (value == null) return '';
  if (type === 'json' || type === 'images') return JSON.stringify(value, null, 2);
  if (type === 'datetime' && value) {
    const date = new Date(value);
    if (!Number.isNaN(date.getTime()))
      return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  }
  return String(value);
}
function renderField(field, row = {}) {
  const [key, label, type, requiredOrOptions] = field;
  let options = Array.isArray(requiredOrOptions) ? requiredOrOptions : null;
  const required = requiredOrOptions === true;
  const value = row[key];
  if (row.order_number && key === 'status') {
    const allowed =
      value === 'aguardando_pagamento'
        ? row.payment_status === 'pago'
          ? ['aguardando_pagamento', 'recebido', 'cancelado']
          : ['aguardando_pagamento', 'cancelado']
        : {
            recebido: ['recebido', 'em_producao', 'cancelado'],
            em_producao: ['em_producao', 'enviado', 'cancelado'],
            enviado: ['enviado', 'concluido'],
            concluido: ['concluido'],
            cancelado: ['cancelado'],
          }[value] || [value];
    options = options.filter(([option]) => allowed.includes(option));
  }
  if (row.order_number && key === 'payment_status') {
    const allowed = { pendente: ['pendente', 'pago'], pago: ['pago', 'reembolsado'], reembolsado: ['reembolsado'] }[
      value
    ] || [value];
    options = options.filter(([option]) => allowed.includes(option));
  }
  const id = `field-${key}`;
  if (type === 'boolean')
    return `<label class="check-field field-group"><input type="checkbox" data-field="${key}" ${value === true || (value == null && ['active', 'approved'].includes(key)) ? 'checked' : ''}><span>${esc(label)}</span></label>`;
  let control = '';
  if (type === 'textarea')
    control = `<textarea class="field-control textarea" id="${id}" data-field="${key}" ${required ? 'required' : ''}>${esc(formatInputValue(type, value))}</textarea>`;
  else if (type === 'options') control = renderOptionBuilder(value);
  else if (type === 'address') control = renderAddressBuilder(value);
  else if (type === 'images')
    control = `<textarea class="field-control textarea" id="${id}" data-field="${key}" placeholder="Uma URL por linha">${esc(Array.isArray(value) ? value.join('\n') : value || '')}</textarea><label class="button button-small button-secondary upload-button">Enviar imagens<input type="file" accept="image/png,image/jpeg,image/webp,image/gif" multiple data-upload-for="${key}"></label><span class="field-hint">Você pode usar uma URL por linha ou enviar arquivos. Os endereços ficam salvos no produto.</span>`;
  else if (type === 'select')
    control = `<select class="field-control" id="${id}" data-field="${key}" ${required ? 'required' : ''}>${options.map(([v, text]) => `<option value="${esc(v)}" ${String(value || '') === v ? 'selected' : ''}>${esc(text)}</option>`).join('')}</select>`;
  else if (type === 'category')
    control = `<select class="field-control" id="${id}" data-field="${key}"><option value="">Sem categoria</option>${categories.map((category) => `<option value="${esc(category.id)}" ${value === category.id ? 'selected' : ''}>${esc(category.name)}</option>`).join('')}</select>`;
  else if (type === 'image')
    control = `<div class="upload-row"><input class="field-control" id="${id}" data-field="${key}" data-image-url type="text" inputmode="url" value="${esc(value || '')}" placeholder="https://… ou /uploads/imagem.jpg"><label class="button button-small button-secondary upload-button">Enviar arquivo<input type="file" accept="image/png,image/jpeg,image/webp,image/gif" data-upload-for="${key}"></label></div><div class="image-preview" data-image-preview></div><span class="field-hint">Use o endereço direto do arquivo de imagem. Links de páginas do Google não são imagens; você também pode enviar uma foto do computador.</span>`;
  else
    control = `<input class="field-control" id="${id}" data-field="${key}" type="${type === 'number' ? 'number' : type === 'datetime' ? 'datetime-local' : type === 'color' ? 'color' : type}" value="${esc(formatInputValue(type, value))}" ${type === 'number' ? 'step="0.01"' : ''} ${required ? 'required' : ''}>`;
  return `<div class="field-group ${['textarea', 'json', 'options', 'address', 'images'].includes(type) ? 'full' : ''}"><label for="${id}">${esc(label)}${required ? ' *' : ''}</label>${control}</div>`;
}
function renderOptionBuilder(value) {
  const rows = Array.isArray(value) ? value : [];
  return `<div class="option-builder" data-option-builder>${rows.map((option) => optionRow(option)).join('')}</div><button class="button button-small button-secondary" type="button" data-add-option>＋ Adicionar personalização</button><span class="field-hint">Ex.: cor, tamanho ou texto para gravar. Campos obrigatórios são solicitados ao cliente.</span>`;
}
function optionRow(option = {}) {
  return `<div class="builder-row option-row"><div class="form-grid"><div class="field-group"><label>Nome da opção</label><input class="field-control" data-option-name value="${esc(option.name || '')}" placeholder="Ex.: Cor"></div><div class="field-group"><label>Tipo de resposta</label><select class="field-control" data-option-type><option value="text" ${option.type === 'text' || !option.type ? 'selected' : ''}>Texto curto</option><option value="textarea" ${option.type === 'textarea' ? 'selected' : ''}>Texto longo</option><option value="select" ${option.type === 'select' ? 'selected' : ''}>Lista de opções</option></select></div><div class="field-group full option-choices ${option.type === 'select' ? '' : 'hidden'}"><label>Opções separadas por vírgula</label><input class="field-control" data-option-choices value="${esc(Array.isArray(option.options) ? option.options.join(', ') : '')}" placeholder="Azul, Rosa, Lilás"></div><label class="check-field field-group"><input type="checkbox" data-option-required ${option.required === false ? '' : 'checked'}><span>Obrigatória</span></label><button class="button button-small button-danger" type="button" data-remove-option>Remover opção</button></div></div>`;
}
function renderAddressBuilder(value = {}) {
  const address = value && typeof value === 'object' ? value : {};
  return `<div class="form-grid address-builder" data-address-builder>${[
    ['street', 'Rua / avenida'],
    ['number', 'Número'],
    ['zip', 'CEP'],
    ['neighborhood', 'Bairro'],
    ['city', 'Cidade'],
    ['state', 'Estado / UF'],
    ['complement', 'Complemento'],
  ]
    .map(
      ([key, label]) =>
        `<div class="field-group"><label>${label}</label><input class="field-control" data-address-key="${key}" value="${esc(address[key] || '')}"></div>`,
    )
    .join('')}</div>`;
}
function openResourceModal(resource, row = null) {
  const cfg = configs[resource];
  const title = row ? `Editar ${sectionInfo[resource][2]}` : `Adicionar ${sectionInfo[resource][2]}`;
  const fields = row && ['orders', 'quote_requests', 'reviews'].includes(resource) ? cfg.fields : cfg.fields;
  $('#modal-root').innerHTML =
    `<div class="modal-backdrop"><section class="modal-card"><div class="modal-head"><div><h2>${esc(title)}</h2><p>Preencha os campos e salve suas alterações.</p></div><button class="modal-close" data-close-modal aria-label="Fechar">×</button></div><form id="resource-form"><div class="modal-body"><div class="form-grid">${fields.map((field) => renderField(field, row || {})).join('')}</div></div><div class="modal-foot"><button type="button" class="button button-secondary" data-close-modal>Cancelar</button><button class="button button-primary" type="submit">Salvar alterações</button></div></form></section></div>`;
  $('#resource-form').dataset.resource = resource;
  $('#resource-form').dataset.id = row?.id || '';
  const slug = $('[data-field="slug"]', $('#resource-form'));
  if (slug) slug.dataset.manual = row?.slug ? 'true' : 'false';
  bindImagePreviews($('#resource-form'));
}
async function saveResource(form) {
  const resource = form.dataset.resource;
  const id = form.dataset.id;
  const payload = {};
  for (const field of $$('[data-field]', form)) {
    const key = field.dataset.field;
    if (field.type === 'checkbox') payload[key] = field.checked;
    else {
      let value = field.value.trim();
      if (field.type === 'number' && value === '') value = null;
      if (key === 'images')
        value = value
          .split(/\r?\n/)
          .map((item) => item.trim())
          .filter(Boolean);
      if (field.type === 'datetime-local' && value) value = new Date(value).toISOString();
      payload[key] = value;
    }
  }
  const options = $('[data-option-builder]', form);
  if (options)
    payload.custom_options = $$('.option-row', options)
      .map((row) => {
        const type = $('[data-option-type]', row).value;
        const result = {
          name: $('[data-option-name]', row).value.trim(),
          type,
          required: $('[data-option-required]', row).checked,
        };
        if (type === 'select')
          result.options = $('[data-option-choices]', row)
            .value.split(',')
            .map((item) => item.trim())
            .filter(Boolean);
        return result;
      })
      .filter((option) => option.name);
  const address = $('[data-address-builder]', form);
  if (address)
    payload.address = Object.fromEntries(
      $$('[data-address-key]', address)
        .map((input) => [input.dataset.addressKey, input.value.trim()])
        .filter(([, value]) => value),
    );
  const route = `/api/v1/admin/${resource}${id ? `/${encodeURIComponent(id)}` : ''}`;
  await api(route, { method: id ? 'PUT' : 'POST', body: JSON.stringify(payload) });
  $('#modal-root').innerHTML = '';
  toast(id ? 'Alterações salvas.' : 'Registro criado.');
  await renderResource(resource, true);
}
async function deleteResource(resource, id) {
  if (!confirm('Mover este registro para a lixeira? Ele poderá ser restaurado depois.')) return;
  try {
    await api(`/api/v1/admin/${resource}/${encodeURIComponent(id)}`, { method: 'DELETE' });
    toast('Registro movido para a lixeira.');
    await renderResource(resource, true);
  } catch (error) {
    toast(error.message, 'error');
  }
}
async function duplicateProduct(id) {
  const row = currentRows.find((item) => item.id === id);
  if (!row) return;
  const copy = {};
  for (const [key] of configs.products.fields) if (Object.hasOwn(row, key)) copy[key] = row[key];
  copy.title = `${row.title} (cópia)`;
  copy.slug = `${row.slug}-copia-${Math.random().toString(36).slice(2, 7)}`;
  copy.featured = false;
  copy.active = false;
  try {
    await api('/api/v1/admin/products', { method: 'POST', body: JSON.stringify(copy) });
    toast('Produto duplicado como rascunho inativo.');
    await renderResource('products', true);
  } catch (error) {
    toast(error.message, 'error');
  }
}
async function uploadFile(input) {
  const files = [...(input.files || [])];
  if (!files.length) return;
  const field = input.dataset.uploadFor;
  const form = new FormData();
  form.append('image', files[0]);
  try {
    const result = await api('/api/v1/admin/media', { method: 'POST', body: form });
    const target = $(`[data-field="${CSS.escape(field)}"]`, input.closest('form'));
    if (input.multiple) {
      let images = target.value
        .split(/\r?\n/)
        .map((item) => item.trim())
        .filter(Boolean);
      images.push(result.url);
      target.value = images.join('\n');
      for (const extra of files.slice(1)) {
        const another = new FormData();
        another.append('image', extra);
        const next = await api('/api/v1/admin/media', { method: 'POST', body: another });
        images.push(next.url);
        target.value = images.join('\n');
      }
    } else target.value = result.url;
    target.dispatchEvent(new Event('input', { bubbles: true }));
    toast(`${files.length} ${files.length === 1 ? 'imagem enviada' : 'imagens enviadas'}.`);
  } catch (error) {
    toast(error.message, 'error');
  }
  input.value = '';
}
