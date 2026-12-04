// Painel: estado da tela e configuração das seções (campos, colunas, filtros e configurações da loja).
// Os arquivos de public/js/admin/ são scripts comuns carregados em ordem pelo HTML e compartilham o escopo global.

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
// Locais onde a loja sabe mostrar um banner. O valor é o que o servidor grava; o texto é o que o painel mostra.
const BANNER_PLACEMENTS = [
  ['home', 'Topo da página inicial'],
  ['products', 'Acima dos produtos'],
  ['news', 'Acima das novidades'],
];
// Filtros exibidos acima de cada lista. Valores simples usam o rótulo de statusLabel().
const listFilters = {
  orders: [
    ['status', 'Andamento', ['aguardando_pagamento', 'recebido', 'em_producao', 'enviado', 'concluido', 'cancelado']],
    ['payment_status', 'Pagamento', ['pendente', 'pago', 'reembolsado']],
  ],
  quote_requests: [['status', 'Situação', ['nova', 'em_atendimento', 'respondida', 'concluida', 'arquivada']]],
  products: [
    [
      'active',
      'Situação',
      [
        ['true', 'Ativos'],
        ['false', 'Inativos'],
      ],
    ],
    [
      'featured',
      'Destaque',
      [
        ['true', 'Em destaque'],
        ['false', 'Sem destaque'],
      ],
    ],
  ],
  categories: [
    [
      'active',
      'Situação',
      [
        ['true', 'Ativas'],
        ['false', 'Inativas'],
      ],
    ],
  ],
  banners: [
    [
      'active',
      'Situação',
      [
        ['true', 'Ativos'],
        ['false', 'Inativos'],
      ],
    ],
  ],
  news: [['status', 'Situação', ['draft', 'scheduled', 'published']]],
  pages: [['status', 'Situação', ['draft', 'published']]],
  reviews: [
    [
      'approved',
      'Moderação',
      [
        ['true', 'Aprovadas'],
        ['false', 'Aguardando aprovação'],
      ],
    ],
  ],
};

const roleLabels = {
  principal: 'Administrador principal',
  conteudo: 'Administrador de conteúdo',
  vendas: 'Administrador de vendas',
};
const sectionInfo = {
  products: ['Produtos', 'Organize seu catálogo, preços, estoque e produtos em destaque.', 'produto'],
  categories: ['Categorias', 'Agrupe seus produtos para deixar a loja fácil de explorar.', 'categoria'],
  news: ['Gerenciar novidades', 'Publique lançamentos, coleções e notícias da marca.', 'novidade'],
  banners: ['Banners e campanhas', 'Programe campanhas e organize a vitrine da página inicial.', 'banner'],
  pages: ['Páginas institucionais', 'Edite as páginas públicas e crie novas páginas para sua loja.', 'página'],
  policies: [
    'Termos e políticas',
    'Mantenha os textos legais da loja atualizados com histórico de versões.',
    'política',
  ],
  orders: ['Pedidos', 'Acompanhe o atendimento, pagamento e andamento dos pedidos.', 'pedido'],
  quote_requests: [
    'Solicitações de orçamento',
    'Acompanhe os pedidos de orçamento recebidos pela loja.',
    'solicitação',
  ],
  customers: ['Clientes', 'Consulte os dados de contato e relacionamento com seus clientes.', 'cliente'],
  reviews: ['Avaliações', 'Publique as avaliações dos clientes. As destacadas aparecem primeiro na loja.', 'avaliação'],
};
const configs = {
  products: {
    create: true,
    columns: [
      ['title', 'Produto'],
      ['category_name', 'Categoria'],
      ['price', 'Preço'],
      ['stock', 'Estoque'],
      ['active', 'Visibilidade'],
    ],
    fields: [
      ['title', 'Nome do produto', 'text', true],
      ['slug', 'Endereço curto (slug)', 'text', true],
      ['category_id', 'Categoria', 'category'],
      ['description', 'Descrição', 'textarea'],
      ['price', 'Preço (R$)', 'number', true],
      ['compare_at_price', 'Preço anterior (opcional)', 'number'],
      ['stock', 'Quantidade em estoque', 'number'],
      ['made_to_order', 'Feito sob encomenda', 'boolean'],
      ['custom_options', 'Opções de personalização', 'options'],
      ['images', 'Imagens do produto', 'images'],
      ['featured', 'Destaque na página inicial', 'boolean'],
      ['active', 'Produto visível na loja', 'boolean'],
    ],
  },
  categories: {
    create: true,
    columns: [
      ['name', 'Categoria'],
      ['slug', 'Slug'],
      ['sort_order', 'Ordem'],
      ['active', 'Visível'],
    ],
    fields: [
      ['name', 'Nome', 'text', true],
      ['slug', 'Slug', 'text', true],
      ['description', 'Descrição', 'textarea'],
      ['sort_order', 'Ordem de exibição', 'number'],
      ['active', 'Categoria visível', 'boolean'],
    ],
  },
  news: {
    create: true,
    columns: [
      ['title', 'Novidade'],
      ['category', 'Categoria'],
      ['status', 'Publicação'],
      ['publish_at', 'Data de publicação'],
      ['featured', 'Destaque'],
    ],
    fields: [
      ['title', 'Título', 'text', true],
      ['slug', 'Slug', 'text', true],
      ['excerpt', 'Resumo', 'textarea'],
      ['body', 'Texto da novidade', 'textarea'],
      ['category', 'Categoria da novidade', 'text'],
      ['image_url', 'Imagem de capa', 'image'],
      ['video_url', 'Link de vídeo', 'url'],
      [
        'status',
        'Status',
        'select',
        [
          ['draft', 'Rascunho'],
          ['scheduled', 'Agendada'],
          ['published', 'Publicada'],
        ],
      ],
      ['publish_at', 'Data e hora para publicação', 'datetime'],
      ['featured', 'Destacar na página inicial', 'boolean'],
    ],
  },
  banners: {
    create: true,
    columns: [
      ['title', 'Banner'],
      ['placement', 'Local'],
      ['active', 'Ativo'],
      ['sort_order', 'Ordem'],
    ],
    fields: [
      ['title', 'Título', 'text', true],
      ['description', 'Descrição', 'textarea'],
      ['image_url', 'Imagem do banner', 'image'],
      ['button_text', 'Texto do botão', 'text'],
      ['button_url', 'Link do botão', 'url'],
      ['placement', 'Local de exibição', 'select', BANNER_PLACEMENTS],
      ['sort_order', 'Ordem de exibição', 'number'],
      ['starts_at', 'Início da campanha', 'datetime'],
      ['ends_at', 'Fim da campanha', 'datetime'],
      ['active', 'Campanha ativa', 'boolean'],
    ],
  },
  pages: {
    create: true,
    columns: [
      ['title', 'Página'],
      ['slug', 'Slug'],
      ['status', 'Status'],
    ],
    fields: [
      ['title', 'Título da página', 'text', true],
      ['slug', 'Slug do endereço', 'text', true],
      ['content', 'Conteúdo', 'textarea'],
      ['image_url', 'Imagem de capa', 'image'],
      [
        'status',
        'Status',
        'select',
        [
          ['draft', 'Rascunho'],
          ['published', 'Publicada'],
        ],
      ],
    ],
    noDelete: false,
  },
  policies: {
    create: false,
    noDelete: true,
    columns: [
      ['title', 'Política'],
      ['policy_key', 'Identificador'],
      ['updated_at', 'Última atualização'],
    ],
    fields: [
      ['policy_key', 'Identificador', 'text', true],
      ['title', 'Título', 'text', true],
      ['content', 'Conteúdo', 'textarea', true],
    ],
  },
  orders: {
    create: false,
    noDelete: true,
    columns: [
      ['order_number', 'Pedido'],
      ['customer_name', 'Cliente'],
      ['total', 'Total'],
      ['payment_method', 'Forma de pagamento'],
      ['payment_status', 'Status do pagamento'],
      ['status', 'Andamento'],
    ],
    fields: [
      [
        'status',
        'Status do pedido',
        'select',
        [
          ['aguardando_pagamento', 'Aguardando pagamento'],
          ['recebido', 'Recebido'],
          ['em_producao', 'Em produção'],
          ['enviado', 'Enviado'],
          ['concluido', 'Concluído'],
          ['cancelado', 'Cancelado'],
        ],
      ],
      [
        'payment_status',
        'Pagamento',
        'select',
        [
          ['pendente', 'Pendente'],
          ['pago', 'Pago'],
          ['reembolsado', 'Reembolsado'],
        ],
      ],
      ['notes', 'Observação administrativa', 'textarea'],
    ],
  },
  quote_requests: {
    create: false,
    noDelete: false,
    columns: [
      ['name', 'Solicitante'],
      ['email', 'E-mail'],
      ['phone', 'Telefone'],
      ['status', 'Status'],
    ],
    fields: [
      [
        'status',
        'Status',
        'select',
        [
          ['nova', 'Nova'],
          ['em_atendimento', 'Em atendimento'],
          ['respondida', 'Respondida'],
          ['concluida', 'Concluída'],
          ['arquivada', 'Arquivada'],
        ],
      ],
      ['admin_notes', 'Observações internas', 'textarea'],
    ],
  },
  customers: {
    create: true,
    columns: [
      ['name', 'Cliente'],
      ['email', 'E-mail'],
      ['phone', 'Telefone'],
      ['created_at', 'Cadastro'],
    ],
    fields: [
      ['name', 'Nome completo', 'text', true],
      ['email', 'E-mail', 'email', true],
      ['phone', 'Telefone', 'text'],
      ['address', 'Endereço', 'address'],
    ],
  },
  reviews: {
    create: false,
    noDelete: false,
    columns: [
      ['customer_name', 'Cliente'],
      ['rating', 'Nota'],
      ['comment', 'Comentário'],
      ['tags', 'Etiquetas'],
      ['photos', 'Fotos'],
      ['approved', 'Aprovada'],
      ['featured', 'Destaque'],
    ],
    fields: [
      ['approved', 'Publicar avaliação', 'boolean'],
      ['featured', 'Mostrar entre as primeiras', 'boolean'],
    ],
  },
};
const settingsSchemas = {
  company: {
    title: 'Informações comerciais',
    desc: 'Dados de contato e identificação da empresa.',
    fields: [
      ['name', 'Nome da empresa', 'text'],
      ['cnpj', 'CNPJ', 'text'],
      ['address', 'Endereço comercial', 'text'],
      ['phone', 'Telefone', 'text'],
      ['whatsapp', 'WhatsApp', 'text'],
      ['email', 'E-mail', 'email'],
      ['instagram', 'Instagram', 'text'],
      ['hours', 'Horário de atendimento', 'text'],
    ],
  },
  branding: {
    title: 'Identidade visual',
    desc: 'Personalize logotipo e cores aplicadas à loja.',
    fields: [
      ['logo', 'Logotipo (URL)', 'image'],
      ['favicon', 'Favicon (URL)', 'image'],
      ['primaryColor', 'Cor principal', 'color'],
      ['secondaryColor', 'Cor secundária', 'color'],
      ['backgroundColor', 'Cor de fundo', 'color'],
    ],
  },
  home: {
    title: 'Página inicial',
    desc: 'Textos, chamada principal, seções e ordem da vitrine.',
    fields: [
      ['title', 'Título principal', 'text'],
      ['description', 'Descrição principal', 'textarea'],
      ['buttonText', 'Texto do botão principal', 'text'],
      ['buttonUrl', 'Link do botão principal', 'text'],
      ['productsTitle', 'Título da seção de produtos', 'text'],
      ['productsDescription', 'Descrição da seção de produtos', 'textarea'],
      ['newsTitle', 'Título da seção de novidades', 'text'],
      ['newsDescription', 'Descrição da seção de novidades', 'textarea'],
      ['promoTitle', 'Título da chamada para orçamento', 'text'],
      ['promoDescription', 'Descrição da chamada para orçamento', 'textarea'],
      ['quoteTitle', 'Título do formulário de orçamento', 'text'],
      ['quoteDescription', 'Descrição do formulário de orçamento', 'textarea'],
      ['showProducts', 'Exibir produtos', 'boolean'],
      ['showNews', 'Exibir novidades', 'boolean'],
      ['showReviews', 'Exibir carrossel de produtos', 'boolean'],
      ['showQuote', 'Exibir seção de orçamento', 'boolean'],
    ],
  },
  footer: {
    title: 'Rodapé da loja',
    desc: 'Informações que aparecem no final das páginas.',
    fields: [
      ['about', 'Texto institucional', 'textarea'],
      ['paymentMethods', 'Formas de pagamento', 'text'],
      ['shipping', 'Informações de entrega', 'text'],
    ],
  },
  maintenance: {
    title: 'Aviso de manutenção',
    desc: 'Ative uma mensagem temporária para visitantes.',
    fields: [
      ['enabled', 'Ativar modo de manutenção', 'boolean'],
      ['message', 'Mensagem aos visitantes', 'textarea'],
    ],
  },
  seo: {
    title: 'SEO e compartilhamento',
    desc: 'Informações básicas para buscadores e redes sociais.',
    fields: [
      ['title', 'Título da loja', 'text'],
      ['description', 'Descrição', 'textarea'],
    ],
  },
  header_menu: {
    title: 'Menu do cabeçalho',
    desc: 'Adicione links e organize a ordem em que aparecem na loja.',
    builder: 'menu',
  },
  payments: {
    title: 'Formas de pagamento',
    desc: 'Escolha as opções do checkout e configure os dados da chave Pix da loja.',
    builder: 'methods',
  },
  shipping: {
    title: 'Modalidades de entrega',
    desc: 'Cadastre o CEP de origem e configure entrega com frete automático ou retirada.',
    builder: 'methods',
  },
  automessages: {
    title: 'Mensagens automáticas',
    desc: 'Personalize a confirmação apresentada após o envio de um pedido.',
    builder: 'messages',
  },
};
const homeSectionNames = {
  products: 'Produtos',
  promo: 'Chamada para orçamento',
  news: 'Novidades',
  testimonials: 'Avaliações de clientes',
  reviews: 'Carrossel de produtos',
  quote: 'Formulário de orçamento',
};
