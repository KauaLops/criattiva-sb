// Painel: editor da página Sobre Nós (/sobre). Lê e publica em /api/v1/admin/about.
// O rascunho fica em memória até "Publicar alterações"; a prévia abre /sobre?previa=1 com o rascunho
// guardado no navegador do administrador. Os arquivos de public/js/admin/ compartilham o escopo global.

const ABOUT_DRAFT_KEY = 'criattiva-about-preview';
const ABOUT_ICON_NAMES = {
  brush: 'Pincel',
  sparkle: 'Brilho',
  chat: 'Conversa',
  heart: 'Coração',
  layers: 'Camadas',
  shield: 'Escudo',
  gift: 'Presente',
  star: 'Estrela',
  box: 'Caixa',
  truck: 'Entrega',
  leaf: 'Folha',
  smile: 'Sorriso',
};
const ABOUT_LISTS = {
  'story.blocks': { label: 'bloco', max: 8, empty: { title: '', text: '', image: '', imageAlt: '' } },
  'story.timeline': { label: 'marco', max: 30, empty: { year: '', title: '', text: '', image: '' } },
  'essence.values': { label: 'valor', max: 10, empty: '' },
  'differentials.items': { label: 'diferencial', max: 12, empty: { icon: 'sparkle', title: '', text: '' } },
  'process.steps': { label: 'etapa', max: 8, empty: { title: '', text: '' } },
  'team.members': { label: 'integrante', max: 12, empty: { name: '', role: '', bio: '', photo: '' } },
  'gallery.images': { label: 'foto', max: 40, empty: { url: '', caption: '', alt: '' } },
};
const METRIC_NAMES = {
  customers: 'Clientes atendidos',
  products: 'Produtos personalizados',
  orders: 'Pedidos entregues',
  years: 'Anos de experiência',
  rating: 'Avaliação média',
};

let aboutState = null;

function aboutGet(path) {
  return path.split('.').reduce((value, key) => (value == null ? value : value[key]), aboutState.draft);
}
function aboutSet(path, value) {
  const keys = path.split('.');
  const last = keys.pop();
  const parent = keys.reduce((target, key) => target[key], aboutState.draft);
  parent[last] = value;
  aboutDirty(true);
}
function aboutDirty(dirty) {
  aboutState.dirty = dirty;
  const status = $('#about-status');
  if (status) {
    status.textContent = dirty ? 'Alterações ainda não publicadas' : 'Tudo publicado';
    status.classList.toggle('pending', dirty);
  }
}

// ---------- Campos ----------

function aboutId(path) {
  return `about-${path.replace(/\./g, '-')}`;
}
function aboutText(path, label, { hint = '', placeholder = '', max = 300 } = {}) {
  const id = aboutId(path);
  return `<div class="field-group"><label for="${id}">${esc(label)}</label><input class="field-control" id="${id}" data-about-path="${path}" maxlength="${max}" value="${esc(aboutGet(path) ?? '')}" placeholder="${esc(placeholder)}">${hint ? `<span class="field-hint">${esc(hint)}</span>` : ''}</div>`;
}
function aboutArea(path, label, { hint = '', placeholder = '', rows = 4 } = {}) {
  const id = aboutId(path);
  return `<div class="field-group full"><label for="${id}">${esc(label)}</label><textarea class="field-control textarea" id="${id}" rows="${rows}" maxlength="2000" data-about-path="${path}" placeholder="${esc(placeholder)}">${esc(aboutGet(path) ?? '')}</textarea>${hint ? `<span class="field-hint">${esc(hint)}</span>` : ''}</div>`;
}
function aboutImageField(path, label, hint = '') {
  const id = aboutId(path);
  return `<div class="field-group full"><label for="${id}">${esc(label)}</label><div class="upload-row"><input class="field-control" id="${id}" data-about-path="${path}" data-image-url type="text" inputmode="url" value="${esc(aboutGet(path) || '')}" placeholder="https://… ou /uploads/imagem.jpg"><label class="button button-small button-secondary upload-button">Enviar arquivo<input type="file" accept="image/png,image/jpeg,image/webp,image/gif" data-about-upload="${path}"></label></div><div class="image-preview" data-image-preview></div>${hint ? `<span class="field-hint">${esc(hint)}</span>` : ''}</div>`;
}
function aboutCheck(path, label) {
  return `<label class="check-field field-group"><input type="checkbox" data-about-path="${path}" data-about-kind="bool" ${aboutGet(path) ? 'checked' : ''}><span>${esc(label)}</span></label>`;
}
function aboutNumber(path, label, { min, max, hint = '', kind = 'int-or-empty' } = {}) {
  const id = aboutId(path);
  const value = aboutGet(path);
  return `<div class="field-group"><label for="${id}">${esc(label)}</label><input class="field-control" id="${id}" type="number" inputmode="numeric" data-about-path="${path}" data-about-kind="${kind}" ${min != null ? `min="${min}"` : ''} ${max != null ? `max="${max}"` : ''} value="${value ?? ''}">${hint ? `<span class="field-hint">${esc(hint)}</span>` : ''}</div>`;
}
function aboutHeadFields(key) {
  return `${aboutText(`${key}.kicker`, 'Chamada pequena (acima do título)')}${aboutText(`${key}.title`, 'Título da seção')}`;
}

// ---------- Listas repetíveis ----------

function aboutListControls(path, index, total) {
  return `<div class="about-item-actions"><button type="button" class="button button-small button-secondary" data-about-move="${path}" data-index="${index}" data-step="-1" ${index === 0 ? 'disabled' : ''} aria-label="Mover para cima">↑</button><button type="button" class="button button-small button-secondary" data-about-move="${path}" data-index="${index}" data-step="1" ${index === total - 1 ? 'disabled' : ''} aria-label="Mover para baixo">↓</button><button type="button" class="button button-small button-danger" data-about-remove="${path}" data-index="${index}">Remover</button></div>`;
}
function aboutList(path, title, renderItem, help = '') {
  const items = aboutGet(path) || [];
  const config = ABOUT_LISTS[path];
  return `<div class="about-list full" data-about-list="${path}"><div class="about-list-head"><strong>${esc(title)}</strong><span>${items.length} de ${config.max}</span></div>${help ? `<p class="field-hint">${esc(help)}</p>` : ''}${
    items.length
      ? items
          .map(
            (item, index) =>
              `<div class="about-item"><div class="about-item-top"><b>${esc(config.label[0].toUpperCase() + config.label.slice(1))} ${index + 1}</b>${aboutListControls(path, index, items.length)}</div><div class="about-item-fields">${renderItem(`${path}.${index}`, item, index)}</div></div>`,
          )
          .join('')
      : `<div class="about-list-empty">Nenhum ${esc(config.label)} cadastrado. Enquanto a lista estiver vazia, essa parte não aparece no site.</div>`
  }<button type="button" class="button button-small button-secondary" data-about-add="${path}" ${items.length >= config.max ? 'disabled' : ''}>＋ Adicionar ${esc(config.label)}</button></div>`;
}

// ---------- Painéis de cada seção ----------

function aboutPanelBody(key) {
  const automatic = aboutState.automatic || {};
  switch (key) {
    case 'hero':
      return `${aboutText('hero.kicker', 'Chamada pequena')}${aboutText('hero.title', 'Título principal')}${aboutArea('hero.subtitle', 'Texto de apresentação')}${aboutImageField('hero.image', 'Imagem ou logotipo', 'Use uma imagem quadrada. Se ficar vazio, a abertura mostra só o texto.')}${aboutText('hero.imageAlt', 'Descrição da imagem (acessibilidade)', { hint: 'Ex.: Logotipo da Criattiva.sb' })}${aboutText('hero.buttonText', 'Texto do botão', { hint: 'Deixe vazio para esconder o botão.' })}${aboutText('hero.buttonUrl', 'Link do botão', { placeholder: '/#produtos' })}`;
    case 'story':
      return `${aboutHeadFields('story')}${aboutArea('story.intro', 'Texto de introdução')}${aboutList(
        'story.blocks',
        'Blocos da história',
        (path) =>
          `${aboutText(`${path}.title`, 'Título do bloco')}${aboutArea(`${path}.text`, 'Texto', { hint: 'Obrigatório para o bloco aparecer.' })}${aboutImageField(`${path}.image`, 'Imagem (opcional)')}${aboutText(`${path}.imageAlt`, 'Descrição da imagem')}`,
        'Os blocos aparecem alternando imagem e texto, um de cada lado.',
      )}${aboutText('story.timelineTitle', 'Título da linha do tempo')}${aboutList(
        'story.timeline',
        'Marcos da linha do tempo',
        (path) =>
          `${aboutText(`${path}.year`, 'Ano ou data', { placeholder: 'Ex.: 2021', max: 300 })}${aboutText(`${path}.title`, 'Título do marco')}${aboutArea(`${path}.text`, 'Descrição', { rows: 3 })}${aboutImageField(`${path}.image`, 'Imagem (opcional)')}`,
        'Use só datas reais. Marcos sem ano ou sem título ficam escondidos no site.',
      )}`;
    case 'essence':
      return `${aboutHeadFields('essence')}${aboutArea('essence.mission', 'Missão', { rows: 3 })}${aboutArea('essence.vision', 'Visão', { rows: 3 })}${aboutList(
        'essence.values',
        'Valores',
        (path) => aboutText(path, 'Valor'),
      )}`;
    case 'differentials':
      return `${aboutHeadFields('differentials')}${aboutList(
        'differentials.items',
        'Diferenciais',
        (path, item) =>
          `<div class="field-group"><label for="${aboutId(`${path}.icon`)}">Ícone</label><select class="field-control" id="${aboutId(`${path}.icon`)}" data-about-path="${path}.icon">${Object.entries(
            ABOUT_ICON_NAMES,
          )
            .map(
              ([value, label]) => `<option value="${value}" ${item.icon === value ? 'selected' : ''}>${label}</option>`,
            )
            .join(
              '',
            )}</select></div>${aboutText(`${path}.title`, 'Título')}${aboutArea(`${path}.text`, 'Descrição curta', { rows: 2 })}`,
      )}`;
    case 'process':
      return `${aboutHeadFields('process')}${aboutList(
        'process.steps',
        'Etapas',
        (path) =>
          `${aboutText(`${path}.title`, 'Título da etapa')}${aboutArea(`${path}.text`, 'Descrição', { rows: 2 })}`,
        'As etapas são numeradas automaticamente na ordem da lista.',
      )}`;
    case 'team':
      return `${aboutHeadFields('team')}${aboutArea('team.welcome', 'Mensagem de boas-vindas', { hint: 'Um recado da fundadora ou da equipe. Vazio, o bloco não aparece.' })}${aboutText('team.welcomeSignature', 'Assinatura da mensagem', { placeholder: 'Ex.: Nome, fundadora da Criattiva.sb' })}${aboutList(
        'team.members',
        'Integrantes',
        (path) =>
          `${aboutText(`${path}.name`, 'Nome')}${aboutText(`${path}.role`, 'Função')}${aboutArea(`${path}.bio`, 'Uma frase sobre a pessoa', { rows: 2 })}${aboutImageField(`${path}.photo`, 'Foto', 'Sem foto, o site mostra as iniciais do nome.')}`,
      )}`;
    case 'numbers':
      return `${aboutHeadFields('numbers')}${aboutNumber('numbers.foundedYear', 'Ano em que a Criattiva começou', { min: 1900, max: new Date().getFullYear(), hint: 'Usado para calcular os anos de experiência. Vazio, o indicador fica escondido.' })}<div class="about-metrics full">${Object.keys(
        METRIC_NAMES,
      )
        .map((metric) => {
          const path = `numbers.metrics.${metric}`;
          const config = aboutGet(path);
          const auto =
            metric === 'rating'
              ? automatic.rating
                ? `${String(automatic.rating).replace('.', ',')} de 5 em ${automatic.ratingCount} avaliações aprovadas`
                : 'Ainda não há avaliações aprovadas'
              : metric === 'years'
                ? aboutGet('numbers.foundedYear')
                  ? `${new Date().getFullYear() - Number(aboutGet('numbers.foundedYear'))} anos`
                  : 'Informe o ano de início'
                : `${Number(automatic[metric] || 0).toLocaleString('pt-BR')} pelo sistema`;
          const manual =
            'mode' in config
              ? `<div class="field-group"><label for="${aboutId(`${path}.mode`)}">Origem do número</label><select class="field-control" id="${aboutId(`${path}.mode`)}" data-about-path="${path}.mode"><option value="auto" ${config.mode === 'auto' ? 'selected' : ''}>Automático (pedidos da loja)</option><option value="manual" ${config.mode === 'manual' ? 'selected' : ''}>Informado por mim</option></select></div>${config.mode === 'manual' ? aboutNumber(`${path}.value`, 'Número real', { min: 0, max: 10000000, hint: 'Use um número que você consegue comprovar.' }) : ''}`
              : '';
          return `<div class="about-metric"><div class="about-metric-top">${aboutCheck(`${path}.enabled`, METRIC_NAMES[metric])}<span class="about-metric-auto">${esc(auto)}</span></div>${aboutText(`${path}.label`, 'Texto abaixo do número')}${manual}</div>`;
        })
        .join(
          '',
        )}</div><p class="field-hint full">Indicadores com valor zero ou sem informação não aparecem no site. Nada de número inventado.</p>`;
    case 'gallery':
      return `${aboutHeadFields('gallery')}${aboutList(
        'gallery.images',
        'Fotos',
        (path) =>
          `${aboutImageField(`${path}.url`, 'Foto')}${aboutText(`${path}.caption`, 'Legenda (opcional)')}${aboutText(`${path}.alt`, 'Descrição da foto (acessibilidade)')}`,
        'As fotos abrem ampliadas quando o cliente clica.',
      )}`;
    case 'testimonials':
      return `${aboutHeadFields('testimonials')}${aboutNumber('testimonials.limit', 'Quantas avaliações mostrar', { min: 3, max: 30, kind: 'int' })}<p class="field-hint full">Aparecem só avaliações reais que você aprovou em Avaliações. Sem nenhuma aprovada, a seção fica escondida.</p>`;
    case 'location':
      return `${aboutHeadFields('location')}${aboutArea('location.text', 'Texto', { rows: 3 })}${aboutCheck('location.showMap', 'Mostrar mapa do Google (quando houver endereço)')}<p class="field-hint full">Endereço, horário, telefone, WhatsApp, Instagram e formas de entrega vêm de Configurações da loja.</p>`;
    case 'cta':
      return `${aboutText('cta.title', 'Título')}${aboutArea('cta.text', 'Texto', { rows: 2 })}${aboutText('cta.primaryText', 'Texto do botão principal')}${aboutText('cta.primaryUrl', 'Link do botão principal', { placeholder: '/#produtos' })}${aboutText('cta.secondaryText', 'Texto do segundo botão')}${aboutText('cta.secondaryUrl', 'Link do segundo botão', { hint: 'Vazio, o botão abre o WhatsApp da loja.' })}`;
    default:
      return '';
  }
}

function aboutEditorMarkup() {
  const { draft, names, open } = aboutState;
  const sectionRows = draft.sectionOrder
    .map((key, index) => {
      const enabled = draft.sections[key]?.enabled !== false;
      return `<li class="about-order-item ${enabled ? '' : 'is-off'}"><label class="about-switch"><input type="checkbox" data-about-path="sections.${key}.enabled" data-about-kind="bool" ${enabled ? 'checked' : ''}><span>${esc(names[key] || key)}</span></label><span class="about-order-state">${enabled ? 'Visível' : 'Oculta'}</span><span class="about-order-actions"><button type="button" class="button button-small button-secondary" data-about-order="${index}" data-step="-1" ${index === 0 ? 'disabled' : ''} aria-label="Subir ${esc(names[key])}">↑</button><button type="button" class="button button-small button-secondary" data-about-order="${index}" data-step="1" ${index === draft.sectionOrder.length - 1 ? 'disabled' : ''} aria-label="Descer ${esc(names[key])}">↓</button><button type="button" class="button button-small button-secondary" data-about-open="${key}">Editar</button></span></li>`;
    })
    .join('');
  const panels = draft.sectionOrder
    .map((key, index) => {
      const enabled = draft.sections[key]?.enabled !== false;
      return `<details class="about-panel" id="about-panel-${key}" data-about-panel="${key}" ${open.has(key) ? 'open' : ''}><summary><span class="about-panel-number">${String(index + 1).padStart(2, '0')}</span><strong>${esc(names[key] || key)}</strong><span class="about-pill ${enabled ? '' : 'off'}">${enabled ? 'Visível' : 'Oculta'}</span></summary><div class="about-panel-body">${aboutPanelBody(key)}</div></details>`;
    })
    .join('');
  return `${head('Sobre Nós', 'Conte a história da Criattiva.sb. Edite os textos, escolha o que aparece e publique quando estiver tudo certo.', `<a class="button button-secondary" href="/sobre" target="_blank" rel="noopener">Ver página publicada ↗</a>`)}
  <div class="about-toolbar" role="region" aria-label="Publicação"><span class="about-status" id="about-status" aria-live="polite"></span><div><button type="button" class="button button-secondary" data-about-preview>Pré-visualizar</button><button type="button" class="button button-primary" data-about-publish>Publicar alterações</button></div></div>
  <div class="about-editor" id="about-editor">
    <aside class="about-side"><section class="settings-card"><h2>Seções da página</h2><p>Ligue, desligue e mude a ordem. Seções sem conteúdo ficam escondidas sozinhas.</p><ol class="about-order">${sectionRows}</ol></section>
    <section class="settings-card"><h2>Buscadores e redes sociais</h2><p>Como a página aparece no Google e quando alguém compartilha o link.</p><div class="settings-fields">${aboutText('seo.title', 'Título da página')}${aboutArea('seo.description', 'Descrição', { rows: 3 })}${aboutImageField('seo.image', 'Imagem de compartilhamento (opcional)', 'Vazio, usa a imagem da abertura.')}</div></section></aside>
    <div class="about-panels">${panels}</div>
  </div>`;
}

// ---------- Ciclo de vida ----------

async function renderAbout() {
  main.innerHTML = '<div class="loading-state"><span class="spinner"></span>Carregando a página Sobre Nós…</div>';
  try {
    const data = await api('/api/v1/admin/about');
    aboutState = {
      draft: structuredClone(data.content),
      automatic: data.automaticMetrics,
      names: data.sectionNames,
      open: new Set(['hero']),
      dirty: false,
    };
    paintAbout();
  } catch (error) {
    main.innerHTML = `<div class="empty-table"><h3>Não foi possível carregar a página Sobre Nós</h3><p>${esc(error.message)}</p></div>`;
  }
}
function paintAbout(focusSelector) {
  const scroll = window.scrollY;
  main.innerHTML = aboutEditorMarkup();
  aboutDirty(aboutState.dirty);
  bindImagePreviews(main);
  window.scrollTo(0, scroll);
  if (focusSelector) main.querySelector(focusSelector)?.focus();
}
function rememberOpenPanels() {
  if (!aboutState) return;
  aboutState.open = new Set(
    $$('[data-about-panel]')
      .filter((panel) => panel.open)
      .map((panel) => panel.dataset.aboutPanel),
  );
}
function aboutInputValue(input) {
  const kind = input.dataset.aboutKind;
  if (kind === 'bool') return input.checked;
  if (kind === 'int') return input.value === '' ? 0 : Number.parseInt(input.value, 10);
  if (kind === 'int-or-empty') return input.value === '' ? null : Number.parseInt(input.value, 10);
  return input.value;
}

async function publishAbout(trigger) {
  trigger.disabled = true;
  try {
    const result = await api('/api/v1/admin/about', {
      method: 'PUT',
      body: JSON.stringify({ value: aboutState.draft }),
    });
    aboutState.draft = structuredClone(result.content);
    aboutState.dirty = false;
    rememberOpenPanels();
    paintAbout();
    toast(result.message || 'Página publicada.');
  } catch (error) {
    toast(error.message, 'error');
  } finally {
    trigger.disabled = false;
  }
}
function previewAbout() {
  try {
    localStorage.setItem(ABOUT_DRAFT_KEY, JSON.stringify(aboutState.draft));
  } catch {
    toast('Não foi possível guardar a prévia neste navegador.', 'error');
    return;
  }
  window.open('/sobre?previa=1', '_blank', 'noopener');
}
async function uploadAboutImage(input) {
  const path = input.dataset.aboutUpload;
  const form = new FormData();
  form.append('image', input.files[0]);
  try {
    const result = await api('/api/v1/admin/media', { method: 'POST', body: form });
    const target = $(`[data-about-path="${CSS.escape(path)}"]`);
    target.value = result.url;
    aboutSet(path, result.url);
    target.dispatchEvent(new Event('input', { bubbles: true }));
    toast('Imagem enviada.');
  } catch (error) {
    toast(error.message, 'error');
  }
  input.value = '';
}

document.addEventListener('input', (event) => {
  const input = event.target.closest?.('#main-content [data-about-path]');
  if (!input || !aboutState || input.type === 'checkbox' || input.tagName === 'SELECT') return;
  aboutSet(input.dataset.aboutPath, aboutInputValue(input));
});
document.addEventListener('change', (event) => {
  if (!aboutState) return;
  if (event.target.matches?.('[data-about-upload]')) return uploadAboutImage(event.target);
  const input = event.target.closest?.('#main-content [data-about-path]');
  if (!input || (input.type !== 'checkbox' && input.tagName !== 'SELECT' && input.type !== 'number')) return;
  const path = input.dataset.aboutPath;
  aboutSet(path, aboutInputValue(input));
  // Mudanças que alteram a estrutura (visível/oculta, modo do indicador, ano) redesenham o editor.
  if (input.type === 'checkbox' || /\.mode$/.test(path) || path === 'numbers.foundedYear') {
    rememberOpenPanels();
    paintAbout(`[data-about-path="${CSS.escape(path)}"]`);
  }
});
document.addEventListener('click', (event) => {
  if (!aboutState || !event.target.closest?.('#main-content')) return;
  const target = event.target.closest(
    '[data-about-add],[data-about-remove],[data-about-move],[data-about-order],[data-about-open],[data-about-preview],[data-about-publish]',
  );
  if (!target) return;
  if (target.matches('[data-about-publish]')) return publishAbout(target);
  if (target.matches('[data-about-preview]')) return previewAbout();
  if (target.matches('[data-about-open]')) {
    const panel = $(`#about-panel-${target.dataset.aboutOpen}`);
    panel.open = true;
    panel.scrollIntoView({ behavior: 'smooth', block: 'start' });
    panel.querySelector('summary').focus({ preventScroll: true });
    return;
  }
  rememberOpenPanels();
  if (target.matches('[data-about-order]')) {
    const order = aboutState.draft.sectionOrder;
    const index = Number(target.dataset.aboutOrder),
      next = index + Number(target.dataset.step);
    [order[index], order[next]] = [order[next], order[index]];
    aboutDirty(true);
    return paintAbout(`[data-about-order="${next}"][data-step="${target.dataset.step}"]`);
  }
  const path = target.dataset.aboutAdd || target.dataset.aboutRemove || target.dataset.aboutMove;
  const list = aboutGet(path);
  const panel = path.split('.')[0];
  aboutState.open.add(panel);
  if (target.matches('[data-about-add]')) {
    list.push(structuredClone(ABOUT_LISTS[path].empty));
    aboutDirty(true);
    return paintAbout(
      `[data-about-list="${path}"] .about-item:last-of-type input, [data-about-list="${path}"] .about-item:last-of-type select`,
    );
  }
  const index = Number(target.dataset.index);
  if (target.matches('[data-about-remove]')) {
    list.splice(index, 1);
    aboutDirty(true);
    return paintAbout(`[data-about-add="${path}"]`);
  }
  const next = index + Number(target.dataset.step);
  [list[index], list[next]] = [list[next], list[index]];
  aboutDirty(true);
  paintAbout(`[data-about-move="${path}"][data-index="${next}"][data-step="${target.dataset.step}"]`);
});
window.addEventListener('beforeunload', (event) => {
  if (aboutState?.dirty && $('#about-editor')) event.preventDefault();
});
