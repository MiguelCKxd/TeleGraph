'use strict';

// The native scanner and the photo decoder stay on the device. A browser without
// the bridge can read a camera capture or a file if it supports BarcodeDetector.
const nativeQR = () => PLATFORM === 'Android' || PLATFORM === 'iOS';
const canScanQR = () => nativeQR() || typeof BarcodeDetector === 'function' && typeof createImageBitmap === 'function';

function scanContactQR() {
  const account = state.account, revision = state.accountRevision;
  const current = () => account && state.account === account && revision === state.accountRevision && !state.locked;
  if (!current() || !canScanQR()) return;
  async function scan(photo) {
    if (!current()) return;
    let file;
    try {
      let result;
      if (!nativeQR()) {
        keepUnlocked(120);
        const picker = h('input', {type:'file', accept:'image/*', capture:photo ? null : 'environment'});
        const picked = await new Promise(resolve => {
          picker.onchange = () => resolve(picker.files[0]);
          picker.oncancel = () => resolve(null);
          picker.click();
        });
        if (!picked || !current()) return;
        const detector = new BarcodeDetector({formats:['qr_code']});
        const image = await createImageBitmap(picked);
        try {
          const text = (await detector.detect(image))[0]?.rawValue || '';
          result = {text, login:/^tg:\/\/login\?/i.test(text.trim())};
        } finally { image.close(); }
      } else if (photo) {
        file = await pickOnePhoto();
        if (!file || !current()) return;
        result = await api('scan_qr_photo', {key:file.key});
        file = null; // scan_qr_photo removes the staged picture on success.
      } else result = await scanQRWithCamera();
      if (!current()) return;
      if (!result?.text) { if (photo || !nativeQR()) toast(t('No QR code found in this photo.'), 'error'); return; }
      if (result.login) { approveScanned(result); return; }
      const found = await api('qr_person', {text:result.text, account});
      if (!current()) return;
      if (found.chat) openProfile(found.chat);
      else if (/^https?:\/\//i.test(found.link)) {
        confirmThen(t('Open') + ' ' + found.link, () => { if (current()) openUrl(found.link); }, 'primary');
      } else toast(t('This QR code does not belong to a Telegram account.'), 'error');
    } catch (error) {
      if (current()) toast(error.message, 'error');
    } finally {
      if (file?.key) api('discard_files', {keys:[file.key]}).catch(() => {});
    }
  }
  sheet(t('Scan QR code'), [[t('Camera'), () => scan(false)], [t('From a photo'), () => scan(true)]]);
}

// Keep the four-module quiet zone and use integer pixels. The server encodes
// with error correction Q to allow the small paper plane at the centre.
function drawContactQR(canvas, data, pair, marks, images) {
  const ctx = canvas.getContext('2d'), side = canvas.width;
  const gradient = ctx.createLinearGradient(0, 0, 0, side);
  gradient.addColorStop(0, pair[0]); gradient.addColorStop(1, pair[1]);
  ctx.fillStyle = gradient; ctx.fillRect(0, 0, side, side);
  ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.globalAlpha = 0.26;
  for (let y = 0; marks.length && y < 10; y++) {
    for (let x = 0; x < 11; x++) {
      const mark = marks[(x + 3 * y) % marks.length], image = images.get(mark.emoji_id);
      const dx = (x + (y % 2) / 2) * 112, dy = 36 + y * 112, size = (x + y) % 3 ? 62 : 92;
      if (image?.naturalWidth) ctx.drawImage(image, dx - size / 2, dy - size / 2, size, size);
      else { ctx.font = size + 'px system-ui'; ctx.fillStyle = 'white'; ctx.fillText(mark.emoji, dx, dy); }
    }
  }
  ctx.globalAlpha = 1;
  function box(x, y, w, height, radius) {
    ctx.beginPath();
    if (ctx.roundRect) ctx.roundRect(x, y, w, height, radius);
    else ctx.rect(x, y, w, height);
    ctx.fill();
  }
  const count = data.matrix.length, cell = Math.floor(850 / (count + 8)), width = count * cell;
  const left = Math.floor((side - width) / 2), top = left - 48;
  ctx.fillStyle = '#fff'; box(108, 58, 864, 964, 68);
  ctx.fillStyle = '#000'; ctx.font = 'bold 53px system-ui';
  ctx.fillText(data.label || data.name, side / 2, 942, 780);
  for (let y = 0; y < count; y++) {
    for (let x = 0; x < count; x++) {
      if (!data.matrix[y][x] || Math.hypot(x + 0.5 - count / 2, y + 0.5 - count / 2) < count * 0.105) continue;
      const finder = y < 7 && (x < 7 || x >= count - 7) || y >= count - 7 && x < 7;
      box(left + x * cell, top + y * cell, cell, cell, finder ? 0 : cell * 0.25);
    }
  }
  ctx.save(); ctx.translate(left + width / 2, top + width / 2); ctx.scale(width / 600, width / 600);
  ctx.fillStyle = pair[1]; ctx.beginPath(); ctx.arc(0, 0, 49, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.moveTo(-33, -2); ctx.lineTo(31, -27);
  ctx.lineTo(20, 26); ctx.lineTo(-8, 6); ctx.lineTo(18, -16); ctx.lineTo(-16, 3); ctx.fill();
  ctx.restore();
}

let qrStyleWrite = Promise.resolve();
async function contactQR(peer = null) {
  const account = state.account, revision = state.accountRevision;
  const owner = () => account && state.account === account && revision === state.accountRevision && !state.locked;
  if (!owner() || window.tgNativeDialogs?.sync()) return;
  const layer = document.getElementById('sheet-layer');
  const panel = h('div', {class:'sheet form qr-card', onclick:event => event.stopPropagation()});
  const live = () => owner() && currentSheetPanel === panel && panel.isConnected;
  const command = (title, use) => button(title, () => { if (live() && !busy) use(); });
  const canvas = h('canvas', {width:1080, height:1080, role:'img'});
  const notice = h('div', {class:'muted small', role:'status'}, t('Cargando...'));
  const actions = h('div', {class:'actions'});
  const options = h('div', {class:'qr-options'});
  const palette = h('div', {class:'qr-options'});
  const controller = new AbortController();
  const images = new Map();
  let data, style, saved, gifts, section = '', version = 0, busy = false, choosing = false;
  function show() {
    layer.replaceChildren(panel); activateSheet(layer); layer.onclick = closeSheet;
  }
  function dropImagesExcept(needed) {
    for (const [id, image] of images) if (!needed?.has(id)) {
      image.onload = null; image.removeAttribute('src'); images.delete(id);
    }
  }
  panel.onDismiss = () => {
    if (choosing) return;
    controller.abort(); dropImagesExcept();
    canvas.width = canvas.height = 0;
  };
  panel.append(h('div', {class:'qr-heading'}, h('h3', {}, t('QR code')), button(t('Cerrar'), closeSheet)), notice);
  show();
  try {
    await qrStyleWrite;
    if (!live()) return;
    data = await api('qr_code', {peer, account}, controller.signal);
    if (!live()) return;
    if (!data?.link || !data.matrix?.length || data.matrix.some(row => row?.length !== data.matrix.length)) throw new Error(t('Error'));
  } catch (error) {
    if (live()) notice.replaceChildren(error.message, command(t('Reintentar'), () => contactQR(peer)));
    return;
  }
  style = data.mine ? data.style : null;
  if (style?.kind === 'emoji' && !style.emojis) style = {kind:'emoji', color:style.color || 0, emojis:[style]};
  if (style?.kind === 'gift' && !style.gifts) style = {kind:'gift', gifts:[style.gift]};
  saved = style;
  const colors = data.colors || [];
  const pair = colors => {
    const [top, bottom] = (colors || []).filter(color => /^#[0-9a-f]{6}$/i.test(color));
    return [top || '#3a3a3c', bottom || top || '#1c1c1e'];
  };
  const makeColor = color => color ? {kind:'color', color} : null;
  function paint() {
    if (!live()) return;
    const marks = style?.emojis || style?.gifts?.map(gift => ({emoji:'🎁', emoji_id:gift.background_emoji_id || gift.emoji})) || [];
    const gradient = pair(style?.gifts?.[0]?.colors || colors[style?.color || 0]);
    dropImagesExcept(new Set(marks.map(mark => mark.emoji_id)));
    for (const mark of marks) {
      const id = mark.emoji_id;
      if (!id || images.has(id) || !/^\d+$/.test(id)) continue;
      const image = new Image();
      images.set(id, image); image.onload = paint;
      image.src = stickerUrl(id);
    }
    drawContactQR(canvas, data, gradient, marks, images);
  }
  function choose(next) {
    if (!live() || !data.mine) return;
    style = next; notice.textContent = '';
    const request = ++version;
    redraw();
    // A rapid second tap supersedes a queued write. Reopening also waits for
    // pending saves, so an old answer cannot replace the last visible choice.
    qrStyleWrite = qrStyleWrite.then(async () => {
      if (request !== version || !owner()) return;
      try { await api('set_qr_style', {style:next, account}); saved = next; }
      catch (error) {
        if (request !== version || !owner()) return;
        style = saved; notice.textContent = error.message; redraw();
      }
    });
  }
  function toggle(item, gift = false) {
    const values = gift ? style?.gifts || [] : style?.emojis || [];
    const key = value => gift ? value.id : value.emoji_id || value.emoji;
    const items = values.filter(value => key(value) !== key(item));
    if (items.length === values.length) items.push(item);
    const color = style?.color || 0;
    if (gift) choose(items.length ? {kind:'gift', gifts:items.slice(-6)} : null);
    else choose(items.length ? {kind:'emoji', color, emojis:items.slice(-6)} : makeColor(color));
  }
  function pickEmoji() {
    choosing = true;
    const resume = () => {
      choosing = false;
      if (owner() && !currentSheetPanel) { show(); redraw(); }
      else panel.onDismiss();
    };
    stickerPicker(true, doc => {
      resume();
      toggle({emoji:doc.emoji || '⭐', emoji_id:doc.standard ? null : String(doc.id)});
    }, false, false, resume, true);
  }
  async function pickGifts() {
    if (section === 'gifts') { section = ''; redraw(); return; }
    if (gifts) { section = 'gifts'; redraw(); return; }
    busy = true; notice.textContent = t('Cargando...');
    try {
      gifts = await api('qr_gifts', {account}, controller.signal);
      if (live()) { section = 'gifts'; notice.textContent = ''; redraw(); }
    } catch (error) { if (live()) notice.textContent = error.message; }
    finally { busy = false; }
  }
  function tile(colors, label, active, use, art) {
    return h('button', {class:'qr-tile', title:label, 'aria-label':label, 'aria-pressed':String(active),
      style:'background:linear-gradient(' + pair(colors).join(',') + ')', onclick:() => { if (live() && !busy) use(); }}, art);
  }
  function thumbnail(id, alt) {
    if (!/^\d+$/.test(id)) return alt;
    return lazySrc(h('img', {class:'custom-emoji', alt, decoding:'async'}), stickerUrl(id));
  }
  function redraw() {
    if (!live()) return;
    paint();
    if (!data.mine) return;
    options.replaceChildren(command(t('Colors'), () => { section = section === 'colors' ? '' : 'colors'; redraw(); }),
      command(t('Emoji'), pickEmoji));
    if (feature('stars_gifts')) options.append(command(t('Gifts'), pickGifts));
    if (style?.kind === 'emoji') {
      options.append(command(t('Remove emoji'), () => choose(makeColor(style.color))));
      for (const item of style.emojis) {
        const remove = command(thumbnail(item.emoji_id, item.emoji), () => toggle(item));
        remove.setAttribute('aria-label', t('Remove emoji') + ' ' + item.emoji); options.append(remove);
      }
    } else if (style?.kind === 'gift') options.append(command(t('Remove gift'), () => choose(null)));
    palette.replaceChildren();
    if (section === 'colors') colors.forEach((value, i) => {
      palette.append(tile(value, t('Colors') + ' ' + (i + 1), style?.kind !== 'gift' && (style?.color || 0) === i,
        () => choose(style?.kind === 'emoji' ? {...style, color:i} : makeColor(i))));
    });
    if (section === 'gifts') {
      if (!gifts.length) palette.append(t('No gifts yet') + ' · ' + t('Use any collectible gift you own to design your QR code.'));
      for (const gift of gifts) palette.append(tile(gift.colors, gift.title || t('Gifts'),
        !!style?.gifts?.some(item => item.id === gift.id), () => toggle(gift, true),
        thumbnail(gift.emoji, '🎁')));
    }
  }
  async function save(share) {
    busy = true;
    let key;
    try {
      // A quick tap on Save can beat the pattern image. Give local stills a
      // moment to decode, then keep the emoji fallback on a slow connection.
      const pending = [...images.values()].filter(img => !img.complete && img.decode);
      if (pending.length) {
        await Promise.race([Promise.allSettled(pending.map(img => img.decode())), new Promise(resolve => setTimeout(resolve, 900))]);
        if (!live()) return;
        paint();
      }
      const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
      if (!live()) return;
      if (!blob) throw new Error(t('Error'));
      const name = 'TeleGraph-QR.png';
      if (nativeQR()) {
        // Stage only on the app's local bridge, as for any picture saved to Photos.
        const response = await fetch('/upload?' + resourceAuth() + '&name=' + name, {
          method:'POST', headers:{'Content-Type':'application/octet-stream'}, body:blob});
        if (!response.ok) throw new Error('HTTP ' + response.status);
        key = (await response.json()).result?.key;
        if (!live()) return;
        if (!key) throw new Error(t('Error'));
        keepUnlocked(120);
        const request = {key, action:share ? 'share' : 'save_gallery', account};
        key = null; // Only the bridge knows when the system has finished reading.
        const result = await api('qr_export', request);
        if (!share && live()) notice.textContent = result.opened ? t('Image saved to Photos.') : t('Error');
      } else if (share) {
        const files = [new File([blob], name, {type:blob.type})];
        await navigator.share(navigator.canShare?.({files}) ? {files} : {text:data.link});
      } else {
        const url = URL.createObjectURL(blob);
        const link = h('a', {download:name, href:url});
        document.body.append(link); link.click(); link.remove();
        setTimeout(() => URL.revokeObjectURL(url), 30000);
      }
    } catch (error) {
      if (live() && error.name !== 'AbortError') notice.textContent = error.message;
    } finally {
      if (key) api('discard_files', {keys:[key]}).catch(() => {});
      busy = false;
    }
  }
  notice.textContent = '';
  canvas.setAttribute('aria-label', t('QR code') + ' · ' + data.label);
  actions.append(command(t('Copy link'), () => copy(data.link)), command(t('Save'), () => save(false)));
  if (nativeQR() || navigator.share) actions.append(command(t('Share…'), () => save(true)));
  if (canScanQR()) actions.append(command(t('Scan QR code'), scanContactQR));
  panel.append(canvas, h('bdi', {class:'muted small'}, data.link));
  if (data.mine) panel.append(options, palette);
  panel.append(actions);
  redraw();
}
