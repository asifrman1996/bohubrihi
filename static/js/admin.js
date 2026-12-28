// Admin script. Pages work through data attributes; every piece below looks for its own.
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const taka = n => '৳' + Math.round(n || 0).toLocaleString('en-US');
const icon = name => `<svg class="i" aria-hidden="true"><use href="#i-${name}"/></svg>`;
const plain = s => String(s ?? '').toLowerCase();
const node = html => { const t = document.createElement('template'); t.innerHTML = html.trim(); return t.content.firstElementChild; };

// ── Messages ───────────────────────────────────────────────────
let toastTimer;
function toast(text, { wrong, undo } = {}) {
  $('.toast')?.remove();
  const el = node(`<div class="toast${wrong ? ' wrong' : ''}" role="${wrong ? 'alert' : 'status'}"><span>${esc(text)}</span></div>`);
  if (undo) {
    const b = node('<button type="button">Undo</button>');
    b.onclick = () => { el.remove(); undo(); };
    el.append(b);
  }
  document.body.append(el);
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.remove(), wrong || undo ? 7000 : 3000);
}
const later = sessionStorage.getItem('says');  // from the page before
if (later) { sessionStorage.removeItem('says'); toast(later); }
$$('[data-flash]').forEach(el => { toast(el.textContent, { wrong: el.dataset.flash === 'error' }); el.remove(); });

async function post(url, data) {
  const body = data instanceof FormData ? data : new URLSearchParams(data);
  try {
    const r = await fetch(url, { method: 'POST', body, headers: { 'X-Requested-With': 'admin' } });
    if (r.redirected && r.url.includes('/admin/login')) {
      if (!dirty) location.href = r.url;  // with unsaved work the page stays, so that nothing typed is lost
      return { ok: false, says: 'You were logged out. Open the admin in a new tab, log in there, then tap Save here again.' };
    }
    if (r.status === 413) return { ok: false, says: 'That file is too big.' };
    if (r.status === 404) return { ok: false, says: 'This is not here any more. It was deleted.' };
    if (r.status >= 500) return { ok: false, says: 'Something went wrong on the website. Nothing was saved. Try again in a minute.' };
    return await r.json();
  } catch {
    return { ok: false, says: 'Not saved. Check your internet and try again.' };
  }
}

function ask(question, yes, detail = '') {
  return new Promise(answer => {
    const d = node(`<dialog class="ask"><h2>${esc(question)}</h2>${detail ? `<p>${esc(detail)}</p>` : ''}<div class="end"><button class="btn light" value="no">Go back</button><button class="btn warn" value="yes">${esc(yes)}</button></div></dialog>`);
    d.addEventListener('click', e => { if (e.target === d) d.close(); else if (e.target.value) d.close(e.target.value); });
    d.addEventListener('close', () => { answer(d.returnValue === 'yes'); d.remove(); });
    document.body.append(d);
    d.showModal();
  });
}

// ── Small actions: switches, status buttons, delete ────────────
document.addEventListener('change', async e => {
  const el = e.target;
  if (!el.dataset.quick) return;
  const isSwitch = el.type === 'checkbox', before = isSwitch ? !el.checked : el.defaultValue;
  const a = await post(el.dataset.quick, { [el.name]: isSwitch ? (el.checked ? '1' : '0') : el.value });
  toast(a.says, { wrong: !a.ok });
  if (!a.ok) isSwitch ? el.checked = before : el.value = before;
  else if (!isSwitch) el.defaultValue = el.value;
  if (el.name === 'sold_out') {
    const row = el.closest('[data-row]');
    row.dataset.in = row.dataset.in.replace(' soldout', '') + (el.checked ? ' soldout' : '');
  } else if (isSwitch) el.closest('.row')?.classList.toggle('gone', !el.checked);
});

document.addEventListener('click', async e => {
  const b = e.target.closest('button, a');
  if (!b) return;
  if (b.dataset.status) {
    if (b.dataset.sure && !await ask(b.dataset.sure, b.dataset.yes)) return;
    const url = b.dataset.url;
    b.disabled = true;
    const a = await post(url, { status: b.dataset.status });
    if (!a.ok) { b.disabled = false; toast(a.says, { wrong: true }); return; }
    const undo = async () => { await post(url, { status: a.before }); location.reload(); };
    const card = b.closest('.order');
    if (!card) { sessionStorage.setItem('says', a.says); location.reload(); return; }
    toast(a.says, { undo });
    $$('[data-new-orders]').forEach(c => { c.textContent = a.waiting; c.hidden = !a.waiting; });
    card.classList.add('leaving');
    setTimeout(() => { card.remove(); if (!$('.order')) location.reload(); }, 260);
  } else if (b.dataset.post) {
    if (b.dataset.sure && !await ask(b.dataset.sure, b.dataset.yes || 'Delete', b.dataset.detail)) return;
    const a = await post(b.dataset.post, {});
    if (!a.ok) { toast(a.says, { wrong: true }); return; }
    if (a.go) { clean(); sessionStorage.setItem('says', a.says); location.href = a.go; return; }
    toast(a.says);
    b.closest('[data-row]')?.remove();
  } else if (b.dataset.copy) {
    try { await navigator.clipboard.writeText(b.dataset.copy); toast('Copied.'); } catch { toast('Could not copy.', { wrong: true }); }
  } else if (b.dataset.sheet !== undefined) {
    $('#more').showModal();
  }
});
$('#more')?.addEventListener('click', e => { if (e.target === e.currentTarget) e.currentTarget.close(); });

// ── Renaming a category ────────────────────────────────────────
document.addEventListener('click', e => {
  const b = e.target.closest('[data-rename]');
  if (!b) return;
  const d = node(`<dialog class="ask"><h2>Rename category</h2><label class="field"><span>Name in English</span><input value="${esc(b.dataset.name)}" maxlength="100"></label><label class="field"><span>Name in Bangla</span><input value="${esc(b.dataset.bn)}" maxlength="100" lang="bn"></label><div class="end"><button type="button" class="btn light" data-no>Go back</button><button type="button" class="btn" data-ok>Save</button></div></dialog>`);
  document.body.append(d);
  d.showModal();
  d.addEventListener('close', () => d.remove());
  $('[data-no]', d).onclick = () => d.close();
  $('[data-ok]', d).onclick = async () => {
    const [name, bn] = $$('input', d), a = await post(b.dataset.rename, { name: name.value, bn: bn.value });
    if (!a.ok) { d.close(); toast(a.says, { wrong: true }); return; }
    sessionStorage.setItem('says', a.says); location.reload();
  };
});

// A picture that cannot be loaded leaves an empty square, not a broken sign.
$$('img.thumb').forEach(i => { const gone = () => i.replaceWith(node('<i class="thumb"></i>')); if (i.complete && !i.naturalWidth && i.loading !== 'lazy') gone(); else i.addEventListener('error', gone); });

// ── Searching a list on the page ───────────────────────────────
const find = $('[data-find]');
if (find) {
  const rows = $$('[data-words]'), chips = $$('[data-group]');
  const show = () => {
    const words = plain(find.value).split(/\s+/).filter(Boolean), group = chips.find(c => c.getAttribute('aria-pressed') === 'true')?.dataset.group || '';
    let n = 0;
    rows.forEach(r => {
      const ok = words.every(w => r.dataset.words.includes(w)) && (!group || r.dataset.in.split(' ').includes(group));
      r.hidden = !ok; n += ok;
    });
    $('[data-none]').hidden = n > 0;
  };
  find.addEventListener('input', show);
  chips.forEach(c => c.addEventListener('click', () => { chips.forEach(x => x.setAttribute('aria-pressed', String(x === c))); show(); }));
}

// ── Dragging things into order ─────────────────────────────────
function sortable(list, moved) {
  list.addEventListener('pointerdown', e => {
    const grip = e.target.closest('.grip');
    if (!grip) return;
    const item = grip.closest('[data-item]');
    let from = e.clientY;
    e.preventDefault();
    grip.setPointerCapture(e.pointerId);
    item.classList.add('moving');
    const move = m => {
      item.style.transform = `translateY(${m.clientY - from}px)`;
      const swap = (other, before) => {
        const old = item.offsetTop;
        before ? other.before(item) : other.after(item);
        from += item.offsetTop - old;
        item.style.transform = `translateY(${m.clientY - from}px)`;
        grip.setPointerCapture(e.pointerId);
      };
      const middle = el => { const r = el.getBoundingClientRect(); return r.top + r.height / 2; };
      for (let up; (up = item.previousElementSibling)?.dataset.item !== undefined && middle(item) < middle(up);) swap(up, true);
      for (let down; (down = item.nextElementSibling)?.dataset.item !== undefined && middle(item) > middle(down);) swap(down, false);
      if (m.clientY > innerHeight - 90) scrollBy(0, 8); else if (m.clientY < 70) scrollBy(0, -8);
    };
    const drop = () => {
      grip.removeEventListener('pointermove', move);
      item.classList.remove('moving');
      item.style.transform = '';
      moved();
    };
    grip.addEventListener('pointermove', move);
    ['pointerup', 'pointercancel'].forEach(t => grip.addEventListener(t, drop, { once: true }));
  });
  list.addEventListener('keydown', e => {
    if (!e.target.closest('.grip') || !['ArrowUp', 'ArrowDown'].includes(e.key)) return;
    const item = e.target.closest('[data-item]'), other = e.key === 'ArrowUp' ? item.previousElementSibling : item.nextElementSibling;
    e.preventDefault();
    if (!other) return;
    e.key === 'ArrowUp' ? other.before(item) : other.after(item);
    $('.grip', item).focus();
    moved();
  });
}
const grip = '<button type="button" class="grip" aria-label="Move. Drag, or use the arrow keys">' + icon('grip') + '</button>';
const sorted = $('[data-sort]');  // a list that saves its order at once
if (sorted) sortable(sorted, async () => {
  const a = await post(sorted.dataset.sort, { order: JSON.stringify($$('[data-item]', sorted).map(i => Number(i.dataset.item))) });
  toast(a.says, { wrong: !a.ok });
});

// ── Saving a form ──────────────────────────────────────────────
const form = $('form[data-save]');
let dirty = false;
const state = $('[data-state]');
function changed() { dirty = true; if (state) state.textContent = 'Not saved yet'; }
function clean() { dirty = false; if (state) state.textContent = ''; }
const collect = [];  // pieces that put their value into the form just before it is sent
// Take the person to the box that is wrong and say it there.
function point(field, says) {
  const box = form.elements[field] || $(`[data-pick="${field}"], [data-${field}]`, form);
  if (!box) { toast(says, { wrong: true }); return; }
  if (box.closest('details')) box.closest('details').open = true;
  let place = box.matches('input, select, textarea') ? box : $$('input', box).find(i => i.dataset.f === 'price' && !i.value) || $('input', box) || box;
  const whole = place.closest('.unit') || place;
  place.classList.add('badbox');
  const text = node(`<span class="saysbad" role="alert">${esc(says)}</span>`);
  field === 'sizes' ? box.before(text) : whole.after(text);
  place.focus({ preventScroll: true });
  place.scrollIntoView({ block: 'center' });
}
const unpoint = () => { $$('.saysbad').forEach(e => e.remove()); $$('.badbox').forEach(e => e.classList.remove('badbox')); };
if (form) {
  form.noValidate = true;
  form.addEventListener('input', unpoint);
  form.addEventListener('input', e => { if (!e.target.closest('.add')) changed(); });
  addEventListener('beforeunload', e => { if (dirty) e.preventDefault(); });
  form.addEventListener('submit', async e => {
    e.preventDefault();
    if ($('.busy', form)) { toast('A picture is still being added. One moment.', { wrong: true }); return; }
    const data = new FormData(form), button = $('.savebar .btn');
    collect.forEach(([name, value]) => data.set(name, value()));
    button.disabled = true;
    const a = await post(form.getAttribute('action') || location.pathname, data);
    button.disabled = false;
    unpoint();
    if (!a.ok) { a.field ? point(a.field, a.says) : toast(a.says, { wrong: true }); return; }
    clean();
    if (a.go) { sessionStorage.setItem('says', a.says); location.href = a.go; } else toast(a.says);
  });
  // Enter in a one-line box should not send a half-finished form.
  form.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.matches('input')) e.preventDefault(); });
}
const json = id => JSON.parse($(`#${id}`)?.textContent || 'null');

// ── Choosing products ──────────────────────────────────────────
const products = json('products') || [];
function finder(box, options, choose, label) {
  const input = $('input', box), list = $('ul', box);
  const show = () => {
    const words = plain(input.value).split(/\s+/).filter(Boolean);
    const found = options().filter(o => words.every(w => plain(`${o.name} ${o.bn || ''}`).includes(w))).slice(0, 60);
    list.innerHTML = found.map((o, i) => `<li><button type="button" data-n="${i}">${o.image ? `<img class="thumb" src="${esc(o.image)}" alt="" loading="lazy">` : '<i class="thumb"></i>'}<span>${esc(o.name)}</span><span class="soft num" style="flex:none">${taka(o.price)}</span></button></li>`).join('') || '<li class="soft" style="padding:10px">Nothing found.</li>';
    list.hidden = false;
    $$('button', list).forEach(b => { b.onclick = () => { choose(found[b.dataset.n]); input.value = ''; list.hidden = true; }; });
  };
  input.addEventListener('focus', show);
  input.addEventListener('input', show);
  input.addEventListener('keydown', e => { if (e.key === 'Escape') list.hidden = true; if (e.key === 'Enter') { e.preventDefault(); $('button', list)?.click(); } });
  document.addEventListener('pointerdown', e => { if (!box.contains(e.target)) list.hidden = true; });
}
$$('[data-pick]').forEach(box => {
  const name = box.dataset.pick, most = Number(box.dataset.most) || 999, withQty = box.dataset.qty !== undefined;
  let picked = JSON.parse(box.dataset.value).map(v => withQty ? v : { id: v, qty: 1 });
  box.innerHTML = '<ul class="chosen"></ul><div class="add"><input type="search" placeholder="Add a product" aria-label="Add a product" autocomplete="off"><ul hidden></ul></div>';
  const list = $('.chosen', box);
  const tell = () => { box.dispatchEvent(new CustomEvent('picked', { bubbles: true, detail: picked })); };
  const draw = () => {
    list.innerHTML = picked.map(v => {
      const p = products.find(x => x.id === v.id);
      return p ? `<li data-item="${p.id}">${grip}${p.image ? `<img class="thumb" src="${esc(p.image)}" alt="">` : '<i class="thumb"></i>'}<div class="grow">${esc(p.name)}<div class="soft small num">${taka(p.price)}${p.shown ? '' : ' · hidden from the website'}</div></div>${withQty ? `<input class="qty" type="number" min="1" max="100" inputmode="numeric" value="${v.qty}" aria-label="How many">` : ''}<button type="button" class="ico" data-out aria-label="Remove ${esc(p.name)}">${icon('x')}</button></li>` : '';
    }).join('');
    $('.add', box).hidden = picked.length >= most;
    tell();
  };
  sortable(list, () => { picked = $$('[data-item]', list).map(li => picked.find(v => v.id === Number(li.dataset.item))); changed(); });
  list.addEventListener('click', e => {
    if (!e.target.closest('[data-out]')) return;
    picked = picked.filter(v => v.id !== Number(e.target.closest('li').dataset.item));
    changed(); draw();
  });
  list.addEventListener('change', e => {
    if (!e.target.matches('.qty')) return;
    e.target.value = Math.min(100, Math.max(1, parseInt(e.target.value, 10) || 1));
    picked.find(v => v.id === Number(e.target.closest('li').dataset.item)).qty = Number(e.target.value);
    tell();
  });
  finder($('.add', box), () => products.filter(p => p.shown && !picked.some(v => v.id === p.id)), p => { picked.push({ id: p.id, qty: 1 }); changed(); draw(); });
  collect.push([name, () => JSON.stringify(withQty ? picked : picked.map(v => v.id))]);
  draw();
});

// ── Pictures ───────────────────────────────────────────────────
// Made smaller here, so a photo straight from a phone never slows the shop down.
function toFile(source, sx, sy, sw, sh, longest) {
  const scale = Math.min(1, longest / Math.max(sw, sh)), c = document.createElement('canvas');
  c.width = Math.round(sw * scale); c.height = Math.round(sh * scale);
  const pen = c.getContext('2d');
  pen.imageSmoothingQuality = 'high';
  pen.drawImage(source, sx, sy, sw, sh, 0, 0, c.width, c.height);
  return new Promise(ok => c.toBlob(b => b.type === 'image/webp' ? ok(b) : c.toBlob(ok, 'image/jpeg', .85), 'image/webp', .85));
}
function crop(img, shape) {
  return new Promise(answer => {
    const d = node(`<dialog class="crop"><h2>Place the picture</h2><div class="frame" style="aspect-ratio:${shape}"></div><input type="range" min="1" max="3" step=".01" value="1" aria-label="Bigger or smaller"><p class="note">Drag to move it. Slide to make it bigger.</p><div class="end"><button type="button" class="btn light" data-no>Cancel</button><button type="button" class="btn" data-yes>Use picture</button></div></dialog>`);
    const frame = $('.frame', d), range = $('input', d);
    document.body.append(d);
    d.showModal();
    frame.append(img);
    const W = frame.clientWidth, H = frame.clientHeight, base = Math.max(W / img.naturalWidth, H / img.naturalHeight);
    let k = base, x = (W - img.naturalWidth * k) / 2, y = (H - img.naturalHeight * k) / 2;
    const place = () => {
      x = Math.min(0, Math.max(W - img.naturalWidth * k, x));
      y = Math.min(0, Math.max(H - img.naturalHeight * k, y));
      Object.assign(img.style, { left: `${x}px`, top: `${y}px`, width: `${img.naturalWidth * k}px`, height: `${img.naturalHeight * k}px` });
    };
    const zoom = to => { const cx = (W / 2 - x) / k, cy = (H / 2 - y) / k; k = to; x = W / 2 - cx * k; y = H / 2 - cy * k; place(); };
    range.oninput = () => zoom(base * range.value);
    frame.addEventListener('wheel', e => { e.preventDefault(); range.value = Number(range.value) - e.deltaY / 500; range.oninput(); }, { passive: false });
    frame.addEventListener('pointerdown', e => { frame.setPointerCapture(e.pointerId); });
    frame.addEventListener('pointermove', e => { if (frame.hasPointerCapture(e.pointerId)) { x += e.movementX; y += e.movementY; place(); } });
    let result = null;
    $('[data-yes]', d).onclick = async () => { result = await toFile(img, -x / k, -y / k, W / k, H / k, shape > 1.2 ? 1600 : 1200); d.close(); };
    $('[data-no]', d).onclick = () => d.close();
    d.addEventListener('close', () => { d.remove(); answer(result); });
    place();
  });
}
async function takePicture(file, shape, name) {
  const img = new Image();
  img.src = URL.createObjectURL(file);
  try { await img.decode(); } catch { toast('This picture cannot be opened. Choose a JPG, PNG or WebP.', { wrong: true }); return null; }
  const blob = shape ? await crop(img, shape) : await toFile(img, 0, 0, img.naturalWidth, img.naturalHeight, 1400);
  URL.revokeObjectURL(img.src);
  if (!blob) return null;
  const data = new FormData();
  data.append('image', blob, 'picture');
  data.append('name', name || '');
  const a = await post('/admin/upload', data);
  if (!a.ok) toast(a.says, { wrong: true });
  return a.ok ? a : null;
}
function adder(shape, look, done, name, text = 'Add photo') {
  const el = node(`<label class="addphoto ${look}">${icon('photo')}<span>${text}</span><input type="file" accept="image/*" style="position:absolute;width:1px;min-height:0;height:1px;opacity:0;padding:0"></label>`);
  $('input', el).addEventListener('change', async e => {
    const file = e.target.files[0];
    e.target.value = '';
    e.stopPropagation();
    if (!file) return;
    el.classList.add('busy');
    const a = await takePicture(file, shape, name());
    el.classList.remove('busy');
    if (a) { changed(); done(a); }
  });
  return el;
}
const LOOKS = { '1': '', '0.8': 'tall', '0.75': 'tall', '1.7778': 'wide', '0': 'free' };
$$('[data-photo]').forEach(box => {  // one picture
  const shape = Number(box.dataset.shape), look = LOOKS[box.dataset.shape] || '', field = box.dataset.photo;
  let value = box.dataset.value, shown = box.dataset.src;
  const draw = () => {
    box.replaceChildren();
    if (shown) {
      const el = node(`<div class="photo ${look}"><img src="${esc(shown)}" alt="">${value ? `<button type="button" class="x" aria-label="Remove picture">${icon('x')}</button>` : ''}</div>`);
      if (value) $('.x', el).onclick = () => { value = ''; shown = box.dataset.default || ''; changed(); draw(); };
      box.append(el);
    }
    if (!value) box.append(adder(shape, look, a => { value = a.url; shown = a.shown; draw(); }, () => $('[name=name], [name=title]', form)?.value || field, shown ? 'Change' : 'Add photo'));
  };
  collect.push([field, () => value]);
  draw();
});
$$('[data-photos]').forEach(box => {  // a product's pictures, the first one is the main one
  let list = json('photos');
  const draw = () => {
    box.replaceChildren(...list.map((p, i) => {
      const el = node(`<div class="photo"><img src="${esc(p.shown)}" alt=""><button type="button" class="x" aria-label="Remove picture">${icon('x')}</button>${i ? '<button type="button" class="first">Make main</button>' : '<em>Main photo</em>'}</div>`);
      $('.x', el).onclick = () => { list.splice(i, 1); changed(); draw(); };
      if (i) $('.first', el).onclick = () => { list.unshift(...list.splice(i, 1)); changed(); draw(); };
      return el;
    }));
    if (list.length < 8) box.append(adder(1, '', a => { list.push(a); draw(); }, () => $('[name=name]', form).value));
  };
  collect.push(['photos', () => JSON.stringify(list.map(p => p.url))]);
  draw();
});

// ── Sizes and prices ───────────────────────────────────────────
const sizeBox = $('[data-sizes]');
if (sizeBox) {
  let sizes = json('sizes');
  if (!sizes.some(s => s.main)) sizes[0].main = true;
  let mainSeen = false;
  sizes.forEach(s => { if (s.main && mainSeen) s.main = false; mainSeen ||= s.main; });
  const read = () => $$('.size-row', sizeBox).forEach((r, i) => Object.assign(sizes[i], {
    label: $('[data-f=label]', r).value, price: $('[data-f=price]', r).value, old: $('[data-f=old]', r).value,
    on: $('[data-f=on]', r)?.checked ?? sizes[i].on, main: $('[data-f=main]', r)?.checked ?? true }));
  const draw = () => {
    const many = sizes.length > 1;
    sizeBox.innerHTML = sizes.map((s, i) => `<div class="size-row"><label><span>Size</span><input data-f="label" value="${esc(s.label)}" placeholder="100g" maxlength="50"></label><label><span>Price</span><div class="unit"><input data-f="price" value="${esc(s.price)}" inputmode="decimal"></div></label>${many ? `<button type="button" class="ico" data-out="${i}" aria-label="Remove this size">${icon('x')}</button>` : '<i></i>'}<div class="opts"><label class="old"><span class="soft small">Price before, crossed out (optional)</span><input data-f="old" value="${esc(s.old ?? '')}" inputmode="decimal" style="width:96px;min-height:40px;padding:6px 10px"></label>${many ? `<label><input type="radio" name="_main" data-f="main"${s.main ? ' checked' : ''}><span>Shown first</span></label><label><input type="checkbox" data-f="on"${s.on ? ' checked' : ''}><span>In stock</span></label>` : ''}</div></div>`).join('') + '<button type="button" class="btn light" data-more style="margin-top:12px">Add another size</button>';
  };
  sizeBox.addEventListener('click', e => {
    const b = e.target.closest('button');
    if (!b) return;
    read();
    if (b.dataset.more !== undefined) sizes.push({ label: '', price: '', old: null, on: true, main: false });
    else { const [gone] = sizes.splice(b.dataset.out, 1); if (gone.main) sizes[0].main = true; }
    changed(); draw();
    if (b.dataset.more !== undefined) $$('[data-f=label]', sizeBox).at(-1).focus();
  });
  collect.push(['sizes', () => { read(); return JSON.stringify(sizes); }]);
  draw();
}

const faqBox = $('[data-faqs]');
if (faqBox) {
  const row = f => node(`<div class="faq"><input value="${esc(f.q)}" placeholder="Question" aria-label="Question"><button type="button" class="ico" aria-label="Remove this question">${icon('x')}</button><textarea placeholder="Answer" aria-label="Answer">${esc(f.a)}</textarea></div>`);
  const more = node('<button type="button" class="btn light" style="margin-top:12px">Add a question</button>');
  faqBox.append(...json('faqs').map(row), more);
  more.onclick = () => { more.before(row({ q: '', a: '' })); more.previousElementSibling.querySelector('input').focus(); };
  faqBox.addEventListener('click', e => { const x = e.target.closest('.ico'); if (x) { x.parentElement.remove(); changed(); } });
  collect.push(['faqs', () => JSON.stringify($$('.faq', faqBox).map(r => ({ q: $('input', r).value, a: $('textarea', r).value })))]);
}

// ── Writing: descriptions, pages, blog ─────────────────────────
$$('[data-rich]').forEach(box => {
  const text = $('.rich', box), tools = node('<div class="tools" role="toolbar" aria-label="Text style"></div>');
  text.contentEditable = 'true';
  document.execCommand('defaultParagraphSeparator', false, 'p');
  const run = (command, value) => { text.focus(); document.execCommand(command, false, value); changed(); };
  const add = (label, title, work) => {
    const b = node(`<button type="button" title="${title}" aria-label="${title}">${label}</button>`);
    b.onmousedown = e => e.preventDefault();  // keep what is selected
    b.onclick = work;
    tools.append(b);
  };
  add('<b>B</b>', 'Bold', () => run('bold'));
  add('Heading', 'Heading', () => run('formatBlock', document.queryCommandValue('formatBlock') === 'h3' ? 'p' : 'h3'));
  add('• List', 'List', () => run('insertUnorderedList'));
  add('Link', 'Link', () => {
    const url = prompt('Where should the link go?', 'https://');
    if (url && /^(https:\/\/|\/|mailto:|tel:)./.test(url)) run('createLink', url);
  });
  if (box.dataset.pictures !== undefined) add('Picture', 'Picture', () => {
    const input = node('<input type="file" accept="image/*">'), at = getSelection().rangeCount ? getSelection().getRangeAt(0) : null;
    input.onchange = async () => {
      if (!input.files[0]) return;
      const a = await takePicture(input.files[0], 0, 'blog');
      if (!a) return;
      text.focus();
      if (at && text.contains(at.startContainer)) { getSelection().removeAllRanges(); getSelection().addRange(at); }
      run('insertHTML', `<p><img src="${esc(a.shown)}" alt=""></p>`);
    };
    input.click();
  });
  text.addEventListener('paste', e => { e.preventDefault(); document.execCommand('insertText', false, e.clipboardData.getData('text/plain')); });
  text.before(tools);
  collect.push([box.dataset.rich, () => text.textContent.trim() || $('img', text) ? text.innerHTML : '']);
});

// ── Products of an order ───────────────────────────────────────
const lineBox = $('[data-lines]');
if (lineBox) {
  const lines = json('lines'), options = json('options'), list = $('.chosen', lineBox);
  const value = name => Number(form.elements[name].value.replace(/,/g, '')) || 0;
  const sums = () => {
    const goods = lines.reduce((s, l) => s + l.price * l.qty, 0);
    $('[data-goods]').textContent = taka(goods);
    $('[data-total]').textContent = taka(goods - Math.min(goods, value('discount')) + value('charges'));
  };
  const draw = () => {
    list.innerHTML = lines.map((l, i) => `<li><div class="grow">${esc(l.name)}<div class="soft small num">${taka(l.price)} each</div></div><input class="qty" data-n="${i}" type="number" min="1" max="1000" inputmode="numeric" value="${l.qty}" aria-label="How many"><button type="button" class="ico" data-out="${i}" aria-label="Remove ${esc(l.name)}">${icon('x')}</button></li>`).join('');
    sums();
  };
  list.addEventListener('change', e => { lines[e.target.dataset.n].qty = Math.min(1000, Math.max(1, parseInt(e.target.value, 10) || 1)); draw(); });
  list.addEventListener('click', e => { const b = e.target.closest('[data-out]'); if (b) { lines.splice(b.dataset.out, 1); changed(); draw(); } });
  finder($('.add', lineBox), () => options, o => {
    const same = lines.find(l => l.id === o.id && (l.type || 'product') === o.type && l.name === o.name);
    same ? same.qty++ : lines.push({ ...o, qty: 1 });
    changed(); draw();
  });
  form.addEventListener('input', sums);
  collect.push(['items', () => JSON.stringify(lines)]);
  draw();
}

// ── A set: what its products cost one by one ───────────────────
const setPrice = $('[data-set-price]');
if (setPrice) {
  let apart = 0;
  const say = () => {
    const less = apart - (Number(setPrice.value) || 0);
    $('[data-apart]').textContent = apart ? `One by one these cost ${taka(apart)}. ${setPrice.value ? less > 0 ? `The set saves the customer ${taka(less)} (${Math.round(less / apart * 100)}%).` : 'The set is not cheaper.' : ''}` : 'Choose the products first.';
  };
  document.addEventListener('picked', e => { apart = e.detail.reduce((s, v) => s + (products.find(p => p.id === v.id)?.price || 0) * v.qty, 0); say(); });
  $$('[data-pick]').forEach(b => { apart = JSON.parse(b.dataset.value).reduce((s, v) => s + (products.find(p => p.id === v.id)?.price || 0) * v.qty, 0); });
  setPrice.addEventListener('input', say);
  say();
}

// ── Customer photos ────────────────────────────────────────────
$$('[data-shots]').forEach(box => {
  const kind = box.dataset.shots, list = json(kind), about = json('about');
  const edit = p => {
    const d = node(`<dialog class="ask"><h2>Photo details</h2><label class="field"><span>Customer's name</span><input data-f="name" value="${esc(p.name)}"></label>${kind === 'reviews' ? `<label class="field"><span>What the review says</span><textarea data-f="text">${esc(p.text)}</textarea><small>Read aloud to blind visitors, and helps Google.</small></label><label class="field"><span>Which product is it about?</span><select data-f="about"><option value="">Bohubrihi in general</option>${about.map(([v, t]) => `<option value="${esc(v)}"${(p.about || [])[0] === v ? ' selected' : ''}>${esc(t)}</option>`).join('')}</select><small>It also shows on that product's page.</small></label>` : ''}<div class="end"><button type="button" class="btn warn" data-gone>Delete</button><button type="button" class="btn" data-ok>Done</button></div></dialog>`);
    document.body.append(d);
    d.showModal();
    $('[data-ok]', d).onclick = () => {
      p.name = $('[data-f=name]', d).value;
      if (kind === 'reviews') { p.text = $('[data-f=text]', d).value; const a = $('[data-f=about]', d).value; if (a !== ((p.about || [])[0] || '')) p.about = a ? [a] : []; }
      changed(); d.close();
    };
    $('[data-gone]', d).onclick = () => { list.splice(list.indexOf(p), 1); changed(); d.close(); toast('Taken out. Tap Save to keep it that way.'); };
    d.addEventListener('close', () => { d.remove(); draw(); });
  };
  const draw = () => {
    box.replaceChildren(adder(.8, 'tall', a => { const p = { img: a.url, src: a.shown, name: '', text: '', about: [] }; list.unshift(p); draw(); edit(p); }, () => kind), ...list.map((p, i) => {
      const el = node(`<div class="shot${p.off ? ' hid' : ''}"><img src="${esc(p.src)}" alt="${esc(p.text)}" loading="lazy"><span class="n">${p.off ? 'Hidden' : esc(p.name) || '&nbsp;'}</span><div><button type="button" class="ico" data-up aria-label="Move earlier"${i ? '' : ' disabled style="opacity:.3"'}>${icon('left')}</button><button type="button" class="ico" data-hide aria-label="${p.off ? 'Show' : 'Hide'}">${icon(p.off ? 'eyeoff' : 'eye')}</button><button type="button" class="ico" data-edit aria-label="Details">${icon('pen')}</button></div></div>`);
      $('[data-up]', el).onclick = () => { list.splice(i - 1, 0, ...list.splice(i, 1)); changed(); draw(); };
      $('[data-hide]', el).onclick = () => { p.off = !p.off; changed(); draw(); };
      $('[data-edit]', el).onclick = () => edit(p);
      return el;
    }));
    $('.addphoto', box).style.width = 'auto';
  };
  collect.push([kind, () => JSON.stringify(list)]);
  draw();
});

// ── Showing a part of a form only when it matters ──────────────
$$('[data-when]').forEach(el => {
  const [name, value] = el.dataset.when.split('=');
  const show = () => { el.hidden = form.elements[name].value !== value; };
  form.addEventListener('change', show);
  show();
});

// ── Offers: what the discount means in taka ────────────────────
const example = $('[data-example]');
if (example) {
  let first = products[0];
  const say = () => {
    const p = form.elements.what.value === 'all' ? products[0] : first, n = Number(form.elements.percent.value);
    example.textContent = p && n >= 1 && n <= 80 ? `For example, ${p.name}: ${taka(p.price)} becomes ${taka(Math.floor(p.price * (100 - n) / 100 + .5))}.` : '';
  };
  document.addEventListener('picked', e => { first = products.find(p => p.id === e.detail[0]?.id) || products[0]; say(); });
  form.addEventListener('input', say);
  say();
}
const unit = $('[data-unit]');
if (unit) {
  const show = () => unit.classList.toggle('pct', form.elements.kind.value === 'percent');
  form.addEventListener('change', show);
  show();
}

// ── Sales chart ────────────────────────────────────────────────
const chart = $('[data-chart]');
if (chart) {
  const days = json('chart'), top = Math.max(...days.map(d => d.sales)), nice = [1, 2, 2.5, 5, 10].map(n => n * 10 ** Math.floor(Math.log10(top || 100))).find(n => n >= top) || 100;
  chart.innerHTML = `<div class="top"><span>${taka(nice)}</span></div>` + days.map((d, i) => `<button type="button" data-n="${i}" aria-label="${d.day}: ${taka(d.sales)}, ${d.orders} orders"><i style="height:${d.sales ? Math.max(2, d.sales / nice * 100) : 0}%"></i></button>`).join('');
  const tip = node('<div class="tip" hidden></div>');
  chart.append(tip);
  const show = b => {
    const d = days[b.dataset.n], half = 90, x = b.offsetLeft + b.offsetWidth / 2;
    tip.textContent = `${d.day}: ${taka(d.sales)} · ${d.orders} ${d.orders === 1 ? 'order' : 'orders'}`;
    tip.style.left = `${Math.min(chart.clientWidth - half, Math.max(half, x))}px`;
    tip.hidden = false;
  };
  ['pointerover', 'focusin'].forEach(t => chart.addEventListener(t, e => { const b = e.target.closest('button'); if (b) show(b); }));
  ['pointerleave', 'focusout'].forEach(t => chart.addEventListener(t, () => { tip.hidden = true; }));
}
