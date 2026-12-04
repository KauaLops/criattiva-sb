// Painel: lixeira, versões de políticas, detalhes de pedidos e compras de um cliente.
// Os arquivos de public/js/admin/ são scripts comuns carregados em ordem pelo HTML e compartilham o escopo global.

async function renderTrash(resource = currentTrashResource || 'products') {
  currentTrashResource = resource;
  const available = Object.keys(configs).filter(
    (key) =>
      !configs[key].noDelete &&
      can(
        (sectionInfo[key] &&
          {
            products: 'products',
            categories: 'categories',
            news: 'news',
            banners: 'banners',
            pages: 'pages',
            orders: 'orders',
            quote_requests: 'quote_requests',
            customers: 'customers',
            reviews: 'reviews',
          }[key]) ||
          key,
      ),
  );
  const selector = `<select class="field-control" id="trash-resource" style="width:auto">${available.map((key) => `<option value="${key}" ${key === resource ? 'selected' : ''}>${esc(sectionInfo[key][0])}</option>`).join('')}</select>`;
  main.innerHTML = `${head('Lixeira', 'Registros excluídos podem ser recuperados enquanto permanecerem na lixeira.', selector)}<div class="table-panel"><div class="table-tools"><span class="field-hint" id="trash-count">Carregando…</span></div><div class="table-scroll" id="trash-table"></div></div>`;
  try {
    const rows = await api(`/api/v1/admin/${resource}/trash`);
    $('#trash-count').textContent = `${rows.length} ${rows.length === 1 ? 'registro excluído' : 'registros excluídos'}`;
    if (!rows.length) {
      $('#trash-table').innerHTML =
        '<div class="empty-table"><div class="empty-icon">⌑</div><h3>A lixeira está vazia</h3><p>Registros removidos aparecerão aqui para recuperação.</p></div>';
      return;
    }
    const cols = configs[resource].columns.slice(0, 4);
    $('#trash-table').innerHTML =
      `<table><thead><tr>${cols.map((col) => `<th>${esc(col[1])}</th>`).join('')}<th>Excluído em</th><th class="table-actions-head">Ações</th></tr></thead><tbody>${rows.map((row) => `<tr>${cols.map(([field]) => `<td>${fieldDisplay(resource, row, field)}</td>`).join('')}<td>${formatDate(row.deleted_at, true)}</td><td><div class="row-actions"><button class="button button-small button-primary" data-restore="${esc(row.id)}">Restaurar</button></div></td></tr>`).join('')}</tbody></table>`;
  } catch (error) {
    $('#trash-table').innerHTML =
      `<div class="empty-table"><h3>Não foi possível carregar a lixeira</h3><p>${esc(error.message)}</p></div>`;
  }
}
async function restoreResource(resource, id) {
  try {
    await api(`/api/v1/admin/${resource}/${id}/restore`, { method: 'PATCH', body: '{}' });
    toast('Registro restaurado.');
    await renderTrash(resource);
  } catch (error) {
    toast(error.message, 'error');
  }
}
async function showPolicyVersions(id) {
  try {
    const rows = await api(`/api/v1/admin/policies/${id}/versions`);
    $('#modal-root').innerHTML =
      `<div class="modal-backdrop"><section class="modal-card"><div class="modal-head"><div><h2>Versões anteriores</h2><p>Texto salvo automaticamente antes de cada edição.</p></div><button class="modal-close" data-close-modal>×</button></div><div class="modal-body">${rows.length ? rows.map((row) => `<article class="settings-card" style="margin-bottom:12px"><h2>${esc(row.title)}</h2><p>${formatDate(row.created_at, true)} · ${esc(row.changed_by)}</p><div style="white-space:pre-wrap;font-size:11px;line-height:1.6;color:#666">${esc(row.content)}</div></article>`).join('') : '<div class="empty-note">Ainda não há versões anteriores desta política.</div>'}</div></section></div>`;
  } catch (error) {
    toast(error.message, 'error');
  }
}
async function showOrderDetails(id) {
  try {
    const data = await api(`/api/v1/admin/orders/${id}/details`);
    const order = data.order;
    const items = Array.isArray(order.items) ? order.items : [];
    const delivery = order.delivery || {};
    const address = delivery.address || {};
    const history = data.events.length
      ? data.events
          .map(
            (item) =>
              `<div class="activity-item"><i class="activity-dot"></i><div class="activity-copy"><b>${esc(statusLabel(item.old_status) || 'Novo')} → ${esc(statusLabel(item.new_status))}</b><small>${esc(item.actor_email)} · ${formatDate(item.created_at, true)}${item.note ? ` · ${esc(item.note)}` : ''}</small></div></div>`,
          )
          .join('')
      : '<div class="empty-note">Sem alterações registradas.</div>';
    $('#modal-root').innerHTML =
      `<div class="modal-backdrop"><section class="modal-card"><div class="modal-head"><div><h2>Pedido ${esc(order.order_number)}</h2><p>Recebido em ${formatDate(order.created_at, true)} · ${esc(statusLabel(order.status))}</p></div><button class="modal-close" data-close-modal>×</button></div><div class="modal-body"><div class="settings-grid"><section class="settings-card"><h2>Cliente</h2><p>${esc(order.customer_name)}</p><div>${esc(order.customer_email)}</div><p>${esc(delivery.phone || '')}</p><p><strong>Pagamento:</strong> ${esc(order.payment_method || '—')}</p>${'cash_change_for' in delivery ? `<p><strong>Troco:</strong> ${delivery.cash_change_for ? `para ${formatMoney(delivery.cash_change_for)}` : 'não precisa'}</p>` : ''}<p><strong>Status:</strong> ${esc(statusLabel(order.payment_status))}</p></section><section class="settings-card"><h2>Entrega</h2><p>${esc(delivery.shipping_method || 'A combinar')}</p><div>${esc([address.street, address.number, address.neighborhood, address.city, address.state, address.zip].filter(Boolean).join(', ') || 'Endereço não informado')}</div><p><strong>Frete:</strong> ${formatMoney(delivery.shipping_total || 0)}${delivery.shipping_distance_km ? ` · distância estimada ${esc(delivery.shipping_distance_km)} km` : ''}</p></section></div><section class="settings-card" style="margin:14px 0"><h2>Itens do pedido</h2><div class="table-scroll"><table><thead><tr><th>Produto</th><th>Qtd.</th><th>Unitário</th><th>Total</th></tr></thead><tbody>${items.map((item) => `<tr><td>${esc(item.title)}</td><td>${esc(item.quantity)}</td><td>${formatMoney(item.unit_price)}</td><td>${formatMoney(item.line_total)}</td></tr>`).join('')}</tbody><tfoot><tr><td colspan="3"><strong>Total</strong></td><td><strong>${formatMoney(order.total)}</strong></td></tr></tfoot></table></div></section><section class="panel"><div class="panel-head"><div><h2>Histórico do pedido</h2></div></div><div class="activity-list">${history}</div></section></div></section></div>`;
  } catch (error) {
    toast(error.message, 'error');
  }
}
async function showCustomerOrders(id) {
  try {
    const orders = await api(`/api/v1/admin/customers/${id}/orders`);
    $('#modal-root').innerHTML =
      `<div class="modal-backdrop"><section class="modal-card compact"><div class="modal-head"><div><h2>Histórico de compras</h2><p>Pedidos associados a este cliente.</p></div><button class="modal-close" data-close-modal>×</button></div><div class="modal-body">${orders.length ? `<div class="table-scroll"><table><thead><tr><th>Pedido</th><th>Data</th><th>Total</th><th>Status</th></tr></thead><tbody>${orders.map((order) => `<tr><td><strong>${esc(order.order_number)}</strong></td><td>${formatDate(order.created_at)}</td><td>${formatMoney(order.total)}</td><td><span class="status-pill ${statusClass(order.status)}">${esc(statusLabel(order.status))}</span></td></tr>`).join('')}</tbody></table></div>` : '<div class="empty-note">Este cliente ainda não tem pedidos.</div>'}</div></section></div>`;
  } catch (error) {
    toast(error.message, 'error');
  }
}
