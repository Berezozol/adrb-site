/* Photographic night sky on canvas (home page only, ADR 0016): thousands of tiny stars of different
   brightness, a barely visible Milky Way haze and a rare thin straight white meteor.
   No colour nebulae, no glow, no libraries, no network.

   Observable state for tests and debugging, written on every canvas:
     data-sky-state    running | paused (tab hidden or canvas off screen) | static (reduced motion)
                       | off (canvas hidden by the theme)
                     "static" also when the visitor stopped the motion (html[data-motion="off"])
     data-meteor-count integer, grows by one when a meteor appears.
   prefers-reduced-motion: one static frame, no twinkle, no meteor. */
(function () {
  'use strict';
  var mq = window.matchMedia('(prefers-reduced-motion: reduce)');
  var skies = [];
  var running = false;
  /* "stop" = the system asks for reduced motion, or the visitor stopped the motion (html[data-motion="off"], js/motion.js) */
  function stopped() { return mq.matches || document.documentElement.dataset.motion === 'off'; }

  function rng(seed) { // mulberry32: the same sky on every load
    return function () {
      seed |= 0; seed = (seed + 0x6D2B79F5) | 0;
      var t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  function gauss(r) { return (r() + r() + r() + r() - 2) / 0.58; } // ~N(0,1)

  function Sky(canvas, seed) {
    this.c = canvas; this.ctx = canvas.getContext('2d'); this.seed = seed;
    this.w = 0; this.h = 0; this.dpr = 1; this.layer = null; this.tw = []; this.meteor = null;
    this.nextMeteor = 0; this.pausedAt = 0; this.inView = true; this.last = 0; this.count = 0;
    canvas.setAttribute('data-meteor-count', '0');
  }

  Sky.prototype.build = function () {
    var c = this.c, w = c.clientWidth, h = c.clientHeight;
    if (!w || !h) return false;
    var dpr = Math.min(window.devicePixelRatio || 1, 2);
    this.w = w; this.h = h; this.dpr = dpr;
    c.width = Math.round(w * dpr); c.height = Math.round(h * dpr);
    var L = document.createElement('canvas');
    L.width = c.width; L.height = c.height;
    var g = L.getContext('2d'); g.scale(dpr, dpr);
    var r = rng(this.seed), diag = Math.hypot(w, h);

    // Milky Way: a wide diagonal band of very faint soft blobs, with dust lanes cut out of it.
    var ang = -0.42, ux = Math.cos(ang), uy = Math.sin(ang), nx = -uy, ny = ux;
    var cx = w * 0.55, cy = h * 0.45, sigma = diag * 0.075, i;
    for (i = 0; i < 320; i++) {
      var t = (r() - 0.5) * diag * 1.5, o = gauss(r) * sigma;
      var x = cx + ux * t + nx * o, y = cy + uy * t + ny * o, rad = diag * (0.04 + r() * 0.09);
      var gr = g.createRadialGradient(x, y, 0, x, y, rad);
      var a = 0.014 + r() * 0.02;
      gr.addColorStop(0, 'rgba(205,210,220,' + a + ')'); gr.addColorStop(1, 'rgba(205,210,220,0)');
      g.fillStyle = gr; g.fillRect(x - rad, y - rad, rad * 2, rad * 2);
    }
    g.globalCompositeOperation = 'destination-out';
    for (i = 0; i < 70; i++) {
      var t2 = (r() - 0.5) * diag * 1.3, o2 = gauss(r) * sigma * 0.5;
      var x2 = cx + ux * t2 + nx * o2, y2 = cy + uy * t2 + ny * o2, rad2 = diag * (0.02 + r() * 0.04);
      var g2 = g.createRadialGradient(x2, y2, 0, x2, y2, rad2);
      g2.addColorStop(0, 'rgba(0,0,0,0.05)'); g2.addColorStop(1, 'rgba(0,0,0,0)');
      g.fillStyle = g2; g.fillRect(x2 - rad2, y2 - rad2, rad2 * 2, rad2 * 2);
    }
    g.globalCompositeOperation = 'source-over';

    // Stars: many faint, few bright; denser inside the band.
    var n = Math.min(4500, Math.round(w * h / 300)), tw = [];
    for (i = 0; i < n; i++) {
      var px = r() * w, py = r() * h;
      var d = (px - cx) * nx + (py - cy) * ny;
      var dens = 0.38 + 0.62 * Math.exp(-(d * d) / (2 * sigma * sigma * 1.4));
      if (r() > dens) { continue; }
      var m = Math.pow(r(), 4);                 // brightness 0..1, mostly dim
      var rad3 = 0.42 + m * 1.3, al = 0.38 + 0.62 * Math.sqrt(m);
      var tint = r(), cr = 238 + tint * 17, cg = 238 + tint * 10, cb = 232 + (1 - tint) * 23;
      var col = 'rgba(' + (cr | 0) + ',' + (cg | 0) + ',' + (cb | 0) + ',';
      if (m > 0.5 && tw.length < 40) { tw.push({ x: px, y: py, r: rad3, a: al, col: col, p: r() * 6.28, s: 0.6 + r() * 1.4 }); continue; }
      g.fillStyle = col + al + ')';
      if (rad3 < 0.6) { g.fillRect(px, py, 0.9, 0.9); } else { g.beginPath(); g.arc(px, py, rad3, 0, 6.2832); g.fill(); }
    }
    this.layer = L; this.tw = tw;
    return true;
  };

  Sky.prototype.ensure = function () { // (re)build when the canvas is new or its box changed
    var c = this.c;
    if (!this.layer || Math.abs(c.clientWidth - this.w) > 1 || Math.abs(c.clientHeight - this.h) > 120) {
      return this.build();
    }
    return true;
  };

  Sky.prototype.draw = function (now, animate) {
    var ctx = this.ctx, c = this.c;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, c.width, c.height);
    ctx.drawImage(this.layer, 0, 0);
    ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    var i, s;
    for (i = 0; i < this.tw.length; i++) {
      s = this.tw[i];
      var k = animate ? 0.86 + 0.14 * Math.sin(now / 1000 * s.s + s.p) : 1;
      ctx.fillStyle = s.col + (s.a * k) + ')';
      ctx.beginPath(); ctx.arc(s.x, s.y, s.r, 0, 6.2832); ctx.fill();
    }
    if (!animate) return;
    if (!this.nextMeteor) this.nextMeteor = now + 2500 + Math.random() * 2500;
    if (!this.meteor && now >= this.nextMeteor) this.spawn(now);
    if (this.meteor) this.drawMeteor(now);
  };

  Sky.prototype.spawn = function (now) {
    var dir = Math.random() < 0.5 ? 1 : -1, a = (0.25 + Math.random() * 0.45);
    this.meteor = {
      t0: now, dur: 650 + Math.random() * 450, len: 90 + Math.random() * 110,
      x: this.w * (dir > 0 ? 0.05 + Math.random() * 0.55 : 0.4 + Math.random() * 0.55),
      y: this.h * (0.04 + Math.random() * 0.45), dx: Math.cos(a) * dir, dy: Math.sin(a),
      span: 160 + Math.random() * 160
    };
    this.count += 1;
    this.c.setAttribute('data-meteor-count', String(this.count));
  };

  Sky.prototype.drawMeteor = function (now) {
    var m = this.meteor, p = (now - m.t0) / m.dur;
    if (p >= 1) { this.meteor = null; this.nextMeteor = now + 8000 + Math.random() * 7000; return; }
    var e = 1 - Math.pow(1 - p, 2);                         // fast start, easing out
    var hx = m.x + m.dx * m.span * e, hy = m.y + m.dy * m.span * e;
    var tl = m.len * (0.35 + 0.65 * Math.sin(Math.PI * Math.min(1, p * 1.1)));
    var tx = hx - m.dx * tl, ty = hy - m.dy * tl;
    var fade = p < 0.15 ? p / 0.15 : (p > 0.6 ? (1 - p) / 0.4 : 1);
    var gr = this.ctx.createLinearGradient(tx, ty, hx, hy);
    gr.addColorStop(0, 'rgba(255,255,255,0)'); gr.addColorStop(1, 'rgba(255,255,255,' + (0.9 * fade) + ')');
    this.ctx.strokeStyle = gr; this.ctx.lineWidth = 1.1; this.ctx.lineCap = 'round';
    this.ctx.beginPath(); this.ctx.moveTo(tx, ty); this.ctx.lineTo(hx, hy); this.ctx.stroke();
  };

  Sky.prototype.visible = function () { return this.c.clientWidth > 0 && this.c.clientHeight > 0; };
  Sky.prototype.state = function () {
    if (!this.visible()) return 'off';
    if (stopped()) return 'static';
    if (!this.inView || document.hidden) return 'paused';
    return 'running';
  };
  Sky.prototype.publish = function () {
    var st = this.state(), now = performance.now();
    if (st === 'paused') {
      if (!this.pausedAt) this.pausedAt = now;
    } else if (st === 'running' && this.pausedAt) {
      // back from a pause: push the meteor clock by the length of the pause (no meteor right after the return)
      var d = now - this.pausedAt;
      if (this.nextMeteor) this.nextMeteor += d;
      if (this.meteor) this.meteor.t0 += d;
      this.pausedAt = 0;
    } else if (st !== 'running') {
      this.pausedAt = 0;
    }
    if (this.c.getAttribute('data-sky-state') !== st) this.c.setAttribute('data-sky-state', st);
    return st;
  };

  function frame(now) {
    var any = false;
    skies.forEach(function (s) {
      if (s.publish() !== 'running') return;
      any = true;
      s.ensure();
      if (now - s.last >= 33) { s.last = now; s.draw(now, true); }
    });
    if (any && !stopped()) requestAnimationFrame(frame); else running = false;
  }
  function staticDraw() {
    skies.forEach(function (s) { if (s.visible() && s.ensure()) s.draw(0, false); });
  }
  function kick() {
    skies.forEach(function (s) { s.publish(); });
    if (stopped()) { staticDraw(); return; }
    if (!running) { running = true; requestAnimationFrame(frame); }
  }

  function init() {
    var seeds = [7, 19];
    Array.prototype.forEach.call(document.querySelectorAll('canvas.sky'), function (c, i) {
      var s = new Sky(c, seeds[i % 2] * 1013);
      skies.push(s);
      if ('IntersectionObserver' in window) {
        new IntersectionObserver(function (e) { s.inView = e[e.length - 1].isIntersecting; kick(); }).observe(c);
      }
    });
    if (!skies.length) return;
    if ('ResizeObserver' in window) {
      var tm; new ResizeObserver(function () { clearTimeout(tm); tm = setTimeout(function () {
        skies.forEach(function (s) { if (s.visible()) s.ensure(); }); kick(); }, 120); }).observe(document.documentElement);
    }
    // a theme switch makes the other canvas visible and hides this one
    new MutationObserver(function () {
      skies.forEach(function (s) { s.publish(); });
      setTimeout(function () { skies.forEach(function (s) { if (s.visible()) s.ensure(); }); kick(); }, 30);
    }).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    document.addEventListener('visibilitychange', kick);
    (mq.addEventListener ? mq.addEventListener.bind(mq, 'change') : mq.addListener.bind(mq))(function () {
      skies.forEach(function (s) { s.meteor = null; }); kick();
    });
    document.addEventListener('adrb:motion', function () {
      skies.forEach(function (s) { s.meteor = null; }); kick();
    });
    skies.forEach(function (s) { if (s.visible()) s.build(); });
    kick();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
