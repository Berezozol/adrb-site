/* Moving models of the home page (own SVG, no libraries, no network; ADR 0016):
   Moon (the phase of tonight and a lunar month on a press), orbits (a schematic, not real positions),
   Titan at Saturn, and the telescope, orbit-speed and rover buttons.

   All texts come from the markup (both labels of a button are in the HTML, this script only toggles
   `hidden`); the buttons that need JS arrive with `hidden` and are shown here.
   prefers-reduced-motion: no loops; the Moon steps through the quarters on a press instead. */
(function () {
  'use strict';
  var mq = window.matchMedia('(prefers-reduced-motion: reduce)');
  /* "stop" = the system asks for reduced motion, or the visitor stopped the motion (html[data-motion="off"], js/motion.js) */
  function stopped() { return mq.matches || document.documentElement.dataset.motion === 'off'; }
  var TAU = Math.PI * 2;

  /* ---------- one shared animation loop ----------
     A ticker returns true while it needs the next frame (its model is in view or a press animation is
     running). When no ticker is active the loop stops; `wake()` restarts it (the visibility observer,
     a press, keyboard focus, the tab coming back, reduced motion switched off). */
  var tickers = [], resets = [], looping = false, lastT = 0;
  function loop(now) {
    looping = false;
    if (document.hidden || stopped()) return;
    var dt = Math.min(0.1, Math.max(0, (now - lastT) / 1000)), active = false;
    lastT = now;
    for (var i = 0; i < tickers.length; i++) { if (tickers[i](dt, now)) active = true; }
    if (!active) return;
    looping = true; requestAnimationFrame(loop);
  }
  function wake() {
    if (looping || document.hidden || stopped() || !tickers.length) return;
    looping = true; lastT = performance.now(); requestAnimationFrame(loop);
  }
  function addTicker(fn) { tickers.push(fn); wake(); }
  document.addEventListener('visibilitychange', wake);
  /* reduced motion or the motion switch changed in the middle of an animation: everything stops and the buttons return */
  function onMq(fn) {
    if (mq.addEventListener) mq.addEventListener('change', fn); else mq.addListener(fn);
    document.addEventListener('adrb:motion', fn);
  }
  onMq(function () {
    if (stopped()) resets.forEach(function (fn) { fn(); });
    wake();
  });

  /* ---------- visibility helper: models off screen stand still ---------- */
  var seen = new WeakMap();
  var io = 'IntersectionObserver' in window ? new IntersectionObserver(function (es) {
    es.forEach(function (e) { seen.set(e.target, e.isIntersecting); });
    wake();
  }) : null;
  function watch(el) { if (io) { io.observe(el); } else { seen.set(el, true); } }
  function inView(el) { return seen.get(el) !== false; }
  function markSeen(el) { seen.set(el, true); wake(); } // keyboard focus scrolls it into view before the observer reports

  function setLabels(btn, on) {
    var off = btn.querySelector('.label-off'), onEl = btn.querySelector('.label-on');
    if (off) off.hidden = on;
    if (onEl) onEl.hidden = !on;
  }

  /* ---------- moon ---------- */
  var WAXING = { new_moon: 1, waxing_crescent: 1, first_quarter: 1, waxing_gibbous: 1 };
  var WANING = { full_moon: 1, waning_gibbous: 1, last_quarter: 1, waning_crescent: 1 };
  /* Fraction of the lunar cycle (0 = new, 0.5 = full) from the phase code and the illumination of tonight. */
  function fractionOf(phase, illumination) {
    var pct = parseFloat(illumination);
    if (!isFinite(pct)) return null;
    var k = Math.max(0, Math.min(100, pct)) / 100, base = Math.acos(1 - 2 * k) / TAU;
    if (Object.prototype.hasOwnProperty.call(WAXING, phase)) return base % 1;
    if (Object.prototype.hasOwnProperty.call(WANING, phase)) return (1 - base) % 1;
    return null;
  }
  function moonPath(f) {
    var R = 44, wax = f < 0.5, c = Math.cos(TAU * f), rx = Math.abs(R * c).toFixed(2);
    var limb = 'M50 6A44 44 0 0 ' + (wax ? 1 : 0) + ' 50 94';
    var term = c > 0 ? (wax ? 0 : 1) : (wax ? 1 : 0);
    return limb + 'A' + rx + ' 44 0 0 ' + term + ' 50 6Z';
  }
  function initMoon(btn) {
    var today = fractionOf(btn.getAttribute('data-moon-phase'), btn.getAttribute('data-moon-illumination'));
    var path = btn.querySelector('.moon-clip-path'), hint = btn.querySelector('.moon-hint');
    if (today === null || !path) return; // unknown phase: the sprite stays
    var f = today, busy = false, step = 0, month = 0, MONTH = 7;
    /* `data-moon-f` is the frame that is shown; the idle creep (quiet) never rewrites it. */
    function show(v, quiet) {
      f = ((v % 1) + 1) % 1;
      path.setAttribute('d', moonPath(f));
      if (!quiet) btn.setAttribute('data-moon-f', f.toFixed(3));
    }
    function labels(on) { if (hint) setLabels(hint, on); }
    show(today);
    btn.classList.add('is-live');
    btn.addEventListener('click', function () {
      if (busy) return;
      if (stopped()) { // static: jump through the quarters, then back to tonight
        var q = [0.25, 0.5, 0.75, 0, today];
        show(q[step % q.length]); step += 1;
        btn.setAttribute('aria-pressed', String(step % q.length !== 0));
        return;
      }
      busy = true; month = 0; wake();
      btn.setAttribute('aria-pressed', 'true'); labels(true);
    });
    markFocus(btn);
    /* reduced motion switched on mid-animation: stop, return the button, show tonight */
    resets.push(function () {
      busy = false; step = 0; btn.setAttribute('aria-pressed', 'false'); labels(false); show(today);
    });
    var lastCreep = 0;
    addTicker(function (dt, now) {
      if (busy) { // one lunar month in seven seconds, eased
        month += dt;
        var p = Math.min(1, month / MONTH), e = p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2;
        if (p < 1) { show(today + e); return true; }
        busy = false; btn.setAttribute('aria-pressed', 'false'); labels(false); show(today);
        return true;
      }
      // idle: the terminator creeps a hair, like hours passing (at most ~15 frames a second)
      if (!inView(btn)) return false;
      if (now - lastCreep >= 66) { lastCreep = now; show(today + 0.006 * Math.sin(now / 9000), true); }
      return true;
    });
  }
  function markFocus(el) { el.addEventListener('focus', function () { markSeen(el); }); }

  /* ---------- orbits (a schematic: the starting angles are arbitrary, the periods are real) ---------- */
  function initOrbits(fig) {
    var svg = fig.querySelector('svg'), btn = fig.querySelector('[data-testid="orbit-speed"]');
    var ps = Array.prototype.map.call(svg.querySelectorAll('g.p'), function (g) {
      return { g: g, r: +g.getAttribute('data-r'), per: +g.getAttribute('data-per'),
               a0: +g.getAttribute('data-a') * Math.PI / 180, lab: g.querySelector('text') };
    });
    var boost = false, t = 0;
    /* The position is drawn on an ellipse (a perspective); `rotate(deg)` carries the true orbital
       angle, and the label turns back so that it stays upright. */
    function place() {
      ps.forEach(function (p) {
        var a = p.a0 + TAU * t / p.per / 60;           // Earth: one lap per 60 s at normal speed
        var x = 150 + p.r * Math.cos(a), y = 65 + p.r * 0.355 * Math.sin(a);
        var deg = ((a * 180 / Math.PI) % 360).toFixed(2);
        p.g.setAttribute('transform', 'translate(' + x.toFixed(2) + ' ' + y.toFixed(2) + ') rotate(' + deg + ')');
        if (p.lab) {
          p.lab.setAttribute('transform', 'rotate(' + (-deg) + ')');
          p.lab.setAttribute('x', (Math.max(22, Math.min(278, x)) - x).toFixed(1));
        }
      });
    }
    place(); watch(svg);
    if (btn) {
      btn.hidden = stopped(); // the speed-up is a motion: no button under reduced motion or with the motion stopped
      btn.addEventListener('click', function () {
        boost = btn.getAttribute('aria-pressed') !== 'true';
        btn.setAttribute('aria-pressed', String(boost)); setLabels(btn, boost);
      });
      btn.addEventListener('focus', function () { markSeen(svg); });
    }
    fig.addEventListener('pointerenter', function (e) { if (e.pointerType === 'mouse' && !stopped()) boost = true; });
    fig.addEventListener('pointerleave', function (e) {
      if (e.pointerType === 'mouse') boost = !!btn && btn.getAttribute('aria-pressed') === 'true';
    });
    resets.push(function () { boost = false; if (btn) { btn.setAttribute('aria-pressed', 'false'); setLabels(btn, false); } });
    onMq(function () { if (btn) btn.hidden = stopped(); });
    addTicker(function (dt) { if (!inView(svg)) return false; t += dt * (boost ? 14 : 1); place(); return true; });
  }
  function initTitan(svg) {
    var titan = svg.querySelector('.titan'); if (!titan) return;
    var a = 1;
    function put() { titan.setAttribute('cx', (27 * Math.cos(a)).toFixed(2)); titan.setAttribute('cy', (6.8 * Math.sin(a)).toFixed(2)); }
    put(); watch(svg);
    addTicker(function (dt) { if (!inView(svg)) return false; a += dt * 0.55; put(); return true; });
  }

  /* ---------- toggle buttons: telescope and rover ---------- */
  function initScope(btn) {
    var slot = btn.closest('.first-visit-art'); if (!slot) return;
    btn.hidden = false;
    btn.addEventListener('click', function () {
      var on = !slot.classList.contains('is-aimed');
      slot.classList.toggle('is-aimed', on);
      btn.setAttribute('aria-pressed', String(on)); setLabels(btn, on);
    });
  }
  function initRover(wrap) {
    var btn = wrap.querySelector('.rover-track'); if (!btn) return;
    /* the label tells the truth: a parked rover (motion off or reduced motion) is not "driving" (F6) */
    function label() {
      var text = btn.getAttribute(stopped() ? 'data-label-still' : 'data-label-moving');
      if (text) btn.setAttribute('aria-label', text);
    }
    label(); onMq(label);
    btn.addEventListener('click', function () {
      var on = !wrap.classList.contains('is-stopped');
      wrap.classList.toggle('is-stopped', on); btn.setAttribute('aria-pressed', String(on));
    });
    // the drive stops while the strip is off screen (saves battery)
    if (io) new IntersectionObserver(function (e) { wrap.classList.toggle('is-offscreen', !e[e.length - 1].isIntersecting); }).observe(wrap);
  }

  function init() {
    var m = document.querySelector('[data-model="moon"]'); if (m) { watch(m); initMoon(m); }
    var o = document.querySelector('[data-model="orbits"]'); if (o) initOrbits(o);
    var sc = document.querySelector('svg.scene'); if (sc) initTitan(sc);
    var b = document.querySelector('[data-model="scope"]'); if (b) initScope(b);
    var r = document.querySelector('[data-model="rover"]'); if (r) initRover(r);
    var iss = document.querySelector('.iss');
    if (iss && io && iss.parentNode) {
      new IntersectionObserver(function (e) { iss.classList.toggle('is-offscreen', !e[e.length - 1].isIntersecting); }).observe(iss.parentNode);
    }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
