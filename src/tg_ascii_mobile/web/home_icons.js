/* Local editor for the web design and devices without a native editor.
   Only the flattened PNG reaches the local file/share bridge. */
function openHomeIconEditor(isCurrent) {
  const account = state.account;
  const layer = document.getElementById('sheet-layer');
  const panel = h('div', {class:'sheet form icon-studio', onclick:e => e.stopPropagation()});
  const canvas = h('canvas', {width:1024, height:1024, 'aria-label':t('Preview')});
  const ctx = canvas.getContext('2d');
  const note = h('div', {role:'status', class:'muted'});
  let source, turn = 0, closed = false, drawing = 0, serial = 0;
  const live = () => !closed && panel.isConnected && isCurrent();
  const choice = items => h('select', {onchange:update},
    items.map(([value, name]) => h('option', {value}, name)));
  const range = (min, max, value) => h('input', {type:'range', min, max, value, oninput:update});
  const picker = value => h('input', {type:'color', value, oninput:update});
  const row = (label, field) => h('label', {}, label, field);
  const shape = choice([['auto',t('Automatic')], ['circle',t('Circle')],
    ['square',t('Square')], ['rounded',t('Rounded')]]);
  const bg = choice([['clear',t('Transparent')], ['solid',t('Color')], ['gradient',t('Gradient')]]);
  const zoom = range(20, 500, 100), x = range(-100,100,0), y = range(-100,100,0);
  const angle = range(0,360,45), radius = range(0,50,22);
  const first = picker('#3688ff'), last = picker('#873eff');
  const corners = row(t('Corner radius'),radius), tilt = row(t('Angle'),angle);
  const colors = h('div', {class:'icon-tools'}, row(t('Background color'),first), row(t('Color'),last));
  const filename = h('input', {type:'text', maxlength:60, value:'TeleGraph', autocomplete:'off'});
  const exportButton = button(t('Export icon'), save);
  exportButton.disabled = true;

  function update() {
    corners.hidden = shape.value !== 'rounded';
    colors.hidden = bg.value === 'clear';
    last.parentElement.hidden = tilt.hidden = bg.value !== 'gradient';
    if (!drawing && !closed) drawing = requestAnimationFrame(paint);
  }
  function paint() {
    drawing = 0;
    ctx.clearRect(0,0,1024,1024);
    if (!source) return;
    ctx.save();
    const r = shape.value === 'circle' ? 512 : shape.value === 'rounded' ? radius.value * 10.24 : 0;
    if (r) {
      ctx.beginPath();
      ctx.moveTo(512,0);
      for (const [a,b,c,d] of [[1024,0,1024,512],[1024,1024,512,1024],[0,1024,0,512],[0,0,512,0]]) {
        ctx.arcTo(a,b,c,d,r);
      }
      ctx.closePath();
      ctx.clip();
    }
    if (bg.value !== 'clear') {
      ctx.fillStyle = first.value;
      if (bg.value === 'gradient') {
        const a = angle.value * Math.PI / 180;
        const w = Math.cos(a), v = Math.sin(a), distance = (Math.abs(w) + Math.abs(v)) * 512;
        const gradient = ctx.createLinearGradient(512-w*distance,512-v*distance,512+w*distance,512+v*distance);
        gradient.addColorStop(0,first.value);
        gradient.addColorStop(1,last.value);
        ctx.fillStyle = gradient;
      }
      ctx.fillRect(0,0,1024,1024);
    }
    const scale = 1024 / Math.min(source.width, source.height) * zoom.value / 100;
    const dx = (turn%2 ? source.height : source.width) * scale / 2;
    const dy = (turn%2 ? source.width : source.height) * scale / 2;
    ctx.translate(512 + x.value * Math.max(512,dx) / 100, 512 + y.value * Math.max(512,dy) / 100);
    ctx.rotate(turn * Math.PI / 2);
    ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(source,-source.width*scale/2,-source.height*scale/2,source.width*scale,source.height*scale);
    ctx.restore();
  }

  const fingers = new Map();
  function point() {
    const [a,b] = fingers.values();
    return !b ? {...a, span:0} : {x:(a.x+b.x)/2, y:(a.y+b.y)/2, span:Math.hypot(a.x-b.x,a.y-b.y)};
  }
  canvas.onpointerdown = e => {
    if (!source || fingers.size >= 2) return;
    canvas.setPointerCapture(e.pointerId);
    fingers.set(e.pointerId,{x:e.clientX,y:e.clientY});
  };
  canvas.onlostpointercapture = e => fingers.delete(e.pointerId);
  canvas.onpointermove = e => {
    if (!fingers.has(e.pointerId)) return;
    const before = point();
    fingers.set(e.pointerId,{x:e.clientX,y:e.clientY});
    const after = point(), side = canvas.getBoundingClientRect().width;
    if (before.span && after.span) zoom.value = zoom.value * after.span / before.span;
    const scale = zoom.value / 100 / Math.min(source.width,source.height);
    x.value = Number(x.value) + 200*(after.x-before.x)/side/Math.max(1,(turn%2 ? source.height : source.width)*scale);
    y.value = Number(y.value) + 200*(after.y-before.y)/side/Math.max(1,(turn%2 ? source.width : source.height)*scale);
    update();
  };
  function reset() {
    turn = 0; fingers.clear();
    for (const field of [x,y,angle,zoom,radius,first,last]) field.value = field.defaultValue;
    shape.selectedIndex = bg.selectedIndex = 0;
    update();
  }
  async function load(file) {
    if (!file || !live()) return;
    const id = ++serial;
    if (file.size > 32*1024*1024) { note.textContent = t('Image is too large'); return; }
    if (!/^image\/(png|jpeg|webp|gif|heic|heif|avif)$/i.test(file.type)) {
      note.textContent = t('Unavailable on this device.'); return;
    }
    const image = new Image(), url = URL.createObjectURL(file);
    try {
      image.src = url;
      await image.decode();
      if (!live() || id !== serial) return;
      const w = image.naturalWidth, hgt = image.naturalHeight;
      if (!w || !hgt || w*hgt > 50000000) { note.textContent = t('Image is too large'); return; }
      const ratio = Math.min(1,2048/Math.max(w,hgt));
      const next = h('canvas',{width:Math.max(1,Math.round(w*ratio)),height:Math.max(1,Math.round(hgt*ratio))});
      next.getContext('2d').drawImage(image,0,0,next.width,next.height);
      if (source) source.width = 0;
      source = next;
      note.textContent = '';
      exportButton.disabled = false;
      reset();
    } catch {
      if (id === serial && live()) note.textContent = t('Unavailable on this device.');
    } finally { URL.revokeObjectURL(url); }
  }
  function choose(capture) {
    const input = h('input',{type:'file',accept:'image/*',capture});
    input.onchange = () => load(input.files[0]);
    input.click();
  }
  async function paste() {
    try {
      for (const item of await navigator.clipboard.read()) {
        const type = item.types.find(itemType => itemType.startsWith('image/'));
        if (type) return load(await item.getType(type));
      }
    } catch {}
    if (live()) note.textContent = t('No image on the clipboard.');
  }
  panel.onpaste = e => {
    if (e.clipboardData?.files.length) { e.preventDefault(); load(e.clipboardData.files[0]); }
  };
  async function save() {
    if (!live() || !source || exportButton.disabled) return;
    exportButton.disabled = true;
    let key;
    try {
      cancelAnimationFrame(drawing); paint();
      const blob = await new Promise(resolve => canvas.toBlob(resolve,'image/png'));
      if (!live() || !blob) return;
      if (['iOS','Android'].includes(PLATFORM)) {
        const res = await fetch('/upload?' + resourceAuth() + '&name=TeleGraph.png',
          {method:'POST',headers:{'Content-Type':'application/octet-stream'},body:blob});
        if (!res.ok) throw new Error();
        key = (await res.json()).result?.key;
        if (!live()) return;
        if (!key) throw new Error();
        const result = await api('qr_export',{key,action:'share',account});
        if (!result.opened) throw new Error();
        key = null;
      } else {
        const url = URL.createObjectURL(blob);
        const name = filename.value.replace(/[^\p{L}\p{N} _-]/gu,'').trim() || 'TeleGraph';
        h('a',{href:url,download:name+'.png'}).click();
        setTimeout(() => URL.revokeObjectURL(url),20000);
      }
      if (live()) note.textContent = t('Image exported.');
    } catch { if (live()) note.textContent = t('Could not save changes.'); }
    finally {
      if (key) api('discard_files',{keys:[key]}).catch(() => {});
      exportButton.disabled = !source;
    }
  }

  const mobile = ['Android','iOS'].includes(PLATFORM);
  panel.append(h('h3',{},t('Custom app icon')),
    h('div',{class:'icon-tools'},button(t('Files'), () => choose()),
      mobile ? button(t('Camera'), () => choose('environment')) : null,
      navigator.clipboard?.read ? button(t('Paste image'),paste) : null),
    canvas,note,h('div',{class:'icon-tools'}, button(t('Rotate'), () => {turn=(turn+1)%4;update();}),
      button(t('Reset'),reset)), row(t('Zoom'),zoom),row(t('Horizontal position'),x),
    row(t('Vertical position'),y),row(t('Shape'),shape),corners,row(t('Background'),bg),colors,tilt);
  if (!mobile) panel.append(row(t('Name'),filename));
  if (PLATFORM === 'iOS') panel.append(h('strong',{},t('Create in Shortcuts')),
    h('div',{},t('Save the PNG to Files. Open Shortcuts and add the Open App action for TeleGraph.')),
    h('div',{},t('Choose Add to Home Screen, tap the icon, select the PNG in Files and enter the name.')));
  panel.append(h('div',{class:'actions icon-tools'},button(t('Cancelar'),() => closeSheet()), exportButton));
  panel.onDismiss = () => {
    closed = true; ++serial; fingers.clear(); cancelAnimationFrame(drawing);
    if (source) source.width = 0;
    source = null; canvas.width = 0;
  };
  layer.replaceChildren(panel); activateSheet(layer); layer.onclick = closeSheet; update();
}
