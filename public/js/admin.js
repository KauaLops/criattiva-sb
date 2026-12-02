const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const main = $('#main-content');
let session = { admin: null, csrf: '' };
let activeResource = '';
let ordersRefreshTimer = null;
let categories = [];
let currentSettings = {};
let currentRows = [];
let currentAdmins = [];
let currentTrashResource = '';
const PER_PAGE = 20;
let listState = { resource: '', page: 1, q: '', filters: {}, total: 0, pages: 1 };
let listRequest = 0;
let searchTimer = null;
// Filtros exibidos acima de cada lista. Valores simples usam o rótulo de statusLabel().
const listFilters = {
  orders: [['status','Andamento',['aguardando_pagamento','recebido','em_producao','enviado','concluido','cancelado']],['payment_status','Pagamento',['pendente','pago','reembolsado']]],
  quote_requests: [['status','Situação',['nova','em_atendimento','respondida','concluida','arquivada']]],
  products: [['active','Situação',[['true','Ativos'],['false','Inativos']]],['featured','Destaque',[['true','Em destaque'],['false','Sem destaque']]]],
  categories: [['active','Situação',[['true','Ativas'],['false','Inativas']]]],
  banners: [['active','Situação',[['true','Ativos'],['false','Inativos']]]],
  news: [['status','Situação',['draft','scheduled','published']]],
  pages: [['status','Situação',['draft','published']]],
  reviews: [['approved','Moderação',[['true','Aprovadas'],['false','Aguardando aprovação']]]],
};

const roleLabels = { principal: 'Administrador principal', conteudo: 'Administrador de conteúdo', vendas: 'Administrador de vendas' };
const sectionInfo = {
  products: ['Produtos', 'Organize seu catálogo, preços, estoque e produtos em destaque.', 'produto'],
  categories: ['Categorias', 'Agrupe seus produtos para deixar a loja fácil de explorar.', 'categoria'],
  news: ['Gerenciar novidades', 'Publique lançamentos, coleções e notícias da marca.', 'novidade'],
  banners: ['Banners e campanhas', 'Programe campanhas e organize a vitrine da página inicial.', 'banner'],
  pages: ['Páginas institucionais', 'Edite as páginas públicas e crie novas páginas para sua loja.', 'página'],
  policies: ['Termos e políticas', 'Mantenha os textos legais da loja atualizados com histórico de versões.', 'política'],
  orders: ['Pedidos', 'Acompanhe o atendimento, pagamento e andamento dos pedidos.', 'pedido'],
  quote_requests: ['Solicitações de orçamento', 'Acompanhe os pedidos de orçamento recebidos pela loja.', 'solicitação'],
  customers: ['Clientes', 'Consulte os dados de contato e relacionamento com seus clientes.', 'cliente'],
  reviews: ['Avaliações', 'Modere comentários e escolha avaliações para destacar na loja.', 'avaliação']
};
const configs = {
  products: { create: true, columns: [['title','Produto'],['category_name','Categoria'],['price','Preço'],['stock','Estoque'],['active','Visibilidade']], fields: [
    ['title','Nome do produto','text',true],['slug','Endereço curto (slug)','text',true],['category_id','Categoria','category'],['description','Descrição','textarea'],['price','Preço (R$)','number',true],['compare_at_price','Preço anterior (opcional)','number'],['stock','Quantidade em estoque','number'],['made_to_order','Feito sob encomenda','boolean'],['custom_options','Opções de personalização','options'],['images','Imagens do produto','images'],['featured','Destaque na página inicial','boolean'],['active','Produto visível na loja','boolean']
  ]},
  categories: { create: true, columns: [['name','Categoria'],['slug','Slug'],['sort_order','Ordem'],['active','Visível']], fields: [['name','Nome','text',true],['slug','Slug','text',true],['description','Descrição','textarea'],['sort_order','Ordem de exibição','number'],['active','Categoria visível','boolean']] },
  news: { create: true, columns: [['title','Novidade'],['category','Categoria'],['status','Publicação'],['publish_at','Data de publicação'],['featured','Destaque']], fields: [['title','Título','text',true],['slug','Slug','text',true],['excerpt','Resumo','textarea'],['body','Texto da novidade','textarea'],['category','Categoria da novidade','text'],['image_url','Imagem de capa','image'],['video_url','Link de vídeo','url'],['status','Status','select',[['draft','Rascunho'],['scheduled','Agendada'],['published','Publicada']]],['publish_at','Data e hora para publicação','datetime'],['featured','Destacar na página inicial','boolean']] },
  banners: { create: true, columns: [['title','Banner'],['placement','Local'],['active','Ativo'],['sort_order','Ordem']], fields: [['title','Título','text',true],['description','Descrição','textarea'],['image_url','Imagem do banner','image'],['button_text','Texto do botão','text'],['button_url','Link do botão','url'],['placement','Local de exibição','text'],['sort_order','Ordem de exibição','number'],['starts_at','Início da campanha','datetime'],['ends_at','Fim da campanha','datetime'],['active','Campanha ativa','boolean']] },
  pages: { create: true, columns: [['title','Página'],['slug','Slug'],['status','Status']], fields: [['title','Título da página','text',true],['slug','Slug do endereço','text',true],['content','Conteúdo','textarea'],['image_url','Imagem de capa','image'],['status','Status','select',[['draft','Rascunho'],['published','Publicada']]]], noDelete: false },
  policies: { create: false, noDelete: true, columns: [['title','Política'],['policy_key','Identificador'],['updated_at','Última atualização']], fields: [['policy_key','Identificador','text',true],['title','Título','text',true],['content','Conteúdo','textarea',true]] },
  orders: { create: false, noDelete: true, columns: [['order_number','Pedido'],['customer_name','Cliente'],['total','Total'],['payment_method','Forma de pagamento'],['payment_status','Status do pagamento'],['status','Andamento']], fields: [['status','Status do pedido','select',[['aguardando_pagamento','Aguardando Pix'],['recebido','Recebido'],['em_producao','Em produção'],['enviado','Enviado'],['concluido','Concluído'],['cancelado','Cancelado']]],['payment_status','Pagamento','select',[['pendente','Pendente'],['pago','Pago'],['reembolsado','Reembolsado']]],['notes','Observação administrativa','textarea']] },
  quote_requests: { create: false, noDelete: false, columns: [['name','Solicitante'],['email','E-mail'],['phone','Telefone'],['status','Status']], fields: [['status','Status','select',[['nova','Nova'],['em_atendimento','Em atendimento'],['respondida','Respondida'],['concluida','Concluída'],['arquivada','Arquivada']]],['admin_notes','Observações internas','textarea']] },
  customers: { create: true, columns: [['name','Cliente'],['email','E-mail'],['phone','Telefone'],['created_at','Cadastro']], fields: [['name','Nome completo','text',true],['email','E-mail','email',true],['phone','Telefone','text'],['address','Endereço','address']] },
  reviews: { create: false, noDelete: false, columns: [['customer_name','Cliente'],['rating','Nota'],['comment','Comentário'],['approved','Aprovada'],['featured','Destaque']], fields: [['approved','Publicar avaliação','boolean'],['featured','Destacar na loja','boolean']] }
};
const settingsSchemas = {
  company: { title: 'Informações comerciais', desc: 'Dados de contato e identificação da empresa.', fields: [['name','Nome da empresa','text'],['cnpj','CNPJ','text'],['address','Endereço comercial','text'],['phone','Telefone','text'],['whatsapp','WhatsApp','text'],['email','E-mail','email'],['instagram','Instagram','text'],['hours','Horário de atendimento','text']] },
  branding: { title: 'Identidade visual', desc: 'Personalize logotipo e cores aplicadas à loja.', fields: [['logo','Logotipo (URL)','image'],['favicon','Favicon (URL)','image'],['primaryColor','Cor principal','color'],['secondaryColor','Cor secundária','color'],['backgroundColor','Cor de fundo','color']] },
  home: { title: 'Página inicial', desc: 'Textos, chamada principal, seções e ordem da vitrine.', fields: [['title','Título principal','text'],['description','Descrição principal','textarea'],['buttonText','Texto do botão principal','text'],['buttonUrl','Link do botão principal','text'],['productsTitle','Título da seção de produtos','text'],['productsDescription','Descrição da seção de produtos','textarea'],['newsTitle','Título da seção de novidades','text'],['newsDescription','Descrição da seção de novidades','textarea'],['aboutTitle','Título da seção institucional','text'],['promoTitle','Título da chamada para orçamento','text'],['promoDescription','Descrição da chamada para orçamento','textarea'],['quoteTitle','Título do formulário de orçamento','text'],['quoteDescription','Descrição do formulário de orçamento','textarea'],['showProducts','Exibir produtos','boolean'],['showNews','Exibir novidades','boolean'],['showAbout','Exibir seção institucional','boolean'],['showReviews','Exibir carrossel de produtos','boolean'],['showQuote','Exibir seção de orçamento','boolean']] },
  footer: { title: 'Rodapé da loja', desc: 'Informações que aparecem no final das páginas.', fields: [['about','Texto institucional','textarea'],['paymentMethods','Formas de pagamento','text'],['shipping','Informações de entrega','text']] },
  maintenance: { title: 'Aviso de manutenção', desc: 'Ative uma mensagem temporária para visitantes.', fields: [['enabled','Ativar modo de manutenção','boolean'],['message','Mensagem aos visitantes','textarea']] },
  seo: { title: 'SEO e compartilhamento', desc: 'Informações básicas para buscadores e redes sociais.', fields: [['title','Título da loja','text'],['description','Descrição','textarea']] },
  header_menu: { title: 'Menu do cabeçalho', desc: 'Adicione links e organize a ordem em que aparecem na loja.', builder: 'menu' },
  payments: { title: 'Formas de pagamento', desc: 'Escolha as opções do checkout e configure os dados da chave Pix da loja.', builder: 'methods' },
  shipping: { title: 'Modalidades de entrega', desc: 'Cadastre o CEP de origem e configure entrega com frete automático ou retirada.', builder: 'methods' },
  automessages: { title: 'Mensagens automáticas', desc: 'Personalize a confirmação apresentada após o envio de um pedido.', builder: 'messages' }
};
const homeSectionNames={products:'Produtos',promo:'Chamada para orçamento',news:'Novidades',about:'Sobre a marca',reviews:'Carrossel de produtos',quote:'Formulário de orçamento'};

function esc(value) { return String(value ?? '').replace(/[&<>"']/g, char => ({ '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;' })[char]); }
function safeImage(value) {
  const url=String(value||'').trim();
  if(url.startsWith('/')&&!url.startsWith('//'))return url;
  try { const parsed=new URL(url); return ['http:','https:'].includes(parsed.protocol)?parsed.href:''; }
  catch { return ''; }
}
function formatMoney(value) { return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(Number(value || 0)); }
function formatDate(value, time = false) { if (!value) return '—'; const date = new Date(value); if (Number.isNaN(date.getTime())) return '—'; return new Intl.DateTimeFormat('pt-BR', time ? { dateStyle:'short', timeStyle:'short' } : { dateStyle:'short' }).format(date); }
function toast(message, type = 'success') { const node = document.createElement('div'); node.className = `toast ${type}`; node.textContent = message; $('#toast-root').append(node); setTimeout(() => node.remove(), 3400); }
async function api(url, options = {}) {
  const method = (options.method || 'GET').toUpperCase();
  const headers = new Headers(options.headers || {});
  if (options.body && !(options.body instanceof FormData)) headers.set('Content-Type', 'application/json');
  if (session.csrf && !['GET','HEAD'].includes(method)) headers.set('x-csrf-token', session.csrf);
  const response = await fetch(url, { ...options, method, headers, credentials: 'same-origin' });
  const data = response.status === 204 ? null : await response.json().catch(() => ({}));
  if (!response.ok) { if (response.status === 401 && session.admin) showLogin(); throw new Error(data?.error || data?.detail || 'Não foi possível concluir a solicitação.'); }
  return data;
}
function showLogin() { session = { admin:null, csrf:'' }; $('#admin-app').classList.add('hidden'); $('#auth-screen').classList.remove('hidden'); }
function showApp(admin) {
  session.admin = admin;
  $('#auth-screen').classList.add('hidden'); $('#admin-app').classList.remove('hidden');
  $('#user-name').textContent = admin.name; $('#user-role').textContent = roleLabels[admin.role] || 'Equipe';
  $('#avatar').textContent = (admin.name || 'C').trim().charAt(0).toUpperCase();
  $$('[data-cap]').forEach(button => { button.classList.toggle('hidden', !can(button.dataset.cap)); });
  $('#main-content').innerHTML = '<div class="loading-state"><span class="spinner"></span>Carregando painel…</div>';
  navigate('dashboard');
}
function can(capability) { const role = session.admin?.role; return role === 'principal' || (role === 'conteudo' && ['dashboard','news','banners','pages','policies'].includes(capability)) || (role === 'vendas' && ['dashboard','products','categories','orders','quote_requests','customers','reviews'].includes(capability)); }
function labelPage(page) { return ({ dashboard:'Dashboard',settings:'Configurações da loja',admins:'Administradores',audit:'Histórico de atividades',trash:'Lixeira' })[page] || sectionInfo[page]?.[0] || page; }
async function navigate(page) {
  if (page !== 'dashboard' && !['settings','admins','audit','trash'].includes(page) && !configs[page]) return;
  const nav = $(`.nav-item[data-page="${CSS.escape(page)}"]`);
  if (nav?.dataset.cap && !can(nav.dataset.cap)) { toast('Seu perfil não tem acesso a esta área.', 'error'); return; }
  $$('.nav-item').forEach(item => item.classList.toggle('active', item.dataset.page === page));
  $('#page-crumb').textContent = labelPage(page);
  $('#sidebar').classList.remove('open'); $('#mobile-scrim').classList.remove('show');
  if (page === 'dashboard') return renderDashboard();
  if (page === 'settings') return renderSettings();
  if (page === 'admins') return renderAdmins();
  if (page === 'audit') return renderAudit();
  if (page === 'trash') return renderTrash();
  renderResource(page);
}
function head(title, description, action = '') { return `<div class="page-head"><div><span class="eyebrow">CRIATTIVA.SB · PAINEL</span><h1>${esc(title)}</h1><p>${esc(description)}</p></div>${action ? `<div class="page-head-actions">${action}</div>` : ''}</div>`; }
function button(text, attrs = '', cls = 'button button-primary') { return `<button class="${cls}" ${attrs}>${text}</button>`; }

async function renderDashboard() {
  main.innerHTML = '<div class="loading-state"><span class="spinner"></span>Carregando indicadores…</div>';
  try {
    const data = await api('/api/v1/admin/dashboard');
    const m = data.metrics;
    const metrics = [
      ['Faturamento recebido',formatMoney(m.revenue),'Pagamentos confirmados','↗'],
      ['Pedidos recebidos',m.orders,`${m.pendingOrders} aguardando atendimento · ${m.awaitingPayments||0} aguardando Pix`,'▣'],
      ['Produtos ativos',m.products,`${m.unavailable} indisponíveis · ${m.saleProducts} em promoção`,'▧'],
      ['Clientes cadastrados',m.customers,'Base de clientes da loja','♙'],
      ['Novidades publicadas',m.news,'Conteúdo visível na loja','✳'],
      ['Novos orçamentos',m.quoteRequests,'Solicitações aguardando retorno','✉']
    ];
    const max = Math.max(1,...data.chart.map(item => Number(item.revenue || 0)));
    const chart = data.chart.length ? data.chart.map(item => `<div class="chart-column" title="${formatMoney(item.revenue)}"><div class="chart-bar" style="height:${Math.max(4,Number(item.revenue)/max*100)}%"></div><span class="chart-day">${new Intl.DateTimeFormat('pt-BR',{weekday:'short'}).format(new Date(`${item.day}T12:00:00`)).replace('.','')}</span></div>`).join('') : '<div class="empty-note">As vendas dos últimos dias aparecerão aqui.</div>';
    const activities = data.activity.length ? data.activity.map(item => `<div class="activity-item"><i class="activity-dot"></i><div class="activity-copy"><b>${esc(activityText(item))}</b><small>${esc(item.actor_email)} · ${formatDate(item.created_at,true)}</small></div></div>`).join('') : '<div class="empty-note">As atividades administrativas aparecerão aqui.</div>';
    main.innerHTML = `${head('Dashboard','Acompanhe os principais números da sua loja hoje.')}<section class="metric-grid">${metrics.map((item,index)=>`<article class="metric-card"><div class="metric-top"><span>${item[0]}</span><span class="metric-icon">${item[3]}</span></div><div class="metric-value">${item[1]}</div><div class="metric-foot">${item[2]}</div></article>`).join('')}</section><section class="dashboard-grid"><article class="panel"><div class="panel-head"><div><h2>Visão de vendas</h2><p>Faturamento confirmado nos últimos 7 dias</p></div><span class="status-pill good">7 dias</span></div><div class="chart-wrap"><div class="chart">${chart}</div><div class="chart-legend"><i></i>Faturamento confirmado</div></div></article><article class="panel"><div class="panel-head"><div><h2>Atividade recente</h2><p>Últimas ações no painel administrativo</p></div></div><div class="activity-list">${activities}</div></article></section>`;
  } catch (error) { main.innerHTML = `<div class="empty-table"><h3>Não foi possível carregar o painel</h3><p>${esc(error.message)}</p><button class="button button-secondary" data-reload-dashboard>Atualizar</button></div>`; }
}
function activityText(item) {
  const verbs = { create:'criou', update:'atualizou', soft_delete:'moveu para a lixeira', restore:'restaurou', login:'entrou no painel', logout:'encerrou a sessão', upload:'enviou uma imagem', login_failed:'falha de acesso' };
  const entities = { products:'produto', categories:'categoria', news:'novidade', banners:'banner', pages:'página', orders:'pedido', quote_requests:'orçamento', reviews:'avaliação', policies:'política', setting:'configuração', admin:'administrador', media:'imagem' };
  return `${verbs[item.action] || item.action} ${entities[item.entity] || item.entity}${item.entity_id && !['login','logout','login_failed'].includes(item.action) ? ` · ${String(item.entity_id).slice(0,8)}` : ''}`;
}

async function renderResource(resource, keepState = false) {
  if(ordersRefreshTimer){clearInterval(ordersRefreshTimer);ordersRefreshTimer=null;}
  clearTimeout(searchTimer);
  if (!keepState || listState.resource !== resource) listState = { resource, page: 1, q: '', filters: {}, total: 0, pages: 1 };
  activeResource = resource;
  const cfg = configs[resource];
  const [title, description, noun] = sectionInfo[resource];
  const add = cfg.create ? button(`＋ Adicionar ${noun}`, `data-create="${resource}"`) : '';
  main.innerHTML = `${head(title,description,add)}<div class="table-panel"><div class="table-tools"><span class="field-hint" id="table-count" aria-live="polite">Carregando registros…</span><div class="table-filters">${filterControls(resource)}<input class="search-box" type="search" id="table-search" aria-label="Buscar ${esc(noun)}" placeholder="Buscar ${esc(noun)}…" value="${esc(listState.q)}"></div></div><div class="table-scroll" id="table-container"></div><nav class="table-pager" id="table-pager" aria-label="Paginação"></nav></div>`;
  try {
    if (resource === 'products') { try { categories = await api('/api/v1/admin/categories'); } catch { categories = []; } }
    await loadPage();
    if(resource==='orders')ordersRefreshTimer=setInterval(async()=>{
      if(activeResource!=='orders'||$('#modal-root')?.innerHTML.trim())return;
      try{await loadPage();}catch{}
    },10000);
  } catch (error) { showListError(error); }
}
function filterControls(resource) {
  return (listFilters[resource] || []).map(([name,label,options])=>`<select class="search-box" data-list-filter="${esc(name)}" aria-label="${esc(label)}"><option value="">${esc(label)}: todos</option>${options.map(option=>{const [value,text]=Array.isArray(option)?option:[option,statusLabel(option)];return `<option value="${esc(value)}"${listState.filters[name]===value?' selected':''}>${esc(text)}</option>`;}).join('')}</select>`).join('');
}
function hasListFilter() { return Boolean(listState.q) || Object.values(listState.filters).some(value => value !== ''); }
// Busca uma página na API. Respostas antigas (de uma busca já substituída) são descartadas.
async function loadPage() {
  const resource = listState.resource;
  const ticket = ++listRequest;
  const params = new URLSearchParams({ page: String(listState.page), per_page: String(PER_PAGE) });
  if (listState.q) params.set('q', listState.q);
  for (const [name, value] of Object.entries(listState.filters)) if (value !== '') params.set(name, value);
  const data = await api(`/api/v1/admin/${resource}?${params}`);
  if (ticket !== listRequest || resource !== activeResource) return;
  if (data.total && data.page > data.pages) { listState.page = data.pages; return loadPage(); }
  Object.assign(listState, { page: data.page, total: data.total, pages: data.pages });
  currentRows = data.items;
  drawTable(resource, currentRows);
  drawPager();
}
function showListError(error) { const container=$('#table-container'); if(container)container.innerHTML = `<div class="empty-table"><h3>Não foi possível carregar os registros</h3><p>${esc(error.message)}</p></div>`; }
async function reloadList() { try { await loadPage(); } catch (error) { toast(error.message,'error'); } }
function drawPager() {
  const pager = $('#table-pager'); if (!pager) return;
  const { page, pages } = listState;
  pager.innerHTML = pages > 1 ? `<button class="button button-small button-secondary" data-list-page="${page-1}"${page<=1?' disabled':''}>‹ Anterior</button><span class="field-hint">Página ${page} de ${pages}</span><button class="button button-small button-secondary" data-list-page="${page+1}"${page>=pages?' disabled':''}>Próxima ›</button>` : '';
}
function fieldDisplay(resource, row, field) {
  let value = row[field];
  if (field === 'category_name') value = categories.find(category => category.id === row.category_id)?.name || '—';
  if (['price','total','compare_at_price'].includes(field)) return formatMoney(value);
  if (['created_at','updated_at','publish_at','starts_at','ends_at'].includes(field)) return formatDate(value);
  if (['active','approved','featured'].includes(field)) return `<span class="status-pill ${value ? 'good' : 'warning'}">${value ? 'Sim' : 'Não'}</span>`;
  if (field === 'status' || field === 'payment_status') return `<span class="status-pill ${statusClass(value)}">${esc(statusLabel(value))}</span>`;
  if (field === 'rating') return `<span style="color:#d69237">${'★'.repeat(Number(value)||0)}${'☆'.repeat(5-(Number(value)||0))}</span>`;
  if (field === 'stock' && Number(value) === 0) return '<span class="status-pill bad">Sem estoque</span>';
  if (field === 'comment' || field === 'description' || field === 'email') return `<span title="${esc(value)}">${esc(String(value || '—').slice(0,64))}${String(value || '').length > 64 ? '…' : ''}</span>`;
  return `<strong>${esc(value ?? '—')}</strong>`;
}
function statusLabel(value) { return ({draft:'Rascunho',scheduled:'Agendada',published:'Publicada',aguardando_pagamento:'Aguardando Pix',recebido:'Recebido',em_producao:'Em produção',enviado:'Enviado',concluido:'Concluído',cancelado:'Cancelado',pendente:'Pendente',pago:'Pago',reembolsado:'Reembolsado',nova:'Nova',em_atendimento:'Em atendimento',respondida:'Respondida',arquivada:'Arquivada'})[value] || value || '—'; }
function statusClass(value) { return ['published','pago','concluido','respondida'].includes(value) ? 'good' : ['cancelado','reembolsado','arquivada'].includes(value) ? 'bad' : ['draft','scheduled','nova','recebido','aguardando_pagamento'].includes(value) ? 'warning' : ''; }
function drawTable(resource, rows) {
  const cfg = configs[resource];
  const filtered = hasListFilter();
  const count = $('#table-count'); if (count) count.textContent = `${listState.total} ${listState.total === 1 ? 'registro' : 'registros'}`;
  const container = $('#table-container'); if (!container) return;
  if (!rows.length) { container.innerHTML = `<div class="empty-table"><div class="empty-icon">${resource==='products'?'▧':resource==='news'?'✳':'✧'}</div><h3>${filtered ? 'Nenhum resultado encontrado' : 'Ainda não há registros'}</h3><p>${filtered ? 'Experimente outro termo de busca ou outro filtro.' : 'Os registros que você adicionar aparecerão aqui.'}</p>${cfg.create && !filtered ? button(`＋ Adicionar ${sectionInfo[resource][2]}`,`data-create="${resource}"`):''}</div>`; return; }
  const columns = cfg.columns;
  container.innerHTML = `<table><thead><tr>${columns.map(c=>`<th>${esc(c[1])}</th>`).join('')}<th class="table-actions-head">Ações</th></tr></thead><tbody>${rows.map(row=>`<tr>${columns.map(([field])=>`<td>${fieldDisplay(resource,row,field)}</td>`).join('')}<td><div class="row-actions">${resource==='policies'?`<button class="button button-small button-secondary" data-versions="${esc(row.id)}">Versões</button>`:''}${resource==='products'?`<button class="button button-small button-secondary" data-duplicate="${esc(row.id)}">Duplicar</button>`:''}${resource==='orders'?`<button class="button button-small button-secondary" data-order-details="${esc(row.id)}">Detalhes</button>`:''}${resource==='customers'?`<button class="button button-small button-secondary" data-customer-orders="${esc(row.id)}">Compras</button>`:''}${cfg.create && resource!=='orders' && resource!=='reviews' ? `<button class="button button-small button-secondary" data-edit="${esc(row.id)}">Editar</button>` : cfg.fields.length ? `<button class="button button-small button-secondary" data-edit="${esc(row.id)}">Atualizar</button>`:''}${!cfg.noDelete && resource!=='orders'?`<button class="button button-small button-danger" data-delete="${esc(row.id)}" title="Mover para a lixeira">Excluir</button>`:''}</div></td></tr>`).join('')}</tbody></table>`;
}
function formatInputValue(type, value) {
  if (value == null) return '';
  if (type === 'json' || type === 'images') return JSON.stringify(value, null, 2);
  if (type === 'datetime' && value) { const date = new Date(value); if (!Number.isNaN(date.getTime())) return new Date(date.getTime()-date.getTimezoneOffset()*60000).toISOString().slice(0,16); }
  return String(value);
}
function renderField(field, row = {}) {
  const [key,label,type,requiredOrOptions] = field;
  let options = Array.isArray(requiredOrOptions) ? requiredOrOptions : null;
  const required = requiredOrOptions === true;
  const value = row[key];
  if (row.order_number && key === 'status') {
    const allowed = value==='aguardando_pagamento'?(row.payment_status==='pago'?['aguardando_pagamento','recebido','cancelado']:['aguardando_pagamento','cancelado']):({ recebido:['recebido','em_producao','cancelado'], em_producao:['em_producao','enviado','cancelado'], enviado:['enviado','concluido'], concluido:['concluido'], cancelado:['cancelado'] }[value] || [value]);
    options = options.filter(([option]) => allowed.includes(option));
  }
  if (row.order_number && key === 'payment_status') {
    const allowed = ({ pendente:['pendente','pago'], pago:['pago','reembolsado'], reembolsado:['reembolsado'] }[value] || [value]);
    options = options.filter(([option]) => allowed.includes(option));
  }
  const id = `field-${key}`;
  if (type === 'boolean') return `<label class="check-field field-group"><input type="checkbox" data-field="${key}" ${value === true || (value == null && ['active','approved'].includes(key)) ? 'checked' : ''}><span>${esc(label)}</span></label>`;
  let control = '';
  if (type === 'textarea') control = `<textarea class="field-control textarea" id="${id}" data-field="${key}" ${required?'required':''}>${esc(formatInputValue(type,value))}</textarea>`;
  else if (type === 'options') control = renderOptionBuilder(value);
  else if (type === 'address') control = renderAddressBuilder(value);
  else if (type === 'images') control = `<textarea class="field-control textarea" id="${id}" data-field="${key}" placeholder="Uma URL por linha">${esc(Array.isArray(value)?value.join('\n'):value||'')}</textarea><label class="button button-small button-secondary upload-button">Enviar imagens<input type="file" accept="image/png,image/jpeg,image/webp,image/gif" multiple data-upload-for="${key}"></label><span class="field-hint">Você pode usar uma URL por linha ou enviar arquivos. Os endereços ficam salvos no produto.</span>`;
  else if (type === 'select') control = `<select class="field-control" id="${id}" data-field="${key}" ${required?'required':''}>${options.map(([v,text])=>`<option value="${esc(v)}" ${String(value||'')===v?'selected':''}>${esc(text)}</option>`).join('')}</select>`;
  else if (type === 'category') control = `<select class="field-control" id="${id}" data-field="${key}"><option value="">Sem categoria</option>${categories.map(category=>`<option value="${esc(category.id)}" ${value===category.id?'selected':''}>${esc(category.name)}</option>`).join('')}</select>`;
  else if (type === 'image') control = `<div class="upload-row"><input class="field-control" id="${id}" data-field="${key}" data-image-url type="text" inputmode="url" value="${esc(value||'')}" placeholder="https://… ou /uploads/imagem.jpg"><label class="button button-small button-secondary upload-button">Enviar arquivo<input type="file" accept="image/png,image/jpeg,image/webp,image/gif" data-upload-for="${key}"></label></div><div class="image-preview" data-image-preview></div><span class="field-hint">Use o endereço direto do arquivo de imagem. Links de páginas do Google não são imagens; você também pode enviar uma foto do computador.</span>`;
  else control = `<input class="field-control" id="${id}" data-field="${key}" type="${type==='number'?'number':type==='datetime'?'datetime-local':type==='color'?'color':type}" value="${esc(formatInputValue(type,value))}" ${type==='number'?'step="0.01"':''} ${required?'required':''}>`;
  return `<div class="field-group ${['textarea','json','options','address','images'].includes(type)?'full':''}"><label for="${id}">${esc(label)}${required?' *':''}</label>${control}</div>`;
}
function renderOptionBuilder(value){const rows=Array.isArray(value)?value:[];return `<div class="option-builder" data-option-builder>${rows.map(option=>optionRow(option)).join('')}</div><button class="button button-small button-secondary" type="button" data-add-option>＋ Adicionar personalização</button><span class="field-hint">Ex.: cor, tamanho ou texto para gravar. Campos obrigatórios são solicitados ao cliente.</span>`;}
function optionRow(option={}){return `<div class="builder-row option-row"><div class="form-grid"><div class="field-group"><label>Nome da opção</label><input class="field-control" data-option-name value="${esc(option.name||'')}" placeholder="Ex.: Cor"></div><div class="field-group"><label>Tipo de resposta</label><select class="field-control" data-option-type><option value="text" ${option.type==='text'||!option.type?'selected':''}>Texto curto</option><option value="textarea" ${option.type==='textarea'?'selected':''}>Texto longo</option><option value="select" ${option.type==='select'?'selected':''}>Lista de opções</option></select></div><div class="field-group full option-choices ${option.type==='select'?'':'hidden'}"><label>Opções separadas por vírgula</label><input class="field-control" data-option-choices value="${esc(Array.isArray(option.options)?option.options.join(', '):'')}" placeholder="Azul, Rosa, Lilás"></div><label class="check-field field-group"><input type="checkbox" data-option-required ${option.required===false?'':'checked'}><span>Obrigatória</span></label><button class="button button-small button-danger" type="button" data-remove-option>Remover opção</button></div></div>`;}
function renderAddressBuilder(value={}){const address=value&&typeof value==='object'?value:{};return `<div class="form-grid address-builder" data-address-builder>${[['street','Rua / avenida'],['number','Número'],['zip','CEP'],['neighborhood','Bairro'],['city','Cidade'],['state','Estado / UF'],['complement','Complemento']].map(([key,label])=>`<div class="field-group"><label>${label}</label><input class="field-control" data-address-key="${key}" value="${esc(address[key]||'')}"></div>`).join('')}</div>`;}
function openResourceModal(resource, row = null) {
  const cfg = configs[resource];
  const title = row ? `Editar ${sectionInfo[resource][2]}` : `Adicionar ${sectionInfo[resource][2]}`;
  const fields = row && ['orders','quote_requests','reviews'].includes(resource) ? cfg.fields : cfg.fields;
  $('#modal-root').innerHTML = `<div class="modal-backdrop"><section class="modal-card"><div class="modal-head"><div><h2>${esc(title)}</h2><p>Preencha os campos e salve suas alterações.</p></div><button class="modal-close" data-close-modal aria-label="Fechar">×</button></div><form id="resource-form"><div class="modal-body"><div class="form-grid">${fields.map(field=>renderField(field,row||{})).join('')}</div></div><div class="modal-foot"><button type="button" class="button button-secondary" data-close-modal>Cancelar</button><button class="button button-primary" type="submit">Salvar alterações</button></div></form></section></div>`;
  $('#resource-form').dataset.resource = resource; $('#resource-form').dataset.id = row?.id || '';
  const slug=$('[data-field="slug"]',$('#resource-form'));if(slug)slug.dataset.manual=row?.slug?'true':'false';
  bindImagePreviews($('#resource-form'));
}
async function saveResource(form) {
  const resource = form.dataset.resource;
  const id = form.dataset.id;
  const payload = {};
    for (const field of $$('[data-field]',form)) {
    const key = field.dataset.field;
    if (field.type === 'checkbox') payload[key] = field.checked;
    else {
      let value = field.value.trim();
      if (field.type === 'number' && value === '') value = null;
      if(key==='images')value=value.split(/\r?\n/).map(item=>item.trim()).filter(Boolean);
      if (field.type === 'datetime-local' && value) value = new Date(value).toISOString();
      payload[key] = value;
    }
  }
  const options=$('[data-option-builder]',form);if(options)payload.custom_options=$$('.option-row',options).map(row=>{const type=$('[data-option-type]',row).value;const result={name:$('[data-option-name]',row).value.trim(),type,required:$('[data-option-required]',row).checked};if(type==='select')result.options=$('[data-option-choices]',row).value.split(',').map(item=>item.trim()).filter(Boolean);return result;}).filter(option=>option.name);
  const address=$('[data-address-builder]',form);if(address)payload.address=Object.fromEntries($$('[data-address-key]',address).map(input=>[input.dataset.addressKey,input.value.trim()]).filter(([,value])=>value));
  const route = `/api/v1/admin/${resource}${id?`/${encodeURIComponent(id)}`:''}`;
  await api(route,{method:id?'PUT':'POST',body:JSON.stringify(payload)});
  $('#modal-root').innerHTML = '';
  toast(id ? 'Alterações salvas.' : 'Registro criado.');
  await renderResource(resource,true);
}
async function deleteResource(resource,id) {
  if (!confirm('Mover este registro para a lixeira? Ele poderá ser restaurado depois.')) return;
  try { await api(`/api/v1/admin/${resource}/${encodeURIComponent(id)}`,{method:'DELETE'}); toast('Registro movido para a lixeira.'); await renderResource(resource,true); }
  catch (error) { toast(error.message,'error'); }
}
async function duplicateProduct(id) {
  const row=currentRows.find(item=>item.id===id);if(!row)return;
  const copy={};for(const [key] of configs.products.fields)if(Object.hasOwn(row,key))copy[key]=row[key];
  copy.title=`${row.title} (cópia)`;copy.slug=`${row.slug}-copia-${Math.random().toString(36).slice(2,7)}`;copy.featured=false;copy.active=false;
  try{await api('/api/v1/admin/products',{method:'POST',body:JSON.stringify(copy)});toast('Produto duplicado como rascunho inativo.');await renderResource('products',true);}catch(error){toast(error.message,'error');}
}
async function uploadFile(input) {
  const files = [...(input.files || [])];
  if (!files.length) return;
  const field = input.dataset.uploadFor;
  const form = new FormData();
  form.append('image',files[0]);
  try {
    const result = await api('/api/v1/admin/media',{method:'POST',body:form});
    const target = $(`[data-field="${CSS.escape(field)}"]`,input.closest('form'));
    if (input.multiple) {
      let images=target.value.split(/\r?\n/).map(item=>item.trim()).filter(Boolean);
      images.push(result.url); target.value=images.join('\n');
      for (const extra of files.slice(1)) { const another=new FormData(); another.append('image',extra); const next=await api('/api/v1/admin/media',{method:'POST',body:another}); images.push(next.url); target.value=images.join('\n'); }
    } else target.value=result.url;
    target.dispatchEvent(new Event('input',{bubbles:true}));
    toast(`${files.length} ${files.length===1?'imagem enviada':'imagens enviadas'}.`);
  } catch (error) { toast(error.message,'error'); }
  input.value='';
}

async function renderSettings() {
  main.innerHTML='<div class="loading-state"><span class="spinner"></span>Carregando configurações…</div>';
  try {
    const rows=await api('/api/v1/admin/settings'); currentSettings=Object.fromEntries(rows.map(row=>[row.key,row.value]));
    const cards=Object.entries(settingsSchemas).map(([key,schema])=>{
      const value=currentSettings[key]||{};
      const content=schema.builder?renderSettingsBuilder(key,value):schema.json?`<div class="field-group"><label for="setting-${key}">Conteúdo JSON</label><textarea class="field-control textarea code" data-setting-json="${key}" id="setting-${key}" spellcheck="false">${esc(JSON.stringify(value,null,2))}</textarea></div>`:schema.fields.map(([field,label,type])=>renderSettingField(key,field,label,type,value[field])).join('');
      const orderEditor=key==='home'?`<div class="field-group full"><label>Ordem das seções da página inicial</label><div class="order-list" id="home-order">${(Array.isArray(value.sectionOrder)?[...new Set([...value.sectionOrder,...Object.keys(homeSectionNames)])]:Object.keys(homeSectionNames)).filter(name=>homeSectionNames[name]).map(name=>`<div class="order-item" data-section-key="${name}"><b>${esc(homeSectionNames[name])}</b><span><button type="button" class="button button-small button-secondary" data-order-move="up" aria-label="Mover para cima">↑</button> <button type="button" class="button button-small button-secondary" data-order-move="down" aria-label="Mover para baixo">↓</button></span></div>`).join('')}</div><span class="field-hint">As seções desativadas continuam ocultas mesmo se aparecerem nesta lista.</span></div>`:'';
      return `<section class="settings-card"><h2>${esc(schema.title)}</h2><p>${esc(schema.desc)}</p><div class="settings-fields">${content}${orderEditor}</div><button class="button button-primary button-small" data-save-setting="${key}">Salvar ${esc(schema.title.toLocaleLowerCase('pt-BR'))}</button></section>`;
    }).join('');
    main.innerHTML=`${head('Configurações da loja','Atualize conteúdo comercial, aparência e informações públicas da Criattiva.sb.')}<div class="settings-note">As alterações são salvas no PostgreSQL e passam a aparecer na loja pública assim que você salvar.</div><div class="settings-grid">${cards}</div>`;
    bindImagePreviews(main);
  } catch(error) { main.innerHTML=`<div class="empty-table"><h3>Não foi possível carregar as configurações</h3><p>${esc(error.message)}</p></div>`; }
}
function renderSettingField(group,key,label,type,value) {
  const id=`setting-${group}-${key}`;
  if(type==='boolean') return `<label class="check-field field-group"><input type="checkbox" data-setting="${group}" data-key="${key}" ${value?'checked':''}><span>${esc(label)}</span></label>`;
  const control=type==='textarea'?`<textarea class="field-control textarea" id="${id}" data-setting="${group}" data-key="${key}">${esc(value||'')}</textarea>`:type==='image'?`<div class="upload-row"><input class="field-control" id="${id}" data-setting="${group}" data-key="${key}" data-image-url type="text" inputmode="url" value="${esc(value||'')}" placeholder="https://… ou /uploads/imagem.jpg"><label class="button button-small button-secondary upload-button">Enviar arquivo<input type="file" accept="image/png,image/jpeg,image/webp,image/gif" data-upload-setting="${group}.${key}"></label></div><div class="image-preview" data-image-preview></div>`:`<input class="field-control" id="${id}" data-setting="${group}" data-key="${key}" type="${type}" value="${esc(value||'')}">`;
  return `<div class="field-group"><label for="${id}">${esc(label)}</label>${control}</div>`;
}
function renderSettingsBuilder(key,value){
  if(key==='header_menu'){
    const items=Array.isArray(value?.items)?value.items:Array.isArray(value)?value:[];
    return `<div class="settings-builder" data-builder="menu">${items.map(item=>menuItemRow(item)).join('')}</div><button class="button button-small button-secondary" type="button" data-add-setting-row="menu">＋ Adicionar item ao menu</button>`;
  }
  if(key==='payments'||key==='shipping'){
    let methods=Array.isArray(value?.methods)?value.methods:[];
    const methodName=method=>String(typeof method==='string'?method:method?.name||'').trim().normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
    const crossMethods=key==='payments'?['entrega','retirada','busca na loja']:['pix','cartao','dinheiro'];
    methods=methods.filter(method=>!crossMethods.some(prefix=>methodName(method)===prefix||methodName(method).startsWith(`${prefix} `)));
    if(!methods.length)methods=key==='payments'?['Pix','Cartão','Dinheiro']:['Entrega a domicílio','Busca na Loja'];
    if(key==='shipping'&&methods.length===1&&String(typeof methods[0]==='string'?methods[0]:methods[0]?.name||'').trim().toLocaleLowerCase('pt-BR')==='a combinar')methods=['Entrega a domicílio','Busca na Loja'];
    if(key==='shipping'&&methods.length>1)methods=methods.map(method=>methodName(method)==='a combinar'?'Entrega a domicílio':method);
    if(key==='shipping'&&methods.length===1&&['busca na loja','buscar na loja','retirada na loja'].includes(methodName(methods[0])))methods=['Entrega a domicílio',methods[0]];
    if(key==='payments'&&methods.length===1&&String(typeof methods[0]==='string'?methods[0]:methods[0]?.name||'').trim().toLocaleLowerCase('pt-BR')==='a combinar')methods=['Pix','Cartão','Dinheiro'];
    const shippingSettings=key==='shipping'?`<div class="shipping-settings-fields"><div class="field-group"><label>CEP de origem da loja</label><input class="field-control" data-shipping-setting="originZip" inputmode="numeric" autocomplete="postal-code" maxlength="9" value="${esc(value?.originZip||'58580000')}" placeholder="Ex.: 58580-000"><span class="field-hint">Serra Branca: 58580-000. Entrega na mesma cidade: R$ 2,00. Outras cidades até 40 km estimados: R$ 8,00; acima disso, + R$ 0,50 por km excedente.</span></div></div>`:'';
    const paymentSettings=key==='payments'?`<div class="shipping-settings-fields"><div class="field-group"><label>Chave Pix da loja</label><input class="field-control" data-pix-setting="pixKey" value="${esc(value?.pixKey||'')}" placeholder="CNPJ, e-mail, telefone ou chave aleatória"></div><div class="field-group"><label>Nome do recebedor</label><input class="field-control" data-pix-setting="pixReceiverName" value="${esc(value?.pixReceiverName||'')}" placeholder="Nome do titular da conta"></div><div class="field-group"><label>Cidade da conta Pix</label><input class="field-control" data-pix-setting="pixCity" value="${esc(value?.pixCity||'')}" placeholder="Cidade da conta"></div><span class="field-hint">O QR Code e o código Pix serão gerados para o valor exato de cada pedido. A equipe confirma o pagamento manualmente.</span></div>`:'';
    return `<div class="settings-builder" data-builder="methods">${methods.map(method=>methodRow(typeof method==='string'?method:method?.name||'')).join('')}</div><button class="button button-small button-secondary" type="button" data-add-setting-row="methods">＋ Adicionar opção</button>${paymentSettings}${shippingSettings}`;
  }
  return `<div class="field-group"><label>Mensagem após receber pedido</label><textarea class="field-control textarea" data-message-key="orderReceived">${esc(value?.orderReceived||'Recebemos seu pedido. Nossa equipe entrará em contato.')}</textarea></div>`;
}
function menuItemRow(item={}){return `<div class="settings-builder-row menu-row" data-menu-row><div class="field-group"><label>Nome no menu</label><input class="field-control" data-menu-label value="${esc(item.label||'')}" placeholder="Ex.: Sobre"></div><div class="field-group"><label>Link</label><input class="field-control" data-menu-url value="${esc(item.url||'')}" placeholder="/pagina/sobre ou https://…"></div><label class="check-field"><input type="checkbox" data-menu-active ${item.active===false?'':'checked'}><span>Visível</span></label><div class="builder-actions"><button type="button" class="button button-small button-secondary" data-order-move="up">↑</button><button type="button" class="button button-small button-secondary" data-order-move="down">↓</button><button type="button" class="button button-small button-danger" data-remove-setting-row>Remover</button></div></div>`;}
function methodRow(value=''){return `<div class="settings-builder-row method-row"><div class="field-group"><label>Nome da opção</label><input class="field-control" data-method-name value="${esc(value)}" placeholder="Ex.: Pix"></div><button type="button" class="button button-small button-danger" data-remove-setting-row>Remover</button></div>`;}
async function saveSetting(key) {
  const schema=settingsSchemas[key]; const value={...(currentSettings[key]||{})};
  const card=$(`[data-save-setting="${CSS.escape(key)}"]`)?.closest('.settings-card');
  if(!card){toast('Não foi possível localizar esta configuração.','error');return;}
  if(schema.builder==='menu') value.items=$$('.menu-row',card).map((row,index)=>({label:$('[data-menu-label]',row).value.trim(),url:$('[data-menu-url]',row).value.trim(),active:$('[data-menu-active]',row).checked,order:index})).filter(item=>item.label&&item.url);
  else if(schema.builder==='methods') { const methods=$$('.method-row [data-method-name]',card).map(input=>input.value.trim()).filter(Boolean); if(!methods.length){toast('Cadastre pelo menos uma opção.','error');return;} value.methods=methods; if(key==='payments'){card.querySelectorAll('[data-pix-setting]').forEach(field=>{value[field.dataset.pixSetting]=field.value.trim();});card.querySelectorAll('[data-setting="payments"]').forEach(field=>{value[field.dataset.key]=field.value.trim();});} if(key==='shipping'){card.querySelectorAll('[data-shipping-setting]').forEach(field=>{value[field.dataset.shippingSetting]=field.value.replace(/\D/g,'');});} }
  else if(schema.builder==='messages') value.orderReceived=$('[data-message-key="orderReceived"]').value.trim();
  else if(schema.json) { try { Object.assign(value,JSON.parse($(`[data-setting-json="${key}"]`,card).value)); } catch { toast('O JSON informado não é válido.','error'); return; } }
  else $$(`[data-setting="${key}"]`,card).forEach(field=>{ value[field.dataset.key]=field.type==='checkbox'?field.checked:field.value; });
  if(key==='home') value.sectionOrder=$$('#home-order [data-section-key]',card).map(item=>item.dataset.sectionKey);
  try { await api(`/api/v1/admin/settings/${key}`,{method:'PUT',body:JSON.stringify({value})}); currentSettings[key]=value; toast('Configuração salva.'); }
  catch(error) { toast(error.message,'error'); }
}
async function uploadSetting(input) {
  const [group,key]=input.dataset.uploadSetting.split('.');
  const form=new FormData(); form.append('image',input.files[0]);
  try { const result=await api('/api/v1/admin/media',{method:'POST',body:form}); const target=$(`[data-setting="${group}"][data-key="${key}"]`); target.value=result.url; target.dispatchEvent(new Event('input',{bubbles:true})); toast('Imagem enviada.'); }
  catch(error) { toast(error.message,'error'); }
  input.value='';
}

function bindImagePreviews(root=document) {
  $$('[data-image-url]',root).forEach(input=>{
    const preview=input.closest('.field-group')?.querySelector('[data-image-preview]');
    if(!preview)return;
    const render=()=>{
      preview.replaceChildren();
      const value=input.value.trim();
      if(!value)return;
      const url=safeImage(value);
      if(!url){preview.textContent='Informe um link direto da imagem ou envie um arquivo do computador.';return;}
      const image=document.createElement('img');
      image.alt='Prévia da imagem de capa';
      image.loading='lazy';
      image.addEventListener('error',()=>{preview.textContent='A imagem não carregou. Use o endereço direto do arquivo ou envie a imagem do computador.';},{once:true});
      image.src=url;
      preview.append(image);
    };
    input.addEventListener('input',render);
    render();
  });
}

async function renderAdmins() {
  main.innerHTML='<div class="loading-state"><span class="spinner"></span>Carregando administradores…</div>';
  try {
    const rows=await api('/api/v1/admin/admins'); currentAdmins=rows;
    main.innerHTML=`${head('Administradores','Gerencie os acessos da equipe. O primeiro administrador é criado pela configuração segura do servidor.',button('＋ Adicionar administrador','data-add-admin'))}<div class="settings-note">Administradores de conteúdo editam novidades, banners, páginas e políticas. Administradores de vendas cuidam de catálogo, pedidos e clientes. Só a conta principal pode gerenciar estes acessos.</div><div class="table-panel"><div class="table-scroll"><table><thead><tr><th>Nome</th><th>E-mail</th><th>Perfil</th><th>Status</th><th>Criado em</th><th class="table-actions-head">Ações</th></tr></thead><tbody>${rows.map(row=>`<tr><td><strong>${esc(row.name)}</strong></td><td>${esc(row.email)}</td><td>${esc(roleLabels[row.role]||row.role)}</td><td><span class="status-pill ${row.active?'good':'bad'}">${row.active?'Ativo':'Desativado'}</span></td><td>${formatDate(row.created_at)}</td><td><div class="row-actions">${row.role==='principal'?'<span class="field-hint">Acesso principal</span>':`<button class="button button-small button-secondary" data-edit-admin="${esc(row.id)}">Gerenciar acesso</button>`}</div></td></tr>`).join('')}</tbody></table></div></div>`;
  } catch(error) { main.innerHTML=`<div class="empty-table"><h3>Não foi possível carregar os administradores</h3><p>${esc(error.message)}</p></div>`; }
}
function openAdminModal() {
  $('#modal-root').innerHTML=`<div class="modal-backdrop"><section class="modal-card compact"><div class="modal-head"><div><h2>Novo administrador</h2><p>Convide uma pessoa da equipe com acesso limitado.</p></div><button class="modal-close" data-close-modal>×</button></div><form id="admin-form"><div class="modal-body"><div class="form-grid"><div class="field-group full"><label>Nome completo *</label><input class="field-control" name="name" required></div><div class="field-group full"><label>E-mail *</label><input class="field-control" type="email" name="email" required></div><div class="field-group full"><label>Perfil *</label><select class="field-control" name="role"><option value="conteudo">Administrador de conteúdo</option><option value="vendas">Administrador de vendas</option></select></div><div class="field-group full"><label>Senha inicial (mínimo 12 caracteres) *</label><input class="field-control" name="password" type="password" minlength="12" required autocomplete="new-password"></div></div></div><div class="modal-foot"><button class="button button-secondary" type="button" data-close-modal>Cancelar</button><button class="button button-primary">Criar acesso</button></div></form></section></div>`;
}
function openAdminEditModal(id) {
  const row=currentAdmins.find(admin=>admin.id===id);if(!row)return;
  $('#modal-root').innerHTML=`<div class="modal-backdrop"><section class="modal-card compact"><div class="modal-head"><div><h2>Gerenciar acesso</h2><p>${esc(row.name)} · ${esc(row.email)}</p></div><button class="modal-close" data-close-modal>×</button></div><form id="admin-edit-form" data-id="${esc(row.id)}"><div class="modal-body"><div class="form-grid"><div class="field-group full"><label>Perfil</label><select class="field-control" name="role"><option value="conteudo" ${row.role==='conteudo'?'selected':''}>Administrador de conteúdo</option><option value="vendas" ${row.role==='vendas'?'selected':''}>Administrador de vendas</option></select></div><label class="check-field field-group full"><input type="checkbox" name="active" ${row.active?'checked':''}><span>Acesso ativo</span></label><p class="field-hint full">Desativar o acesso encerra todas as sessões abertas desse administrador.</p></div></div><div class="modal-foot"><button class="button button-danger" type="button" data-revoke-admin="${esc(row.id)}">Encerrar sessões</button><button class="button button-secondary" type="button" data-close-modal>Cancelar</button><button class="button button-primary">Salvar</button></div></form></section></div>`;
}
async function renderAudit() {
  main.innerHTML='<div class="loading-state"><span class="spinner"></span>Carregando histórico…</div>';
  try {
    const rows=await api('/api/v1/admin/audit');
    main.innerHTML=`${head('Histórico de atividades','Registro das alterações, acessos e operações administrativas.')}<div class="table-panel"><div class="table-tools"><span class="field-hint">${rows.length} atividades recentes</span><input class="search-box" id="audit-search" type="search" placeholder="Buscar e-mail, operação ou seção…"></div><div class="table-scroll"><table><thead><tr><th>Data e hora</th><th>Responsável</th><th>Operação</th><th>Seção</th><th>Registro</th><th>Resultado</th></tr></thead><tbody id="audit-rows">${rows.map(row=>auditRow(row)).join('')}</tbody></table></div></div>`;
    $('#audit-search').addEventListener('input',event=>{const q=event.target.value.toLocaleLowerCase('pt-BR');$('#audit-rows').innerHTML=rows.filter(row=>JSON.stringify(row).toLocaleLowerCase('pt-BR').includes(q)).map(auditRow).join('');});
  } catch(error) { main.innerHTML=`<div class="empty-table"><h3>Não foi possível carregar o histórico</h3><p>${esc(error.message)}</p></div>`; }
}
function auditRow(row) { return `<tr><td>${formatDate(row.created_at,true)}</td><td>${esc(row.actor_email)}</td><td>${esc(row.action)}</td><td>${esc(row.entity)}</td><td>${esc(row.entity_id||'—')}</td><td><span class="status-pill ${row.result==='success'?'good':'bad'}">${esc(row.result)}</span></td></tr>`; }
async function renderTrash(resource = currentTrashResource || 'products') {
  currentTrashResource=resource;
  const available=Object.keys(configs).filter(key=>!configs[key].noDelete&&can(sectionInfo[key]&&({products:'products',categories:'categories',news:'news',banners:'banners',pages:'pages',orders:'orders',quote_requests:'quote_requests',customers:'customers',reviews:'reviews'})[key]||key));
  const selector=`<select class="field-control" id="trash-resource" style="width:auto">${available.map(key=>`<option value="${key}" ${key===resource?'selected':''}>${esc(sectionInfo[key][0])}</option>`).join('')}</select>`;
  main.innerHTML=`${head('Lixeira','Registros excluídos podem ser recuperados enquanto permanecerem na lixeira.',selector)}<div class="table-panel"><div class="table-tools"><span class="field-hint" id="trash-count">Carregando…</span></div><div class="table-scroll" id="trash-table"></div></div>`;
  try {
    const rows=await api(`/api/v1/admin/${resource}/trash`); $('#trash-count').textContent=`${rows.length} ${rows.length===1?'registro excluído':'registros excluídos'}`;
    if(!rows.length) { $('#trash-table').innerHTML='<div class="empty-table"><div class="empty-icon">⌑</div><h3>A lixeira está vazia</h3><p>Registros removidos aparecerão aqui para recuperação.</p></div>'; return; }
    const cols=configs[resource].columns.slice(0,4);
    $('#trash-table').innerHTML=`<table><thead><tr>${cols.map(col=>`<th>${esc(col[1])}</th>`).join('')}<th>Excluído em</th><th class="table-actions-head">Ações</th></tr></thead><tbody>${rows.map(row=>`<tr>${cols.map(([field])=>`<td>${fieldDisplay(resource,row,field)}</td>`).join('')}<td>${formatDate(row.deleted_at,true)}</td><td><div class="row-actions"><button class="button button-small button-primary" data-restore="${esc(row.id)}">Restaurar</button></div></td></tr>`).join('')}</tbody></table>`;
  } catch(error) { $('#trash-table').innerHTML=`<div class="empty-table"><h3>Não foi possível carregar a lixeira</h3><p>${esc(error.message)}</p></div>`; }
}
async function restoreResource(resource,id) { try { await api(`/api/v1/admin/${resource}/${id}/restore`,{method:'PATCH',body:'{}'}); toast('Registro restaurado.'); await renderTrash(resource); } catch(error) { toast(error.message,'error'); } }
async function showPolicyVersions(id) {
  try { const rows=await api(`/api/v1/admin/policies/${id}/versions`); $('#modal-root').innerHTML=`<div class="modal-backdrop"><section class="modal-card"><div class="modal-head"><div><h2>Versões anteriores</h2><p>Texto salvo automaticamente antes de cada edição.</p></div><button class="modal-close" data-close-modal>×</button></div><div class="modal-body">${rows.length?rows.map(row=>`<article class="settings-card" style="margin-bottom:12px"><h2>${esc(row.title)}</h2><p>${formatDate(row.created_at,true)} · ${esc(row.changed_by)}</p><div style="white-space:pre-wrap;font-size:11px;line-height:1.6;color:#666">${esc(row.content)}</div></article>`).join(''):'<div class="empty-note">Ainda não há versões anteriores desta política.</div>'}</div></section></div>`; }
  catch(error) { toast(error.message,'error'); }
}
async function showOrderDetails(id) {
  try {
    const data=await api(`/api/v1/admin/orders/${id}/details`); const order=data.order;
    const items=Array.isArray(order.items)?order.items:[]; const delivery=order.delivery||{};
    const address=delivery.address||{};
    const history=data.events.length?data.events.map(item=>`<div class="activity-item"><i class="activity-dot"></i><div class="activity-copy"><b>${esc(statusLabel(item.old_status)||'Novo')} → ${esc(statusLabel(item.new_status))}</b><small>${esc(item.actor_email)} · ${formatDate(item.created_at,true)}${item.note?` · ${esc(item.note)}`:''}</small></div></div>`).join(''):'<div class="empty-note">Sem alterações registradas.</div>';
    $('#modal-root').innerHTML=`<div class="modal-backdrop"><section class="modal-card"><div class="modal-head"><div><h2>Pedido ${esc(order.order_number)}</h2><p>Recebido em ${formatDate(order.created_at,true)} · ${esc(statusLabel(order.status))}</p></div><button class="modal-close" data-close-modal>×</button></div><div class="modal-body"><div class="settings-grid"><section class="settings-card"><h2>Cliente</h2><p>${esc(order.customer_name)}</p><div>${esc(order.customer_email)}</div><p>${esc(delivery.phone||'')}</p><p><strong>Pagamento:</strong> ${esc(order.payment_method||'—')}</p><p><strong>Status:</strong> ${esc(statusLabel(order.payment_status))}</p></section><section class="settings-card"><h2>Entrega</h2><p>${esc(delivery.shipping_method||'A combinar')}</p><div>${esc([address.street,address.number,address.neighborhood,address.city,address.state,address.zip].filter(Boolean).join(', ')||'Endereço não informado')}</div><p><strong>Frete:</strong> ${formatMoney(delivery.shipping_total||0)}${delivery.shipping_distance_km?` · distância estimada ${esc(delivery.shipping_distance_km)} km`:''}</p></section></div><section class="settings-card" style="margin:14px 0"><h2>Itens do pedido</h2><div class="table-scroll"><table><thead><tr><th>Produto</th><th>Qtd.</th><th>Unitário</th><th>Total</th></tr></thead><tbody>${items.map(item=>`<tr><td>${esc(item.title)}</td><td>${esc(item.quantity)}</td><td>${formatMoney(item.unit_price)}</td><td>${formatMoney(item.line_total)}</td></tr>`).join('')}</tbody><tfoot><tr><td colspan="3"><strong>Total</strong></td><td><strong>${formatMoney(order.total)}</strong></td></tr></tfoot></table></div></section><section class="panel"><div class="panel-head"><div><h2>Histórico do pedido</h2></div></div><div class="activity-list">${history}</div></section></div></section></div>`;
  } catch(error) { toast(error.message,'error'); }
}
async function showCustomerOrders(id) {
  try {
    const orders=await api(`/api/v1/admin/customers/${id}/orders`);
    $('#modal-root').innerHTML=`<div class="modal-backdrop"><section class="modal-card compact"><div class="modal-head"><div><h2>Histórico de compras</h2><p>Pedidos associados a este cliente.</p></div><button class="modal-close" data-close-modal>×</button></div><div class="modal-body">${orders.length?`<div class="table-scroll"><table><thead><tr><th>Pedido</th><th>Data</th><th>Total</th><th>Status</th></tr></thead><tbody>${orders.map(order=>`<tr><td><strong>${esc(order.order_number)}</strong></td><td>${formatDate(order.created_at)}</td><td>${formatMoney(order.total)}</td><td><span class="status-pill ${statusClass(order.status)}">${esc(statusLabel(order.status))}</span></td></tr>`).join('')}</tbody></table></div>`:'<div class="empty-note">Este cliente ainda não tem pedidos.</div>'}</div></section></div>`;
  } catch(error) { toast(error.message,'error'); }
}

function showRecovery(view) { $('#login-view').classList.toggle('hidden',view!=='login'); $('#recovery-view').classList.toggle('hidden',view!=='recovery'); $('#reset-view').classList.toggle('hidden',view!=='reset'); }
$('#login-form').addEventListener('submit',async event=>{
  event.preventDefault(); const button=$('button[type="submit"]',event.currentTarget); button.disabled=true;
  try { const body=Object.fromEntries(new FormData(event.currentTarget)); const result=await api('/api/v1/admin/login',{method:'POST',body:JSON.stringify(body)}); session.csrf=result.csrfToken; showApp(result.admin); }
  catch(error) { toast(error.message,'error'); }
  finally { button.disabled=false; }
});
$('#forgot-link').addEventListener('click',()=>showRecovery('recovery'));
$$('[data-show-login]').forEach(button=>button.addEventListener('click',()=>showRecovery('login')));
$('#recovery-form').addEventListener('submit',async event=>{event.preventDefault();try{const body=Object.fromEntries(new FormData(event.currentTarget));const result=await api('/api/v1/admin/password/recovery',{method:'POST',body:JSON.stringify(body)});toast(result.message);showRecovery('login');}catch(error){toast(error.message,'error');}});
$('#reset-form').addEventListener('submit',async event=>{event.preventDefault();const data=Object.fromEntries(new FormData(event.currentTarget));if(data.password!==data.confirm)return toast('As senhas não conferem.','error');try{const result=await api('/api/v1/admin/password/reset',{method:'POST',body:JSON.stringify({token:new URLSearchParams(location.search).get('reset'),password:data.password})});toast(result.message);history.replaceState({},'', '/admin');showRecovery('login');}catch(error){toast(error.message,'error');}});
$('#user-toggle').addEventListener('click',()=>$('#user-dropdown').classList.toggle('hidden'));
$('#logout-button').addEventListener('click',async()=>{try{await api('/api/v1/admin/logout',{method:'POST',body:'{}'});}catch{}showLogin();});
$('#change-password').addEventListener('click',()=>{
  $('#user-dropdown').classList.add('hidden');
  $('#modal-root').innerHTML=`<div class="modal-backdrop"><section class="modal-card compact"><div class="modal-head"><div><h2>Alterar senha</h2><p>Use uma senha exclusiva com pelo menos 12 caracteres.</p></div><button class="modal-close" data-close-modal>×</button></div><form id="password-form"><div class="modal-body"><div class="form-grid"><div class="field-group full"><label>Senha atual</label><input name="currentPassword" class="field-control" type="password" required></div><div class="field-group full"><label>Nova senha</label><input name="newPassword" class="field-control" type="password" minlength="12" required></div></div></div><div class="modal-foot"><button type="button" class="button button-secondary" data-close-modal>Cancelar</button><button class="button button-primary">Salvar</button></div></form></section></div>`;
});
$$('.nav-item').forEach(item=>item.addEventListener('click',()=>navigate(item.dataset.page)));
$('#menu-toggle').addEventListener('click',()=>{$('#sidebar').classList.add('open');$('#mobile-scrim').classList.add('show');});
$('#mobile-scrim').addEventListener('click',()=>{$('#sidebar').classList.remove('open');$('#mobile-scrim').classList.remove('show');});
document.addEventListener('click',async event=>{
  const create=event.target.closest('[data-create]'); if(create) { const resource=create.dataset.create; openResourceModal(resource); return; }
  const edit=event.target.closest('[data-edit]'); if(edit) { const row=currentRows.find(item=>item.id===edit.dataset.edit); if(row)openResourceModal(activeResource,row); return; }
  const del=event.target.closest('[data-delete]'); if(del) { await deleteResource(activeResource,del.dataset.delete); return; }
  const duplicate=event.target.closest('[data-duplicate]'); if(duplicate) { await duplicateProduct(duplicate.dataset.duplicate); return; }
  const addOption=event.target.closest('[data-add-option]');if(addOption){$('[data-option-builder]',addOption.parentElement).insertAdjacentHTML('beforeend',optionRow());return;}
  const removeOption=event.target.closest('[data-remove-option]');if(removeOption){removeOption.closest('.option-row')?.remove();return;}
  const close=event.target.closest('[data-close-modal]'); if(close) { $('#modal-root').innerHTML=''; return; }
  const setting=event.target.closest('[data-save-setting]'); if(setting) { await saveSetting(setting.dataset.saveSetting); return; }
  const orderMove=event.target.closest('[data-order-move]'); if(orderMove) { const row=orderMove.closest('[data-section-key],[data-menu-row]');const sibling=orderMove.dataset.orderMove==='up'?row?.previousElementSibling:row?.nextElementSibling;if(row&&sibling){if(orderMove.dataset.orderMove==='up')row.parentElement.insertBefore(row,sibling);else row.parentElement.insertBefore(sibling,row);}return; }
  const addSettingRow=event.target.closest('[data-add-setting-row]');if(addSettingRow){const builder=addSettingRow.previousElementSibling;if(addSettingRow.dataset.addSettingRow==='menu')builder.insertAdjacentHTML('beforeend',menuItemRow());else builder.insertAdjacentHTML('beforeend',methodRow());return;}
  const removeSettingRow=event.target.closest('[data-remove-setting-row]');if(removeSettingRow){removeSettingRow.closest('.settings-builder-row')?.remove();return;}
  const addAdmin=event.target.closest('[data-add-admin]'); if(addAdmin) { openAdminModal(); return; }
  const editAdmin=event.target.closest('[data-edit-admin]'); if(editAdmin) { openAdminEditModal(editAdmin.dataset.editAdmin); return; }
  const revokeAdmin=event.target.closest('[data-revoke-admin]'); if(revokeAdmin) { if(!confirm('Encerrar todas as sessões deste administrador?'))return;try{await api(`/api/v1/admin/admins/${revokeAdmin.dataset.revokeAdmin}/sessions/revoke`,{method:'POST',body:'{}'});toast('Sessões administrativas encerradas.');}catch(error){toast(error.message,'error');}return; }
  const restore=event.target.closest('[data-restore]'); if(restore) { await restoreResource(currentTrashResource,restore.dataset.restore); return; }
  const versions=event.target.closest('[data-versions]'); if(versions) { await showPolicyVersions(versions.dataset.versions); return; }
  const orderDetails=event.target.closest('[data-order-details]'); if(orderDetails) { await showOrderDetails(orderDetails.dataset.orderDetails); return; }
  const customerOrders=event.target.closest('[data-customer-orders]'); if(customerOrders) { await showCustomerOrders(customerOrders.dataset.customerOrders); return; }
  const pageButton=event.target.closest('[data-list-page]'); if(pageButton&&!pageButton.disabled) { listState.page=Number(pageButton.dataset.listPage); await reloadList(); $('#table-container')?.scrollIntoView({block:'nearest'}); return; }
  const reload=event.target.closest('[data-reload-dashboard]'); if(reload) { await renderDashboard(); return; }
  if(event.target.closest('#logout-button')) return;
});
document.addEventListener('input',event=>{
  if(event.target.id==='table-search') { const value=event.target.value.trim(); clearTimeout(searchTimer); searchTimer=setTimeout(()=>{ if(value===listState.q)return; listState.q=value; listState.page=1; reloadList(); },300); }
  if(event.target.matches('[data-field="slug"]'))event.target.dataset.manual='true';
  if(event.target.matches('[data-field="title"],[data-field="name"]')){
    const form=event.target.closest('#resource-form');const slug=form?.querySelector('[data-field="slug"]');
    if(slug&&slug.dataset.manual!=='true')slug.value=event.target.value.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().trim().replace(/[^a-z0-9]+/g,'-').replace(/^-+|-+$/g,'');
  }
});
document.addEventListener('change',async event=>{
  if(event.target.matches('[data-list-filter]')) { listState.filters[event.target.dataset.listFilter]=event.target.value; listState.page=1; await reloadList(); return; }
  if(event.target.matches('[data-upload-for]')) await uploadFile(event.target);
  if(event.target.matches('[data-upload-setting]')) await uploadSetting(event.target);
  if(event.target.matches('[data-option-type]'))event.target.closest('.option-row').querySelector('.option-choices')?.classList.toggle('hidden',event.target.value!=='select');
  if(event.target.id==='trash-resource') await renderTrash(event.target.value);
});
document.addEventListener('submit',async event=>{
  if(event.target.id==='resource-form') { event.preventDefault(); try{await saveResource(event.target);}catch(error){toast(error.message,'error');} }
  if(event.target.id==='admin-form') { event.preventDefault(); const body=Object.fromEntries(new FormData(event.target)); try{await api('/api/v1/admin/admins',{method:'POST',body:JSON.stringify(body)});$('#modal-root').innerHTML='';toast('Acesso administrativo criado.');await renderAdmins();}catch(error){toast(error.message,'error');} }
  if(event.target.id==='admin-edit-form') { event.preventDefault();const form=event.target;const body=Object.fromEntries(new FormData(form));body.active=$('[name="active"]',form).checked;try{await api(`/api/v1/admin/admins/${form.dataset.id}`,{method:'PATCH',body:JSON.stringify(body)});$('#modal-root').innerHTML='';toast('Acesso atualizado.');await renderAdmins();}catch(error){toast(error.message,'error');} }
  if(event.target.id==='password-form') { event.preventDefault();const body=Object.fromEntries(new FormData(event.target));try{const result=await api('/api/v1/admin/password/change',{method:'POST',body:JSON.stringify(body)});$('#modal-root').innerHTML='';toast(result.message);}catch(error){toast(error.message,'error');} }
});

async function boot() {
  const params=new URLSearchParams(location.search);
  if(params.has('reset')) { showRecovery('reset'); return; }
  try { const result=await api('/api/v1/admin/me');session.csrf=result.csrfToken;showApp(result.admin); }
  catch { showLogin(); }
}
boot();
