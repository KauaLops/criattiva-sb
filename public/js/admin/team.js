// Painel: equipe administrativa e registro de auditoria.
// Os arquivos de public/js/admin/ são scripts comuns carregados em ordem pelo HTML e compartilham o escopo global.

async function renderAdmins() {
  main.innerHTML = '<div class="loading-state"><span class="spinner"></span>Carregando administradores…</div>';
  try {
    const rows = await api('/api/v1/admin/admins');
    currentAdmins = rows;
    main.innerHTML = `${head('Administradores', 'Gerencie os acessos da equipe. O primeiro administrador é criado pela configuração segura do servidor.', button('＋ Adicionar administrador', 'data-add-admin'))}<div class="settings-note">Administradores de conteúdo editam novidades, banners, páginas e políticas. Administradores de vendas cuidam de catálogo, pedidos e clientes. Só a conta principal pode gerenciar estes acessos.</div><div class="table-panel"><div class="table-scroll"><table><thead><tr><th>Nome</th><th>E-mail</th><th>Perfil</th><th>Status</th><th>Criado em</th><th class="table-actions-head">Ações</th></tr></thead><tbody>${rows.map((row) => `<tr><td><strong>${esc(row.name)}</strong></td><td>${esc(row.email)}</td><td>${esc(roleLabels[row.role] || row.role)}</td><td><span class="status-pill ${row.active ? 'good' : 'bad'}">${row.active ? 'Ativo' : 'Desativado'}</span></td><td>${formatDate(row.created_at)}</td><td><div class="row-actions">${row.role === 'principal' ? '<span class="field-hint">Acesso principal</span>' : `<button class="button button-small button-secondary" data-edit-admin="${esc(row.id)}">Gerenciar acesso</button>`}</div></td></tr>`).join('')}</tbody></table></div></div>`;
  } catch (error) {
    main.innerHTML = `<div class="empty-table"><h3>Não foi possível carregar os administradores</h3><p>${esc(error.message)}</p></div>`;
  }
}
function openAdminModal() {
  $('#modal-root').innerHTML =
    `<div class="modal-backdrop"><section class="modal-card compact"><div class="modal-head"><div><h2>Novo administrador</h2><p>Convide uma pessoa da equipe com acesso limitado.</p></div><button class="modal-close" data-close-modal>×</button></div><form id="admin-form"><div class="modal-body"><div class="form-grid"><div class="field-group full"><label>Nome completo *</label><input class="field-control" name="name" required></div><div class="field-group full"><label>E-mail *</label><input class="field-control" type="email" name="email" required></div><div class="field-group full"><label>Perfil *</label><select class="field-control" name="role"><option value="conteudo">Administrador de conteúdo</option><option value="vendas">Administrador de vendas</option></select></div><div class="field-group full"><label>Senha inicial (mínimo 12 caracteres) *</label><input class="field-control" name="password" type="password" minlength="12" required autocomplete="new-password"></div></div></div><div class="modal-foot"><button class="button button-secondary" type="button" data-close-modal>Cancelar</button><button class="button button-primary">Criar acesso</button></div></form></section></div>`;
}
function openAdminEditModal(id) {
  const row = currentAdmins.find((admin) => admin.id === id);
  if (!row) return;
  $('#modal-root').innerHTML =
    `<div class="modal-backdrop"><section class="modal-card compact"><div class="modal-head"><div><h2>Gerenciar acesso</h2><p>${esc(row.name)} · ${esc(row.email)}</p></div><button class="modal-close" data-close-modal>×</button></div><form id="admin-edit-form" data-id="${esc(row.id)}"><div class="modal-body"><div class="form-grid"><div class="field-group full"><label>Perfil</label><select class="field-control" name="role"><option value="conteudo" ${row.role === 'conteudo' ? 'selected' : ''}>Administrador de conteúdo</option><option value="vendas" ${row.role === 'vendas' ? 'selected' : ''}>Administrador de vendas</option></select></div><label class="check-field field-group full"><input type="checkbox" name="active" ${row.active ? 'checked' : ''}><span>Acesso ativo</span></label><p class="field-hint full">Desativar o acesso encerra todas as sessões abertas desse administrador.</p></div></div><div class="modal-foot"><button class="button button-danger" type="button" data-revoke-admin="${esc(row.id)}">Encerrar sessões</button><button class="button button-secondary" type="button" data-close-modal>Cancelar</button><button class="button button-primary">Salvar</button></div></form></section></div>`;
}
async function renderAudit() {
  main.innerHTML = '<div class="loading-state"><span class="spinner"></span>Carregando histórico…</div>';
  try {
    const rows = await api('/api/v1/admin/audit');
    main.innerHTML = `${head('Histórico de atividades', 'Registro das alterações, acessos e operações administrativas.')}<div class="table-panel"><div class="table-tools"><span class="field-hint">${rows.length} atividades recentes</span><input class="search-box" id="audit-search" type="search" placeholder="Buscar e-mail, operação ou seção…"></div><div class="table-scroll"><table><thead><tr><th>Data e hora</th><th>Responsável</th><th>Operação</th><th>Seção</th><th>Registro</th><th>Resultado</th></tr></thead><tbody id="audit-rows">${rows.map((row) => auditRow(row)).join('')}</tbody></table></div></div>`;
    $('#audit-search').addEventListener('input', (event) => {
      const q = event.target.value.toLocaleLowerCase('pt-BR');
      $('#audit-rows').innerHTML = rows
        .filter((row) => JSON.stringify(row).toLocaleLowerCase('pt-BR').includes(q))
        .map(auditRow)
        .join('');
    });
  } catch (error) {
    main.innerHTML = `<div class="empty-table"><h3>Não foi possível carregar o histórico</h3><p>${esc(error.message)}</p></div>`;
  }
}
function auditRow(row) {
  return `<tr><td>${formatDate(row.created_at, true)}</td><td>${esc(row.actor_email)}</td><td>${esc(row.action)}</td><td>${esc(row.entity)}</td><td>${esc(row.entity_id || '—')}</td><td><span class="status-pill ${row.result === 'success' ? 'good' : 'bad'}">${esc(row.result)}</span></td></tr>`;
}
