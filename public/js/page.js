async function loadContentPage() {
  const slug = decodeURIComponent(location.pathname.split('/').pop() || '');
  try {
    const response = await fetch(`/api/v1/public/pages/${encodeURIComponent(slug)}`);
    const page = await response.json();
    if (!response.ok) throw new Error(page.error || 'Página não encontrada.');
    document.title = `${page.title} · Criattiva.sb`;
    document.querySelector('#page-content').innerHTML =
      `<div class="section-kicker">CRIATTIVA.SB</div><h1>${escapeHtml(page.title)}</h1>${page.image_url ? `<img class="page-cover" src="${escapeHtml(page.image_url)}" alt="${escapeHtml(page.title)}">` : ''}<div class="page-body">${escapeHtml(page.content)}</div>`;
  } catch (error) {
    document.querySelector('#page-content').innerHTML =
      `<h1>Não encontramos esta página.</h1><p class="inner-lead">${escapeHtml(error.message)}</p><a class="store-button" href="/">Voltar para a loja</a>`;
  }
}
loadContentPage();
loadPageSettings();
