// One offscreen decoder for the native app, never a WebView per sticker.
// Rasterise a short loop once. Native views share its frames and own playback.
(() => {
  'use strict';
  const event = (element, name, signal) => new Promise((resolve, reject) => {
    const timer = setTimeout(() => finish(false), 3500);
    const success = () => finish(true);
    const failure = () => finish(false);
    function finish(ok) {
      clearTimeout(timer);
      signal.removeEventListener('abort', failure);
      element.removeEventListener(name, success);
      element.removeEventListener('error', failure);
      if (ok) resolve(); else reject(new Error('decode'));
    }
    signal.addEventListener('abort', failure, {once: true});
    element.addEventListener(name, success);
    element.addEventListener('error', failure);
  });

  // One strip of tiles laid out in six columns. Limit decoded size even for
  // a pack with very long or malformed documents.
  async function frames(seconds, size, signal, draw, batch = 1) {
    if (!Number.isFinite(seconds) || seconds <= 0 || seconds > 10) return '';
    // 5.0.1: 24 frames a second (it was 18, capped at 24/36 frames: a 3 s sticker played at 12 a second and an
    // emoji at 8, and both looked slow and jerky). Big stickers stop at 60 frames to bound their memory.
    const count = Math.max(2, Math.min(size >= 192 ? 60 : 72, Math.ceil(seconds * 24)));
    const canvas = document.createElement('canvas');
    canvas.width = size * 6;
    canvas.height = size * Math.ceil(count / 6);
    try {
      const ctx = canvas.getContext('2d');
      // 5.0.1: vector frames are drawn in order but decoded several at once (the browser decodes off its
      // main thread); a video seeks one frame at a time.
      const queued = [];
      for (let i = 0; i < count; ++i) {
        if (signal.aborted) return '';
        for (let next = i + queued.length; queued.length < batch && next < count; ++next) queued.push(draw(next / count));
        const image = await queued.shift();
        const w = image.videoWidth || image.width, h = image.videoHeight || image.height;
        const scale = size / Math.max(w, h);
        ctx.drawImage(image, (i % 6) * size + (size - w * scale) / 2,
          Math.floor(i / 6) * size + (size - h * scale) / 2, w * scale, h * scale);
      }
      return [count, Math.round(1000 * seconds), canvas.toDataURL('image/png').split(',')[1]].join(',');
    } finally { canvas.width = canvas.height = 0; }
  }

  async function vector(data, size, signal) {
    // Telegram TGS uses vector shapes only. Reject external images, text and
    // script-bearing assets before the bundled light (no expressions) renderer.
    if (!(data.w > 0 && data.h > 0 && data.w <= 1024 && data.h <= 1024) ||
        data.fonts?.list?.length || data.chars?.length || data.segments?.length || data.assets?.some(a => a.p || a.u)) return '';
    const box = document.createElement('div');
    document.body.appendChild(box);
    let player;
    try {
      player = lottie.loadAnimation({container: box, renderer: 'svg', loop: false,
        autoplay: false, animationData: data, rendererSettings: {progressiveLoad: false}});
      const svg = box.querySelector('svg');
      if (!svg || !player.totalFrames) return '';
      svg.setAttribute('width', String(size));
      svg.setAttribute('height', String(size));
      const serializer = new XMLSerializer();
      return await frames(player.getDuration(false), size, signal, t => {
        player.goToAndStop(t * player.totalFrames, true);
        const image = new Image(size, size);
        image.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(serializer.serializeToString(svg));
        return image.decode().then(() => image);
      }, 12);
    } finally { player?.destroy(); box.remove(); }
  }

  async function video(blob, size, signal) {
    const element = document.createElement('video');
    element.muted = true;
    element.playsInline = true;
    element.preload = 'auto';
    const url = URL.createObjectURL(blob);
    try {
      const ready = event(element, 'loadeddata', signal);
      element.src = url;
      await ready;
      if (element.videoWidth > 1024 || element.videoHeight > 1024) return '';
      return await frames(element.duration, size, signal, async t => {
        if (t) {
          const seek = event(element, 'seeked', signal);
          element.currentTime = t * element.duration;
          await seek;
        }
        return element;
      });
    } finally { element.removeAttribute('src'); element.load(); URL.revokeObjectURL(url); }
  }

  const requests = new Map();
  window.cancelSticker = key => requests.get(key)?.abort();
  window.stickerFrames = async (url, size, key) => {
    const controller = new AbortController();
    const signal = controller.signal;
    requests.set(key, controller);
    const timer = setTimeout(() => controller.abort(), 15000);
    try {
      const address = new URL(url);
      // 5.1: 256 for a sticker in a chat (150 points), which 192 left blurry; still at most 60 frames.
      if (address.origin !== location.origin || address.pathname !== '/sticker' || ![64, 128, 192, 256].includes(size)) return '';
      address.searchParams.set('anim', '1');
      const response = await fetch(address, {signal, credentials: 'omit', redirect: 'error'});
      if (response.status === 204) return 'still';
      if (response.status !== 200 || Number(response.headers.get('Content-Length')) > 4194304) return '';
      if (response.headers.get('Content-Type')?.includes('json')) return await vector(await response.json(), size, signal);
      return await video(await response.blob(), size, signal);
    } catch { return ''; }
    finally { clearTimeout(timer); requests.delete(key); }
  };

  // Android's evaluateJavascript cannot await a promise. Consume each answer once.
  const jobs = new Map();
  window.startSticker = (key, url, size) => {
    jobs.set(key, null);
    window.stickerFrames(url, size, key).then(result => {
      if (jobs.has(key)) jobs.set(key, result);
    });
    return true;
  };
  window.takeSticker = (key, cancel = false) => {
    if (cancel) window.cancelSticker(key);
    const result = jobs.get(key);
    if (cancel || result !== null) jobs.delete(key);
    return cancel ? null : result;
  };
})();
