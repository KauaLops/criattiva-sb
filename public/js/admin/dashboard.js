// Painel: dashboard com indicadores e atividade recente.
// Os arquivos de public/js/admin/ são scripts comuns carregados em ordem pelo HTML e compartilham o escopo global.

async function renderDashboard() {
  main.innerHTML = '<div class="loading-state"><span class="spinner"></span>Carregando indicadores…</div>';
  try {
    const data = await api('/api/v1/admin/dashboard');
    const m = data.metrics;
    const metrics = [
      ['Faturamento recebido', formatMoney(m.revenue), 'Pagamentos confirmados', '↗'],
      [
        'Pedidos recebidos',
        m.orders,
        `${m.pendingOrders} aguardando atendimento · ${m.awaitingPayments || 0} aguardando pagamento`,
        '▣',
      ],
      ['Produtos ativos', m.products, `${m.unavailable} indisponíveis · ${m.saleProducts} em promoção`, '▧'],
      ['Clientes cadastrados', m.customers, 'Base de clientes da loja', '♙'],
      ['Novidades publicadas', m.news, 'Conteúdo visível na loja', '✳'],
      ['Novos orçamentos', m.quoteRequests, 'Solicitações aguardando retorno', '✉'],
    ];
    const max = Math.max(1, ...data.chart.map((item) => Number(item.revenue || 0)));
    const chart = data.chart.length
      ? data.chart
          .map(
            (item) =>
              `<div class="chart-column" title="${formatMoney(item.revenue)}"><div class="chart-bar" style="height:${Math.max(4, (Number(item.revenue) / max) * 100)}%"></div><span class="chart-day">${new Intl.DateTimeFormat('pt-BR', { weekday: 'short' }).format(new Date(`${item.day}T12:00:00`)).replace('.', '')}</span></div>`,
          )
          .join('')
      : '<div class="empty-note">As vendas dos últimos dias aparecerão aqui.</div>';
    const activities = data.activity.length
      ? data.activity
          .map(
            (item) =>
              `<div class="activity-item"><i class="activity-dot"></i><div class="activity-copy"><b>${esc(activityText(item))}</b><small>${esc(item.actor_email)} · ${formatDate(item.created_at, true)}</small></div></div>`,
          )
          .join('')
      : '<div class="empty-note">As atividades administrativas aparecerão aqui.</div>';
    main.innerHTML = `${head('Dashboard', 'Acompanhe os principais números da sua loja hoje.')}<section class="metric-grid">${metrics.map((item, index) => `<article class="metric-card"><div class="metric-top"><span>${item[0]}</span><span class="metric-icon">${item[3]}</span></div><div class="metric-value">${item[1]}</div><div class="metric-foot">${item[2]}</div></article>`).join('')}</section><section class="dashboard-grid"><article class="panel"><div class="panel-head"><div><h2>Visão de vendas</h2><p>Faturamento confirmado nos últimos 7 dias</p></div><span class="status-pill good">7 dias</span></div><div class="chart-wrap"><div class="chart">${chart}</div><div class="chart-legend"><i></i>Faturamento confirmado</div></div></article><article class="panel"><div class="panel-head"><div><h2>Atividade recente</h2><p>Últimas ações no painel administrativo</p></div></div><div class="activity-list">${activities}</div></article></section>`;
  } catch (error) {
    main.innerHTML = `<div class="empty-table"><h3>Não foi possível carregar o painel</h3><p>${esc(error.message)}</p><button class="button button-secondary" data-reload-dashboard>Atualizar</button></div>`;
  }
}
function activityText(item) {
  const verbs = {
    create: 'criou',
    update: 'atualizou',
    soft_delete: 'moveu para a lixeira',
    restore: 'restaurou',
    login: 'entrou no painel',
    logout: 'encerrou a sessão',
    upload: 'enviou uma imagem',
    login_failed: 'falha de acesso',
  };
  const entities = {
    products: 'produto',
    categories: 'categoria',
    news: 'novidade',
    banners: 'banner',
    pages: 'página',
    orders: 'pedido',
    quote_requests: 'orçamento',
    reviews: 'avaliação',
    policies: 'política',
    setting: 'configuração',
    admin: 'administrador',
    media: 'imagem',
  };
  return `${verbs[item.action] || item.action} ${entities[item.entity] || item.entity}${item.entity_id && !['login', 'logout', 'login_failed'].includes(item.action) ? ` · ${String(item.entity_id).slice(0, 8)}` : ''}`;
}
