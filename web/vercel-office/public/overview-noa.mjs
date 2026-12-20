const canvas = document.getElementById('overview-noa');
if (canvas) mount(canvas);

function mount(canvas) {
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const palette = ['245,209,235', '178,231,213', '255,152,217'];
  let points, width = 0, height = 0, dpr = 1, raf = 0, previous = 0;
  let visible = false, loading = false, elapsed = 0, yaw = -.13, pitch = 0, targetX = -.13, targetY = 0;
  let pointer = null, aimDirty = false;
  const clamp = (n, min, max) => Math.max(min, Math.min(max, n));

  function schedule() {
    if (visible && !document.hidden && points && width && height && !raf) raf = requestAnimationFrame(draw);
  }

  function draw(now) {
    raf = 0;
    if (!visible || document.hidden) return;
    if (previous && now - previous < 29) { schedule(); return; }
    if (aimDirty) readAim();
    const delta = previous ? Math.min(50, now - previous) : 16;
    previous = now;
    elapsed = Math.min(1550, elapsed + delta);
    const ease = reduced.matches ? 1 : 1 - Math.exp(-delta / 118);
    yaw += (targetX - yaw) * ease;
    pitch += (targetY - pitch) * ease;
    const cosine = Math.cos(yaw), sine = Math.sin(yaw), ct = Math.cos(pitch), st = Math.sin(pitch);
    const settled = reduced.matches || elapsed >= 1550;
    const scale = Math.min(width * .52, height * .48);
    const size = Math.max(.65, scale / 110);
    ctx.clearRect(0, 0, width, height);
    ctx.globalCompositeOperation = 'lighter';
    for (let i = 0; i < points.length; i += 5) {
      const x = (points[i] - 128) / 118, y = (points[i + 1] - 128) / 118, z = (points[i + 2] - 128) / 118;
      const material = points[i + 4], seed = (i * 137 % 701) / 701;
      const zz = -x * sine + z * cosine;
      const depth = 1 / (1 - .22 * (y * st + zz * ct));
      let px = (x * cosine + z * sine) * depth, py = (y * ct - zz * st) * depth;
      if (!settled) {
        const progress = Math.min(1, Math.max(0, (elapsed / 1550 - seed * .34) / .66));
        const t = progress * progress * (3 - 2 * progress), a = seed * Math.PI * 2;
        px = px * t + Math.sin(a + (1 - t) * .7) * .65 * (1 - t);
        py = py * t + Math.cos(a) * .65 * (1 - t);
      }
      const light = .18 + .82 * Math.max(0, 1 - Math.hypot(px - targetX, py + targetY) / 1.7);
      ctx.fillStyle = 'rgb(' + palette[material] + ')';
      ctx.globalAlpha = Math.min(.95, (.12 + points[i + 3] / 410 + light * .26) * (.55 + zz * .75));
      const diameter = size * (material === 2 ? 1.3 : .85 + seed * .55);
      ctx.fillRect(width * .5 + px * scale, height * .5 - py * scale, diameter, diameter);
    }
    ctx.globalAlpha = 1;
    ctx.globalCompositeOperation = 'source-over';
    canvas.dataset.noa = settled ? 'ready' : 'forming';
    canvas.dataset.noaYaw = yaw.toFixed(4);
    canvas.dataset.noaPitch = pitch.toFixed(4);
    if (!settled || (!reduced.matches && (Math.abs(yaw - targetX) + Math.abs(pitch - targetY) > .002))) schedule();
    else previous = 0;
  }

  function resize() {
    const rect = canvas.getBoundingClientRect();
    width = rect.width;
    height = rect.height;
    dpr = Math.min(2, devicePixelRatio || 1);
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    aim();
    schedule();
  }

  // All pointer coordinates are viewport-relative, even over other cards,
  // navigation and controls. Scroll/resize re-evaluates the portrait position.
  function aim() {
    if (reduced.matches || !visible || !pointer || !width || !height) return;
    // Coalesce input bursts; only the next painted frame needs current layout.
    aimDirty = true;
    schedule();
  }
  function readAim() {
    aimDirty = false;
    if (reduced.matches || !pointer) return;
    const r = canvas.getBoundingClientRect();
    const dx = pointer.x - (r.left + r.width * .5);
    const dy = pointer.y - (r.top + r.height * .38);
    targetX = clamp(Math.atan2(dx, Math.max(180, innerWidth * .46)), -.62, .62);
    targetY = clamp(Math.atan2(dy, Math.max(160, innerHeight * .58)), -.27, .27);
  }
  function pointAt(event) {
    if (reduced.matches || !event.isPrimary || event.pointerType === 'touch' && event.type === 'pointermove') return;
    pointer = {x: event.clientX, y: event.clientY};
    aim();
  }
  function center() { pointer = null; aimDirty = false; targetX = -.13; targetY = 0; schedule(); }
  window.addEventListener('pointermove', pointAt, {passive:true,capture:true});
  window.addEventListener('pointerdown', pointAt, {passive:true,capture:true});
  window.addEventListener('pointerout', event => {
    if (!event.relatedTarget && event.pointerType !== 'touch') center();
  }, {passive:true});
  window.addEventListener('pointerup', event => { if (event.pointerType === 'touch') center(); }, {passive:true});
  window.addEventListener('pointercancel', center, {passive:true});
  window.addEventListener('blur', center);
  window.addEventListener('scroll', aim, {passive:true,capture:true});
  document.addEventListener('visibilitychange', () => { if (document.hidden) center(); else schedule(); });
  reduced.addEventListener('change', center);
  new ResizeObserver(resize).observe(canvas);
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    if (!visible) { previous = 0; return; }
    aim();
    if (!loading) {
      loading = true;
      import('./noa-point-data.mjs').then(({noaPoints}) => {
        points = Uint8Array.from(atob(noaPoints), c => c.charCodeAt(0));
        schedule();
      }).catch(() => { loading = false; });
    }
    schedule();
  }).observe(canvas);
}
