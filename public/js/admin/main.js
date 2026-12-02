// Painel: liga os eventos da página (formulários, cliques, buscas) e inicia o painel. Carregado por último.
// Os arquivos de public/js/admin/ são scripts comuns carregados em ordem pelo HTML e compartilham o escopo global.

function showRecovery(view) {
  $('#login-view').classList.toggle('hidden', view !== 'login');
  $('#recovery-view').classList.toggle('hidden', view !== 'recovery');
  $('#reset-view').classList.toggle('hidden', view !== 'reset');
}
$('#login-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const button = $('button[type="submit"]', event.currentTarget);
  button.disabled = true;
  try {
    const body = Object.fromEntries(new FormData(event.currentTarget));
    const result = await api('/api/v1/admin/login', { method: 'POST', body: JSON.stringify(body) });
    session.csrf = result.csrfToken;
    showApp(result.admin);
  } catch (error) {
    toast(error.message, 'error');
  } finally {
    button.disabled = false;
  }
});
$('#forgot-link').addEventListener('click', () => showRecovery('recovery'));
$$('[data-show-login]').forEach((button) => button.addEventListener('click', () => showRecovery('login')));
$('#recovery-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  try {
    const body = Object.fromEntries(new FormData(event.currentTarget));
    const result = await api('/api/v1/admin/password/recovery', { method: 'POST', body: JSON.stringify(body) });
    toast(result.message);
    showRecovery('login');
  } catch (error) {
    toast(error.message, 'error');
  }
});
$('#reset-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.currentTarget));
  if (data.password !== data.confirm) return toast('As senhas não conferem.', 'error');
  try {
    const result = await api('/api/v1/admin/password/reset', {
      method: 'POST',
      body: JSON.stringify({ token: new URLSearchParams(location.search).get('reset'), password: data.password }),
    });
    toast(result.message);
    history.replaceState({}, '', '/admin');
    showRecovery('login');
  } catch (error) {
    toast(error.message, 'error');
  }
});
$('#user-toggle').addEventListener('click', () => $('#user-dropdown').classList.toggle('hidden'));
$('#logout-button').addEventListener('click', async () => {
  try {
    await api('/api/v1/admin/logout', { method: 'POST', body: '{}' });
  } catch {}
  showLogin();
});
$('#change-password').addEventListener('click', () => {
  $('#user-dropdown').classList.add('hidden');
  $('#modal-root').innerHTML =
    `<div class="modal-backdrop"><section class="modal-card compact"><div class="modal-head"><div><h2>Alterar senha</h2><p>Use uma senha exclusiva com pelo menos 12 caracteres.</p></div><button class="modal-close" data-close-modal>×</button></div><form id="password-form"><div class="modal-body"><div class="form-grid"><div class="field-group full"><label>Senha atual</label><input name="currentPassword" class="field-control" type="password" required></div><div class="field-group full"><label>Nova senha</label><input name="newPassword" class="field-control" type="password" minlength="12" required></div></div></div><div class="modal-foot"><button type="button" class="button button-secondary" data-close-modal>Cancelar</button><button class="button button-primary">Salvar</button></div></form></section></div>`;
});
$$('.nav-item').forEach((item) => item.addEventListener('click', () => navigate(item.dataset.page)));
$('#menu-toggle').addEventListener('click', () => {
  $('#sidebar').classList.add('open');
  $('#mobile-scrim').classList.add('show');
});
$('#mobile-scrim').addEventListener('click', () => {
  $('#sidebar').classList.remove('open');
  $('#mobile-scrim').classList.remove('show');
});
document.addEventListener('click', async (event) => {
  const create = event.target.closest('[data-create]');
  if (create) {
    const resource = create.dataset.create;
    openResourceModal(resource);
    return;
  }
  const edit = event.target.closest('[data-edit]');
  if (edit) {
    const row = currentRows.find((item) => item.id === edit.dataset.edit);
    if (row) openResourceModal(activeResource, row);
    return;
  }
  const del = event.target.closest('[data-delete]');
  if (del) {
    await deleteResource(activeResource, del.dataset.delete);
    return;
  }
  const duplicate = event.target.closest('[data-duplicate]');
  if (duplicate) {
    await duplicateProduct(duplicate.dataset.duplicate);
    return;
  }
  const addOption = event.target.closest('[data-add-option]');
  if (addOption) {
    $('[data-option-builder]', addOption.parentElement).insertAdjacentHTML('beforeend', optionRow());
    return;
  }
  const removeOption = event.target.closest('[data-remove-option]');
  if (removeOption) {
    removeOption.closest('.option-row')?.remove();
    return;
  }
  const close = event.target.closest('[data-close-modal]');
  if (close) {
    $('#modal-root').innerHTML = '';
    return;
  }
  const setting = event.target.closest('[data-save-setting]');
  if (setting) {
    await saveSetting(setting.dataset.saveSetting);
    return;
  }
  const orderMove = event.target.closest('[data-order-move]');
  if (orderMove) {
    const row = orderMove.closest('[data-section-key],[data-menu-row]');
    const sibling = orderMove.dataset.orderMove === 'up' ? row?.previousElementSibling : row?.nextElementSibling;
    if (row && sibling) {
      if (orderMove.dataset.orderMove === 'up') row.parentElement.insertBefore(row, sibling);
      else row.parentElement.insertBefore(sibling, row);
    }
    return;
  }
  const addSettingRow = event.target.closest('[data-add-setting-row]');
  if (addSettingRow) {
    const builder = addSettingRow.previousElementSibling;
    if (addSettingRow.dataset.addSettingRow === 'menu') builder.insertAdjacentHTML('beforeend', menuItemRow());
    else builder.insertAdjacentHTML('beforeend', methodRow());
    return;
  }
  const removeSettingRow = event.target.closest('[data-remove-setting-row]');
  if (removeSettingRow) {
    removeSettingRow.closest('.settings-builder-row')?.remove();
    return;
  }
  const addAdmin = event.target.closest('[data-add-admin]');
  if (addAdmin) {
    openAdminModal();
    return;
  }
  const editAdmin = event.target.closest('[data-edit-admin]');
  if (editAdmin) {
    openAdminEditModal(editAdmin.dataset.editAdmin);
    return;
  }
  const revokeAdmin = event.target.closest('[data-revoke-admin]');
  if (revokeAdmin) {
    if (!confirm('Encerrar todas as sessões deste administrador?')) return;
    try {
      await api(`/api/v1/admin/admins/${revokeAdmin.dataset.revokeAdmin}/sessions/revoke`, {
        method: 'POST',
        body: '{}',
      });
      toast('Sessões administrativas encerradas.');
    } catch (error) {
      toast(error.message, 'error');
    }
    return;
  }
  const restore = event.target.closest('[data-restore]');
  if (restore) {
    await restoreResource(currentTrashResource, restore.dataset.restore);
    return;
  }
  const versions = event.target.closest('[data-versions]');
  if (versions) {
    await showPolicyVersions(versions.dataset.versions);
    return;
  }
  const orderDetails = event.target.closest('[data-order-details]');
  if (orderDetails) {
    await showOrderDetails(orderDetails.dataset.orderDetails);
    return;
  }
  const customerOrders = event.target.closest('[data-customer-orders]');
  if (customerOrders) {
    await showCustomerOrders(customerOrders.dataset.customerOrders);
    return;
  }
  const pageButton = event.target.closest('[data-list-page]');
  if (pageButton && !pageButton.disabled) {
    listState.page = Number(pageButton.dataset.listPage);
    await reloadList();
    $('#table-container')?.scrollIntoView({ block: 'nearest' });
    return;
  }
  const reload = event.target.closest('[data-reload-dashboard]');
  if (reload) {
    await renderDashboard();
    return;
  }
  if (event.target.closest('#logout-button')) return;
});
document.addEventListener('input', (event) => {
  if (event.target.id === 'table-search') {
    const value = event.target.value.trim();
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      if (value === listState.q) return;
      listState.q = value;
      listState.page = 1;
      reloadList();
    }, 300);
  }
  if (event.target.matches('[data-field="slug"]')) event.target.dataset.manual = 'true';
  if (event.target.matches('[data-field="title"],[data-field="name"]')) {
    const form = event.target.closest('#resource-form');
    const slug = form?.querySelector('[data-field="slug"]');
    if (slug && slug.dataset.manual !== 'true')
      slug.value = event.target.value
        .normalize('NFD')
        .replace(/[\u0300-\u036f]/g, '')
        .toLowerCase()
        .trim()
        .replace(/[^a-z0-9]+/g, '-')
        .replace(/^-+|-+$/g, '');
  }
});
document.addEventListener('change', async (event) => {
  if (event.target.matches('[data-list-filter]')) {
    listState.filters[event.target.dataset.listFilter] = event.target.value;
    listState.page = 1;
    await reloadList();
    return;
  }
  if (event.target.matches('[data-upload-for]')) await uploadFile(event.target);
  if (event.target.matches('[data-upload-setting]')) await uploadSetting(event.target);
  if (event.target.matches('[data-option-type]'))
    event.target
      .closest('.option-row')
      .querySelector('.option-choices')
      ?.classList.toggle('hidden', event.target.value !== 'select');
  if (event.target.id === 'trash-resource') await renderTrash(event.target.value);
});
document.addEventListener('submit', async (event) => {
  if (event.target.id === 'resource-form') {
    event.preventDefault();
    try {
      await saveResource(event.target);
    } catch (error) {
      toast(error.message, 'error');
    }
  }
  if (event.target.id === 'admin-form') {
    event.preventDefault();
    const body = Object.fromEntries(new FormData(event.target));
    try {
      await api('/api/v1/admin/admins', { method: 'POST', body: JSON.stringify(body) });
      $('#modal-root').innerHTML = '';
      toast('Acesso administrativo criado.');
      await renderAdmins();
    } catch (error) {
      toast(error.message, 'error');
    }
  }
  if (event.target.id === 'admin-edit-form') {
    event.preventDefault();
    const form = event.target;
    const body = Object.fromEntries(new FormData(form));
    body.active = $('[name="active"]', form).checked;
    try {
      await api(`/api/v1/admin/admins/${form.dataset.id}`, { method: 'PATCH', body: JSON.stringify(body) });
      $('#modal-root').innerHTML = '';
      toast('Acesso atualizado.');
      await renderAdmins();
    } catch (error) {
      toast(error.message, 'error');
    }
  }
  if (event.target.id === 'password-form') {
    event.preventDefault();
    const body = Object.fromEntries(new FormData(event.target));
    try {
      const result = await api('/api/v1/admin/password/change', { method: 'POST', body: JSON.stringify(body) });
      $('#modal-root').innerHTML = '';
      toast(result.message);
    } catch (error) {
      toast(error.message, 'error');
    }
  }
});

// Janelas (modais) acessíveis: toda .modal-card vira um diálogo com nome, o foco entra nela ao abrir,
// Esc fecha e, ao fechar, o foco volta para o botão que abriu.
let modalOpener = null;
function prepareModal(card) {
  card.setAttribute('role', 'dialog');
  card.setAttribute('aria-modal', 'true');
  if (!card.hasAttribute('tabindex')) card.setAttribute('tabindex', '-1');
  const title = card.querySelector('h2');
  if (title) {
    title.id ||= `modal-title-${Date.now()}`;
    card.setAttribute('aria-labelledby', title.id);
  }
  card.querySelectorAll('.modal-close').forEach((close) => close.setAttribute('aria-label', 'Fechar'));
  const first = card.querySelector('input:not([type=hidden]):not([readonly]), select, textarea, button:not(.modal-close)');
  (first || card).focus({ preventScroll: true });
}
new MutationObserver(() => {
  const card = $('#modal-root .modal-card');
  if (card && !card.hasAttribute('role')) {
    if (!modalOpener) modalOpener = document.activeElement;
    prepareModal(card);
  } else if (!card && modalOpener) {
    if (document.contains(modalOpener)) modalOpener.focus({ preventScroll: true });
    modalOpener = null;
  }
}).observe($('#modal-root'), { childList: true, subtree: true });
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && $('#modal-root .modal-card')) $('#modal-root').innerHTML = '';
});

async function boot() {
  const params = new URLSearchParams(location.search);
  if (params.has('reset')) {
    showRecovery('reset');
    return;
  }
  try {
    const result = await api('/api/v1/admin/me');
    session.csrf = result.csrfToken;
    showApp(result.admin);
  } catch {
    showLogin();
  }
}
boot();
