/* "Moon phases" block of /nebo/ (templates/sky/_sky_moon_month.html; ADR 0016, addendum 2026-12-15).
   Without this script the block is a plain list of 30 nights and the big Moon shows the first one.
   Here every day becomes a button (aria-pressed, roving tabindex, arrows / Home / End); choosing a day copies
   the day's own markup to the big Moon: the lit path, the date, the caption lines. No texts live in this file:
   the phase name, the "N% lit" line, the long date and the main-phase line are all in the day's markup.
   The change of the big Moon is a fade of at most 600 ms (data-moon-month-state="animating" -> "idle");
   under prefers-reduced-motion or html[data-motion="off"] it is instant and "animating" never appears. */
(function () {
  'use strict';
  var FADE_MS = 300;
  var mq = window.matchMedia('(prefers-reduced-motion: reduce)');
  function stopped() { return mq.matches || document.documentElement.dataset.motion === 'off'; }

  function text(root, selector) {
    var el = root.querySelector(selector);
    return el ? el.textContent : '';
  }

  function init(block) {
    var big = block.querySelector('[data-testid="moon-month-big"]');
    var clip = big && big.querySelector('.moon-big-clip');
    var strip = block.querySelector('.moon-strip');
    var originals = block.querySelectorAll('.moon-days > li > .moon-day');
    if (!big || !clip || !strip || !originals.length) return;
    var caption = big.querySelector('.moon-month-caption');
    var timer = 0;
    var days = [];

    Array.prototype.forEach.call(originals, function (div) {
      var b = document.createElement('button');
      b.type = 'button';
      Array.prototype.forEach.call(div.attributes, function (a) { b.setAttribute(a.name, a.value); });
      b.innerHTML = div.innerHTML;
      b.setAttribute('aria-label', div.getAttribute('data-label') || '');
      var on = div.classList.contains('is-selected');
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
      b.tabIndex = on ? 0 : -1;
      div.parentNode.replaceChild(b, div);
      days.push(b);
    });
    /* the buttons are now the tab stops; the scroll box itself no longer needs to be one */
    strip.removeAttribute('tabindex');
    if (!block.querySelector('.moon-day.is-selected')) days[0].classList.add('is-selected');

    function show(b) {
      var path = b.querySelector('.moon-day-path');
      clip.setAttribute('d', path ? path.getAttribute('d') || '' : '');
      big.setAttribute('data-date', b.getAttribute('data-date') || '');
      if (caption) {
        var set = function (sel, value) { var el = caption.querySelector(sel); if (el) el.textContent = value; };
        set('.moon-caption-name', text(b, '.moon-day-name'));
        set('.moon-caption-illum', b.getAttribute('data-illumination-label') || '');
        set('.moon-caption-date', b.getAttribute('data-date-label') || '');
        set('.moon-caption-principal', text(b, '.moon-day-principal'));
      }
    }

    function pick(b, focus) {
      days.forEach(function (d) {
        var on = d === b;
        d.setAttribute('aria-pressed', on ? 'true' : 'false');
        d.classList.toggle('is-selected', on);
        d.tabIndex = on ? 0 : -1;
      });
      show(b);
      window.clearTimeout(timer);
      if (stopped()) {
        block.setAttribute('data-moon-month-state', 'idle');
      } else {
        block.setAttribute('data-moon-month-state', 'animating');
        timer = window.setTimeout(function () { block.setAttribute('data-moon-month-state', 'idle'); }, FADE_MS);
      }
      if (focus) {
        b.focus();
        if (b.scrollIntoView) b.scrollIntoView({ inline: 'nearest', block: 'nearest' });
      }
    }

    days.forEach(function (b, i) {
      b.addEventListener('click', function () { pick(b, false); });
      b.addEventListener('keydown', function (e) {
        var next = null;
        if (e.key === 'ArrowRight') next = days[Math.min(i + 1, days.length - 1)];
        else if (e.key === 'ArrowLeft') next = days[Math.max(i - 1, 0)];
        else if (e.key === 'Home') next = days[0];
        else if (e.key === 'End') next = days[days.length - 1];
        if (next) { e.preventDefault(); pick(next, true); }
      });
    });
  }

  function start() {
    Array.prototype.forEach.call(document.querySelectorAll('[data-testid="moon-month"]'), init);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
