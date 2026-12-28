// Storefront script: cart, quick add, menu, and instant shop filters.

// ── Helpers ────────────────────────────────────────────────────
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
// The page comes in the visitor's language (visitor_lang() in app.py); so do the words added here.
const BN = document.documentElement.lang === 'bn';
const T = (bn, en) => BN ? bn : en;
const taka = n => '৳' + Math.round(n).toLocaleString('en-US');
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

function imageSrc(image) {
  if (!image) return '';
  return /^(https?:\/\/|\/)/.test(image) ? image : `/static/uploads/${image}`;
}

// ── Tracking ───────────────────────────────────────────────────
// The steps, in order: view_item_list, view_item, add_to_cart, view_cart, begin_checkout,
// checkout_step (name, phone...), add_shipping_info, purchase. Names Google Analytics knows,
// so its shopping funnel report fills itself. Never pass a name, phone number or address.
function trackItems(name, lines, fbName, extra = {}, fbOptions) {
  const id = i => i.type === 'bundle' ? `bundle_${i.id}` : String(i.id);
  const value = lines.reduce((sum, i) => sum + i.price * i.qty, 0);
  track(name, {
    currency: 'BDT', value, ...extra,
    items: lines.map(i => {
      const [item_name, item_variant] = i.name.split(' – ');
      return { item_id: id(i), item_name, item_variant, item_category: i.cat, price: i.price, quantity: i.qty };
    }),
  }, fbName, {
    currency: 'BDT', value: extra.value ?? value, content_type: 'product', content_ids: lines.map(id),
    content_name: lines.map(i => i.name).join(', '), num_items: lines.reduce((n, i) => n + i.qty, 0),
    contents: lines.map(i => ({ id: id(i), quantity: i.qty, item_price: i.price })),
  }, fbOptions);
}

// ── Cart ───────────────────────────────────────────────────────
// Lines keep the shape checkout expects: {id, name, price, image, cat, type, qty}.
// A size is part of the name ("Bliss Gel – 75ml"), so two sizes are two lines.
const lineName = i => {  // "Bliss Gel – 75ml" -> "ব্লিস জেল – 75ml"
  const [name, size] = i.name.split(' – ');
  return (BN && i.bn || name) + (size ? ` – ${size}` : '');
};
function readCart(raw) {
  try { const c = JSON.parse(raw); return Array.isArray(c) ? c : []; } catch { return []; }
}
let cart = readCart(localStorage.getItem('bbCart'));

const typeOf = line => line.type || 'product';
const cartTotal = () => cart.reduce((sum, i) => sum + i.price * i.qty, 0);
const cartCount = () => cart.reduce((sum, i) => sum + i.qty, 0);

function saveCart() {
  localStorage.setItem('bbCart', JSON.stringify(cart));
  updateCartUI();
}

function addToCart({ id, name, bn, price, image, cat, type = 'product' }, qty = 1) {
  const line = cart.find(i => i.id === id && typeOf(i) === type && i.name === name);
  if (line) line.qty += qty;
  else cart.push({ id, name, bn, price, image, cat, type, qty });
  saveCart();
  trackItems('add_to_cart', [{ id, name, price, cat, type, qty }], 'AddToCart');
}

function setQty(index, qty) {
  if (!cart[index]) return;
  const change = Math.max(0, qty) - cart[index].qty;
  trackItems(change > 0 ? 'add_to_cart' : 'remove_from_cart', [{ ...cart[index], qty: Math.abs(change) }]);
  if (qty < 1) cart.splice(index, 1);
  else cart[index].qty = qty;
  saveCart();
}

function cartLine(item, i) {
  return `<div class="line">
    <span class="line-pic">${item.image ? `<img src="${esc(imageSrc(item.image))}" alt="">` : ''}</span>
    <div class="line-info"><b>${esc(lineName(item))}</b>${(window.CAUTION || []).includes(item.name) ? `<small class="caution">${T('গর্ভাবস্থায় ব্যবহার করবেন না', 'Not for use during pregnancy')}</small>` : ''}
      <span class="qty"><button type="button" data-qty="${i}" data-by="-1" aria-label="${T('একটা কমান', 'One less')}">−</button><span>${esc(item.qty)}</span><button type="button" data-qty="${i}" data-by="1" aria-label="${T('একটা বাড়ান', 'One more')}">+</button></span>
    </div>
    <div class="line-end"><b>${taka(item.price * item.qty)}</b><button type="button" class="link" data-remove="${i}">${T('বাদ দিন', 'Remove')}</button></div>
  </div>`;
}

function updateCartUI() {
  const count = cartCount();
  $$('.cart-count').forEach(el => { el.textContent = count; el.hidden = count === 0; });
  const empty = `<div class="empty"><p>${T('কার্ট এখনো খালি।', 'Your cart is empty.')}</p><a class="btn soft" href="/shop">${T('প্রোডাক্ট দেখুন', 'See products')}</a>${lastItems().length ? againButton('link') : ''}</div>`;
  $$('#cartItems, #cartPageItems').forEach(el => { el.innerHTML = cart.length ? cart.map(cartLine).join('') : empty; });
  $$('#cartTotal, #cartPageTotal').forEach(el => { el.textContent = taka(cartTotal()); });
  $$('#cartFoot, #cartPageFoot').forEach(el => { el.hidden = cart.length === 0; });
  showGoes();
  document.dispatchEvent(new Event('cart:change'));
}

// ── The shop in short (/search.json), loaded once and only when needed ──
let shopLoading;
const shopData = () => shopLoading ??= fetch('/search.json').then(r => r.json()).catch(() => { shopLoading = undefined; });

// A cart line with today's price. size is a label like "75ml"; without one, the size cards start on.
function lineFor(record, type, size) {
  const sizes = record.sizes || [];
  const s = size ? sizes.find(x => x.label === size) : sizes.find(x => x.price === record.price) || sizes[0];
  if (size && !s) return null;
  return { id: record.id, type, bn: record.bn, cat: record.cat || 'Bundle', image: record.image,
    name: s ? `${record.name} – ${s.label}` : record.name, price: s ? s.price : record.price };
}

// ── Order again ────────────────────────────────────────────────
const lastItems = () => readCart(localStorage.getItem('bbLastItems'));
const againButton = cls => `<button type="button" class="${cls}" data-again="last">${T('আবার অর্ডার করুন', 'Order again')}</button>`;

async function orderAgain(items) {
  const shop = await shopData();
  if (!shop) return toast(T('ইন্টারনেট পাওয়া যাচ্ছে না। আবার চেষ্টা করুন।', 'No internet. Please try again.'));
  let missing = 0;
  items.forEach(old => {
    const type = typeOf(old), [name, size] = old.name.split(' – ');
    const record = (type === 'bundle' ? shop.bundles : shop.products).find(r => r.id === old.id && r.name === name);
    const line = record && !record.sold && lineFor(record, type, size);
    if (!line) return missing++;
    const have = cart.find(i => i.id === line.id && typeOf(i) === type && i.name === line.name);
    if (!have) addToCart(line, old.qty);  // a second tap adds nothing
  });
  track('order_again', { items: items.length, missing });
  openCart();
  if (missing) toast(T(`${missing}টা প্রোডাক্ট এখন নেই, বাকিগুলো কার্টে আছে`, `${missing} no longer available, the rest are in your cart`));
}

// ── One suggestion in the cart ─────────────────────────────────
// Something for the same routine as what was added last. Once accepted, it stays quiet until the next order.
async function showGoes() {
  const boxes = $$('.goes');
  const hide = () => boxes.forEach(el => { el.hidden = true; });
  if (!boxes.length || !cart.length || sessionStorage.getItem('bbSuggested')) return hide();
  if (!$('#cartSheet').open && !$('#cartPageItems')) return;  // nobody is looking
  const shop = await shopData();
  if (!shop || !cart.length || sessionStorage.getItem('bbSuggested')) return hide();
  const record = i => (typeOf(i) === 'bundle' ? shop.bundles : shop.products).find(r => r.id === i.id);
  const have = new Set(cart.flatMap(i => typeOf(i) === 'bundle' ? record(i)?.has || [] : [i.id]));
  const id = [...cart].reverse().flatMap(i => record(i)?.goes || []).find(x => !have.has(x));
  const p = shop.products.find(x => x.id === id);
  if (!p) return hide();
  const line = lineFor(p, 'product');
  boxes.forEach(el => {
    el.className = `goes t-${p.tint}`;
    el.innerHTML = `<p>${T('এর সাথে ব্যবহার করতে পারেন', 'Goes well with this')}</p>
      <div><a class="line-pic" href="/product/${p.id}" tabindex="-1" aria-hidden="true"><img src="${esc(p.image)}" alt=""></a>
      <a href="/product/${p.id}">${esc(lineName(line))}<b>${taka(line.price)}</b></a>
      <button type="button" class="add" data-goes aria-label="${esc(lineName(line))}: ${T('কার্টে যোগ করুন', 'add to cart')}">${T('যোগ করুন', 'Add')}</button></div>`;
    $('[data-goes]', el).onclick = () => {
      sessionStorage.setItem('bbSuggested', '1');
      track('suggestion_added', { item_name: p.name });
      addToCart(line);
    };
    el.hidden = false;
  });
}

// ── Drawers and toast ──────────────────────────────────────────
function openSheet(id) {
  const sheet = document.getElementById(id);
  if (sheet && !sheet.open) sheet.showModal();
}
const openCart = () => {
  openSheet('cartSheet');
  showGoes();
  if (cart.length) trackItems('view_cart', cart);
};

let toastTimer;
function toast(text) {
  const el = $('#toast');
  el.textContent = text;
  el.classList.add('on');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('on'), 2200);
}

// ── Phones: the header leaves while reading down and returns on the way up ──
(function () {
  let last = scrollY;
  addEventListener('scroll', () => {
    const y = Math.max(0, scrollY);
    if (Math.abs(y - last) < 8) return;
    document.body.classList.toggle('reading', y > last && y > 160 && !document.activeElement?.closest('.top'));
    last = y;
  }, { passive: true });
})();

// ── Motion ─────────────────────────────────────────────────────
// Short, only in answer to the visitor, and never in the way: nothing is hidden
// while it waits, nothing loops, and checkout has none.
const canMove = !matchMedia('(prefers-reduced-motion: reduce)').matches && 'animate' in Element.prototype;
const EASE = 'cubic-bezier(.2, .7, .2, 1)';

function confirmAdd(btn) {
  btn.classList.add('done');
  btn.dataset.label ??= btn.textContent;
  btn.textContent = T('যোগ হয়েছে', 'Added');
  clearTimeout(btn.timer);
  btn.timer = setTimeout(() => { btn.classList.remove('done'); btn.textContent = btn.dataset.label; }, 1000);
  if (!canMove) return;
  btn.animate([{ transform: 'scale(.92)' }, { transform: 'scale(1)' }], { duration: 180, easing: EASE });
  $$('.cart-count').forEach(el => el.animate([{ transform: 'scale(1.7)' }, { transform: 'scale(1)' }], { duration: 260, easing: EASE }));
}

// Photos open upwards once, as they first come on screen.
if (canMove && 'IntersectionObserver' in window) {
  const seen = new IntersectionObserver(entries => entries.forEach(({ isIntersecting, target }) => {
    if (!isIntersecting) return;
    seen.unobserve(target);
    target.animate([{ clipPath: 'inset(45% 0 0 0 round 10px)' }, { clipPath: 'inset(0 0 0 0 round 10px)' }], { duration: 320, easing: EASE });
    $('img', target)?.animate([{ transform: 'scale(1.12)' }, { transform: 'scale(1)' }], { duration: 420, easing: EASE });
  }));
  $$('.card-pic, .set-pics:not(.big)').forEach(el => seen.observe(el));
}

// ── Product cards and product page ─────────────────────────────
function chosen(item) {
  const d = item.dataset;
  const size = $('.size[aria-pressed="true"]', item);
  return {
    id: Number(d.id), bn: d.bn, type: d.type, cat: d.cat, image: d.image,
    name: size ? `${d.name} – ${size.dataset.size}` : d.name,
    price: Number(size ? size.dataset.price : d.price),
  };
}

function pickSize(btn) {
  const item = btn.closest('[data-item]');
  $$('.size', item).forEach(b => b.setAttribute('aria-pressed', String(b === btn)));
  $$('[data-price-out]', item).forEach(el => { el.textContent = taka(btn.dataset.price); });
  $$('[data-size-out]', item).forEach(el => { el.textContent = btn.dataset.size; });
  $$('[data-orig-out]', item).forEach(el => { el.textContent = btn.dataset.orig ? taka(btn.dataset.orig) : ''; });
  track('choose_size', { item_name: `${item.dataset.name} – ${btn.dataset.size}` });
}

// Which part of a page was opened to read, by its title.
document.addEventListener('click', e => {
  const title = e.target.closest('main summary');
  if (title && !title.parentElement.open) track('open_section', { section: title.textContent.trim().slice(0, 60) });
});

document.addEventListener('click', e => {
  if (e.target.matches('dialog')) {  // a click on the backdrop lands on the dialog itself
    const r = e.target.getBoundingClientRect();
    if (e.clientX < r.left || e.clientX > r.right) e.target.close();
    return;
  }
  const t = e.target.closest('button, a');
  if (!t) return;
  if (t.href?.startsWith('https://m.me/')) track('contact', { method: 'Messenger' }, 'Contact');
  if (t.matches('[data-close]')) return t.closest('dialog').close();
  if (t.matches('dialog a')) t.closest('dialog').close();
  if (t.id === 'openCartBtn') return openCart();
  if (t.id === 'menuBtn') return openSheet('menu');

  if (t.dataset.again) return orderAgain(t.dataset.again === 'last' ? lastItems() : readCart(t.dataset.again));

  if (t.matches('button.size')) return pickSize(t);
  if (t.matches('[data-add], [data-buy]')) {
    const item = t.closest('[data-item]');
    const c = chosen(item);
    addToCart(c, Number($('[data-qty-out]', item)?.textContent || 1));
    if (t.matches('[data-buy]')) { location.href = '/checkout'; return; }
    if (item.matches('.card, .set')) {
      toast(T(`${lineName(c)} কার্টে যোগ হয়েছে`, `${c.name} added`));
      confirmAdd(t);
    } else openCart();
    return;
  }
  if (t.matches('[data-step]')) {
    const out = $('[data-qty-out]', t.closest('[data-item]'));
    out.textContent = Math.min(20, Math.max(1, Number(out.textContent) + Number(t.dataset.step)));
    return;
  }
  if (t.dataset.by) return setQty(Number(t.dataset.qty), cart[t.dataset.qty].qty + Number(t.dataset.by));
  if (t.dataset.remove) return setQty(Number(t.dataset.remove), 0);
});

// ── Concern picker tabs (home) ─────────────────────────────────
$$('[role="tablist"]').forEach(list => {
  const tabs = $$('[role="tab"]', list);
  const show = tab => tabs.forEach(t => {
    const on = t === tab;
    t.setAttribute('aria-selected', String(on));
    t.tabIndex = on ? 0 : -1;
    const panel = t.getAttribute('aria-controls');
    document.getElementById(panel).hidden = !on;
    $$(`[data-with="${panel}"]`).forEach(el => { el.hidden = !on; });
  });
  tabs.forEach((tab, i) => {
    tab.addEventListener('click', () => show(tab));
    tab.addEventListener('keydown', e => {
      const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (!step) return;
      const next = tabs[(i + step + tabs.length) % tabs.length];
      show(next); next.focus();
    });
  });
});

// ── Search ─────────────────────────────────────────────────────
// People type the same thing in Bangla (খুশকি), in English (dandruff) or in Bangla with English
// letters, each in their own way (khushki, kuski, khuski). So every word is also turned into its
// sound, and sounds are compared. storefront.search_words() lists what each product is called.
const FILLER = new Set(('er ar r ke jonno jonne jonnno ta ti the for and a an of my with best good valo bhalo dam price koto chai lagbe dorkar ' +
  'kichu product এর র আর ও জন্য জন্যে কিছু ভালো দাম কত চাই লাগবে দরকার আমার').split(' '));
const plain = s => s.normalize('NFC').toLowerCase();
const SOUNDS = Object.fromEntries(('ক:k খ:k গ:g ঘ:g ঙ:n চ:c ছ:c জ:j ঝ:j ঞ:n ট:t ঠ:t ড:d ঢ:d ণ:n ত:t থ:t দ:d ধ:d ন:n প:p ফ:f ব:b ভ:b ম:m য:j র:r ল:l শ:s ষ:s স:s হ:h ড়:r ঢ়:r য়: ৎ:t ং:n ' +
  'অ:o আ:a ই:i ঈ:i উ:u ঊ:u ঋ:ri এ:e ঐ:oi ও:o ঔ:ou া:a ি:i ী:i ু:u ূ:u ৃ:ri ে:e ৈ:oi ো:o ৌ:ou').normalize('NFC').split(' ').map(x => x.split(':')));
const LATIN = [[/ph/g, 'f'], [/ch/g, 'C'], [/c(?=[eiy])/g, 's'], [/ck|c|q/g, 'k'], [/C/g, 'c'], [/x/g, 'ks'], [/z/g, 'j'], [/v/g, 'b'],
  [/([kgjtdbs])h/g, '$1'], [/ee/g, 'i'], [/oo/g, 'u'], [/y$/, 'i'], [/y/g, ''], [/w/g, 'o']];
const soundCache = new Map();
function sound(word) {
  if (soundCache.has(word)) return soundCache.get(word);
  let out = /[ঀ-৿]/.test(word)
    ? [...word.replace(/য়/g, 'য়')].map(c => SOUNDS[c] ?? (/[a-z0-9]/.test(c) ? c : '')).join('')
    : LATIN.reduce((w, [from, to]) => w.replace(from, to), word.replace(/[^a-z0-9]/g, ''));
  out = out.replace(/(.)\1+/g, '$1');
  soundCache.set(word, out);
  return out;
}
const bones = s => s.slice(0, 1) + s.slice(1).replace(/[aeiou]/g, '');  // the consonants carry the word

function typos(a, b, max) {  // edit distance, given up once it passes max
  if (Math.abs(a.length - b.length) > max) return false;
  let row = [...b].map((_, i) => i + 1);
  for (let i = 0; i < a.length; i++) {
    let diag = i, left = i + 1;
    row = row.map((up, j) => {
      left = Math.min(up + 1, left + 1, diag + (a[i] === b[j] ? 0 : 1));
      diag = up;
      return left;
    });
  }
  return row[row.length - 1] <= max;
}

// How well one typed word fits one word of a product: 9 the same, 1 a guess, 0 not at all.
function fit(w, t) {
  if (t === w) return 9;
  if (t.startsWith(w)) return w.length > 2 ? 7 : 5;
  if (w.length > 2 && t.includes(w)) return 5;
  const a = sound(w), b = sound(t);
  if (a.length < 2) return 0;
  if (a === b) return 6;
  if (a.length > 2 && b.startsWith(a)) return 4;
  // মধু/modhu, তেল/teel: two consonants are enough when the word also ends the same way
  if (bones(a) === bones(b) && (bones(a).length > 2 || (a.length > 2 && a.length < 5 && a.at(-1) === b.at(-1)))) return 3;
  if (a.length > 3 && a[0] === b[0] && typos(a, b, a.length > 6 ? 2 : 1)) return 2;
  return a.length > 3 && b.includes(a) ? 2 : 0;
}

// items: [{ name, bn, words, parts }]. Returns { hits: best first, near: true if only part of the search fitted }.
function searchItems(items, query) {
  const typed = plain(query).split(/[\s,./-]+/).filter(Boolean);
  const words = typed.filter(w => !FILLER.has(w));
  if (!words.length) return { hits: items, near: false };
  const joined = words.join('');
  const best = (w, tokens) => tokens.reduce((n, t) => Math.max(n, fit(w, t)), 0);
  const scored = items.map((item, i) => {
    item.tokens ??= plain(`${item.name} ${item.bn}`).split(/[\s()-]+/).filter(Boolean);
    item.all ??= [...new Set(plain(item.words).split(/[\s()/-]+/).filter(Boolean))];
    const each = words.map(w => {
      const n = best(w, item.tokens);
      return n > 4 ? n + 4 : Math.max(n, best(w, item.all));  // its own name counts for more
    });
    let low = Math.min(...each), sum = each.reduce((x, y) => x + y, 0);
    if (!low && joined.length > 4 && plain(item.words).replace(/\s+/g, '').includes(joined)) low = sum = 6;  // "facewash"
    return { item, i, low, sum, some: each.filter(Boolean).length };
  });
  const sort = list => list.sort((x, y) => y.sum - x.sum || x.i - y.i).map(x => x.item);
  const all = scored.filter(x => x.low);
  if (all.length) {  // guesses only when nothing fits properly
    const top = Math.max(...all.map(x => x.low));
    return { hits: sort(all.filter(x => x.low >= Math.min(top, 7))), near: false };
  }
  const made = items.filter(item => {
    item.made ??= plain(item.parts || '').split(/\s+/).filter(Boolean);
    return words.every(w => w.length > 2 && best(w, item.made) > 2);
  });
  if (made.length) return { hits: made, near: false };
  const most = Math.max(...scored.map(x => x.some));
  return { hits: most ? sort(scored.filter(x => x.some === most)) : [], near: most > 0 };
}

// Suggestions under the search box, on every page except the shop, which filters its own cards.
(function () {
  const box = $('#suggest'), input = $('.search input');
  if (!box || $('#shop')) return;
  const both = x => BN && x.bn || x.name || x.en;
  const chips = list => list.map(c => `<a class="t-${esc(c.tint)}" href="/shop?concern=${esc(c.slug)}">${esc(T(c.bn, c.en))}</a>`).join('');
  async function show() {
    const data = await shopData(), q = input.value.trim();
    if (!data || document.activeElement !== input) return;
    if (!q) {
      const first = ['hair-fall', 'dandruff', 'acne', 'melasma', 'sun-tan', 'lips'];
      box.innerHTML = `<p>${T('সমস্যা দিয়ে খুঁজুন', 'Search by concern')}</p><div class="chips">${chips(data.concerns.filter(c => first.includes(c.slug)))}</div>`;
    } else {
      const concerns = searchItems(data.concerns.map(c => ({ ...c, name: c.en, words: `${c.bn} ${c.en} ${c.words}` })), q);
      const { hits, near } = searchItems(data.products, q);
      box.innerHTML = (concerns.near || !concerns.hits.length ? '' : `<div class="chips">${chips(concerns.hits.slice(0, 3))}</div>`)
        + (near ? `<p>${T('হুবহু মেলেনি। কাছাকাছি যা আছে:', 'No exact match. These are the closest:')}</p>` : '')
        + hits.slice(0, 5).map(p => `<a class="hit t-${esc(p.tint)}" href="/product/${p.id}"><span class="hit-pic">${p.image ? `<img src="${esc(p.image)}" alt="" width="48" height="48">` : ''}</span><span>${esc(both(p))}</span><b>${p.sold ? T('স্টক শেষ', 'Out of stock') : taka(p.price)}</b></a>`).join('')
        + (hits.length > 5 && !near ? `<button class="link">${T(`সব ${hits.length}টি দেখুন`, `See all ${hits.length}`)}</button>` : '')
        + (hits.length ? '' : `<p>${T('এই নামে কিছু পাইনি। অন্যভাবে লিখে দেখুন।', 'Nothing found for that. Try another word.')}</p>`);
    }
    box.hidden = false;
  }
  input.addEventListener('focus', show);
  input.addEventListener('input', show);
  input.form.addEventListener('focusout', e => { if (!input.form.contains(e.relatedTarget)) setTimeout(() => { if (!input.form.contains(document.activeElement)) box.hidden = true; }, 150); });
  input.form.addEventListener('keydown', e => {
    if (e.key === 'Escape') { box.hidden = true; return; }
    const step = { ArrowDown: 1, ArrowUp: -1 }[e.key];
    if (!step || box.hidden) return;
    e.preventDefault();
    const stops = [input, ...$$('a, button', box)];
    stops[(stops.indexOf(document.activeElement) + step + stops.length) % stops.length].focus();
  });
})();

// The visitor's own choice of language wins over the phone's.
document.addEventListener('click', e => {
  const button = e.target.closest('.lang-switch');
  if (!button) return;
  document.cookie = `bbLang=${button.dataset.lang}; path=/; max-age=31536000; samesite=lax`;
  track('language', { language: button.dataset.lang });
  if (button.dataset.lang === 'bn' && ENGLISH_ADDRESS.test(location.pathname)) location.href = (location.pathname.replace(ENGLISH_ADDRESS, '') || '/') + location.search;
  else location.reload();
});
// Someone who came in on an English address (/en/..., from Google) stays in English on the other pages.
const ENGLISH_ADDRESS = /^\/en(?=\/|$)/;
if (ENGLISH_ADDRESS.test(location.pathname)) document.cookie = 'bbLang=en; path=/; max-age=31536000; samesite=lax';

// ── Shop filters: no reload, and the URL stays shareable ───────
(function () {
  const shop = $('#shop');
  if (!shop) return;
  const grid = $('#shopGrid'), rest = $('#shopRest'), more = $('#shopMore'), about = $('#shopIntro');
  if (rest) grid.append(rest.content);
  const cards = $$('.card', grid).sort((a, b) => a.dataset.order - b.dataset.order);
  const items = cards.map(card => ({ card, name: card.dataset.name, bn: card.dataset.bn, words: card.dataset.words, parts: card.dataset.parts }));
  const heading = $('#shopTitle'), count = $('#shopCount'), none = $('#shopNone'), nearNote = $('#shopNear'), sets = $('#shopSets'), guides = $('#shopGuides');
  const input = $('.search input');
  // The problem list stays shut on phones, so products come first.
  const byConcern = $('#byConcern'), wide = matchMedia('(min-width: 960px)');
  byConcern.open = wide.matches;

  // Reported once the visitor pauses, so typing doesn't send every letter.
  let reportTimer, reported, started = false;  // the first title comes from the server
  function report(list, concern, q, shown) {
    clearTimeout(reportTimer);
    reportTimer = setTimeout(() => {
      if (reported === list) return;
      reported = list;
      if (!q) track('view_item_list', { item_list_name: list, concern: concern || undefined });
      else if (!/(?:[\d০-৯][\s-]*){6}/.test(q)) track('search', { search_term: q, results: shown }, 'Search');  // skip typed phone numbers
    }, q ? 1200 : 0);
  }

  function apply(params, push) {
    const cat = params.get('category') || '', concern = params.get('concern') || '';
    const q = (params.get('q') || '').trim(), { hits, near } = searchItems(items, q);
    const found = new Set(hits.map(i => i.card));
    if (q) hits.forEach(i => grid.append(i.card));  // best match first
    else cards.forEach(c => grid.append(c));
    let shown = 0;
    cards.forEach(c => {
      const ok = (!cat || c.dataset.catSlug === cat)
        && (!concern || c.dataset.concerns.split(' ').includes(concern))
        && found.has(c);
      c.hidden = !ok;
      if (ok) shown++;
    });
    const key = concern ? `concern=${concern}` : cat ? `category=${cat}` : '';
    let current = null;
    $$('.filters [data-filter]', shop).forEach(a => {
      const on = !q && a.dataset.filter === key;
      if (on) { a.setAttribute('aria-current', 'true'); current = a; } else a.removeAttribute('aria-current');
    });
    heading.textContent = q ? `“${q}”` : current ? current.dataset.title : T('সব প্রোডাক্ট', 'All products');
    about.textContent = !q && current?.dataset.intro || '';
    about.hidden = !about.textContent;
    if (started) document.title = `${heading.textContent} | Bohubrihi Organics`;
    more.hidden = shown >= 4;
    if (!more.hidden) {
      let left = 4;
      const here = new Set(cards.filter(c => !c.hidden).map(c => c.dataset.id));
      $$('.card', more).forEach(c => { c.hidden = here.has(c.dataset.id) || left-- <= 0; });
    }
    count.textContent = T(`${shown}টি প্রোডাক্ট`, `${shown} product${shown === 1 ? '' : 's'}`);
    nearNote.hidden = !near || !shown;
    none.hidden = shown > 0;
    if (sets) sets.hidden = Boolean(key || q);
    if (guides) guides.hidden = Boolean(q) || guides.dataset.for !== key;
    report(q || key || 'all', concern, q, shown);
    if (push) history.pushState(null, '', params.toString() ? `?${params}` : location.pathname);
  }

  shop.addEventListener('click', e => {
    const a = e.target.closest('[data-filter]');
    if (!a || e.ctrlKey || e.metaKey || e.shiftKey) return;
    e.preventDefault();
    input.value = '';
    if (!wide.matches) byConcern.open = false;
    apply(new URLSearchParams(a.dataset.filter), true);
    const top = $('.results', shop).getBoundingClientRect().top + scrollY - 130;
    if (scrollY > top) scrollTo({ top });
  });
  addEventListener('popstate', () => apply(new URLSearchParams(location.search), false));
  input.addEventListener('input', () => {
    const q = input.value.trim();
    const p = new URLSearchParams(q ? { q } : {});
    apply(p, false);
    history.replaceState(null, '', q ? `?${p}` : location.pathname);
  });
  input.form.addEventListener('submit', e => { e.preventDefault(); input.blur(); });
  apply(new URLSearchParams(location.search), false);
  started = true;
})();

updateCartUI();
// Another tab may have changed the cart.
addEventListener('storage', e => {
  if (e.key === 'bbCart') { cart = readCart(e.newValue); updateCartUI(); }
});

// ── Customer posts on the home page: tap one to see it bigger ──
const shotView = $('#shotView');
if (shotView) {
  document.addEventListener('click', e => {
    const img = e.target.closest('.shots button')?.firstElementChild;
    if (!img) return;
    const big = $('img', shotView);
    big.src = img.src;
    big.alt = img.alt;
    shotView.showModal();
  });
  shotView.addEventListener('click', () => shotView.close());
}

// ── Picking up where they left off (home) ──────────────────────
const seenIds = () => readCart(localStorage.getItem('bbSeen'));
const openProduct = $('.pdp[data-type="product"]');
if (openProduct) {
  const id = Number(openProduct.dataset.id);
  localStorage.setItem('bbSeen', JSON.stringify([id, ...seenIds().filter(x => x !== id)].slice(0, 8)));
}
(async function () {
  const box = $('#back');
  if (!box || !(cart.length || seenIds().length || lastItems().length)) return;
  const shop = await shopData();
  if (!shop) return;
  const seen = seenIds().map(id => shop.products.find(p => p.id === id)).filter(Boolean);
  const rows = [];
  if (cart.length) {
    rows.push(`<p class="back-row"><span><b>${T(`কার্টে ${cartCount()}টি প্রোডাক্ট আছে`, `${cartCount()} in your cart`)}</b> ${taka(cartTotal())}</span><a class="btn" href="/checkout">${T('অর্ডার করুন', 'Order now')}</a></p>`);
  } else if (lastItems().length) {
    rows.push(`<p class="back-row"><span><b>${T('গতবার নিয়েছিলেন', 'Last time you bought')}</b> ${esc(lastItems().map(lastName).join(', '))}</span>${againButton('btn')}</p>`);
  }
  if (seen.length) {
    rows.push(`<div class="seen" tabindex="0" role="group" aria-label="${T('সম্প্রতি দেখেছেন', 'Recently viewed')}">${seen.map(p =>
      `<a class="t-${esc(p.tint)}" href="/product/${p.id}"><span class="seen-pic">${p.image ? `<img src="${esc(p.image)}" alt="">` : ''}</span><span>${esc(BN && p.bn || p.name)}</span><b>${p.sold ? T('স্টক শেষ', 'Out of stock') : taka(p.price)}</b></a>`).join('')}</div>`);
  }
  if (!rows.length) return;
  box.innerHTML = `<h2>${T('যেখানে থেমেছিলেন', 'Pick up where you left off')}</h2>${rows.join('')}`;
  box.hidden = false;
  function lastName(i) {
    const [name] = i.name.split(' – ');
    return BN && [...shop.products, ...shop.bundles].find(r => r.name === name)?.bn || name;
  }
})();

// ── Keeping the shop on the phone like an app ─────────────────
// The buttons only show where it can work: Chrome says so itself, iPhones need two taps in Safari.
// Facebook's and Instagram's own browsers can't do it.
let installPrompt;
const installButtons = on => $$('[data-install]').forEach(b => { b.hidden = !on; });
const asApp = matchMedia('(display-mode: standalone)').matches || navigator.standalone;
const onIphone = /iPhone|iPad/.test(navigator.userAgent) && /Safari\//.test(navigator.userAgent) && !/FBAN|FBAV|Instagram/.test(navigator.userAgent);
addEventListener('beforeinstallprompt', e => {
  e.preventDefault();  // no banner by itself, only our button
  installPrompt = e;
  installButtons(true);
});
addEventListener('appinstalled', () => { installButtons(false); track('app_installed', {}); });
if (onIphone && !asApp) installButtons(true);
if (asApp) track('opened_as_app', {});
$$('[data-install]').forEach(b => b.addEventListener('click', async () => {
  track('install_tapped', {});
  if (!installPrompt) return openSheet('howInstall');
  installPrompt.prompt();
  await installPrompt.userChoice;
  installPrompt = null;  // Chrome allows one question per offer
  installButtons(false);
}));

// ── Tracking on or off (privacy page); base.html reads the choice ─
const trackingSwitch = $('#trackingSwitch');
if (trackingSwitch) {
  const off = localStorage.getItem('bbCookies') === 'no';
  $('span', trackingSwitch).textContent = off ? T('এখন বন্ধ আছে।', 'Off right now.') : T('এখন চালু আছে।', 'On right now.');
  const button = $('button', trackingSwitch);
  button.textContent = off ? T('চালু করুন', 'Switch on') : T('বন্ধ করুন', 'Switch off');
  button.addEventListener('click', () => {
    localStorage.setItem('bbCookies', off ? 'yes' : 'no');
    if (!off) {  // also remove what the trackers saved earlier
      const saved = document.cookie.split('; ').map(c => c.split('=')[0]).filter(n => /^(_fbp|_fbc|_ga|_gid|_clck|_clsk)/.test(n));
      const host = location.hostname.replace(/^www\./, '');
      saved.forEach(n => ['', `; domain=${host}`, `; domain=.${host}`].forEach(d => {
        document.cookie = `${n}=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/${d}`;
      }));
    }
    location.reload();
  });
}
