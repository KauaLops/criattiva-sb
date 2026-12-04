// Loja: estado da página, utilitários (escape, dinheiro, datas, imagens) e carrinho salvo no navegador.
// Os arquivos de public/js/store/ são scripts comuns carregados em ordem pelo HTML e compartilham o escopo global.

const $ = (s, root = document) => root.querySelector(s),
  $$ = (s, root = document) => [...root.querySelectorAll(s)];
let storeData = { products: [], categories: [], settings: {}, news: [], reviews: [], pages: [] },
  cart = [],
  categoryFilter = 'all',
  homeBanners = [],
  homeSettings = {},
  heroTimer = null,
  heroIndex = 0,
  productCarouselTimer = null,
  productCarouselIndex = 0,
  checkoutShippingTotal = null,
  checkoutShippingDistance = null,
  shippingQuoteRequest = 0,
  shippingQuoteTimer = null,
  shippingQuoteController = null,
  customerAccount = null,
  customerCsrfToken = '',
  customerAuthMode = 'login',
  verificationEmail = '',
  googleClientId = '',
  checkoutPending = false,
  reviewFormPending = false,
  accountView = 'profile',
  customerOrders = null,
  customerOrdersLoading = false,
  customerOrdersError = '';
const escapeHtml = (value) =>
  String(value ?? '').replace(
    /[&<>"']/g,
    (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char],
  );
const safeHref = (value) => {
  const url = String(value || '').trim();
  return /^(https?:\/\/|mailto:|tel:|#|\/(?!\/))/.test(url) ? url : '#';
};
const safeImage = (value) => {
  const raw = String(value || '').trim();
  if (!/^(https?:\/\/|\/(?!\/))/.test(raw)) return '';
  try {
    const url = new URL(raw, location.origin);
    return ['http:', 'https:'].includes(url.protocol) ? url.href : '';
  } catch {
    return '';
  }
};
const money = (value) =>
  new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(Number(value || 0));
const normalizedMethod = (value) =>
  String(value || '')
    .trim()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase();
const isPixPayment = (value) => normalizedMethod(value).startsWith('pix');
const date = (value) => (value ? new Intl.DateTimeFormat('pt-BR', { dateStyle: 'long' }).format(new Date(value)) : '');
function loadCart() {
  try {
    cart = JSON.parse(localStorage.getItem('criattiva-cart') || '[]');
    if (!Array.isArray(cart)) cart = [];
  } catch {
    cart = [];
  }
}
function saveCart() {
  localStorage.setItem('criattiva-cart', JSON.stringify(cart));
  updateCartCount();
}
function imageFrom(product) {
  const images = product.images || [];
  return Array.isArray(images) ? String(images[0] || '') : '';
}
