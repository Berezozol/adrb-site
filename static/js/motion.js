/* Motion switch of the home page (F7, ADR 0016, addendum 2026-12-14). The label changes with the state; there is no aria-pressed (F12).
   State: `html[data-motion="off"]` (set before the CSS by theme-init.js from localStorage['adrb-motion'] === 'off').
   Any other stored value counts as no value. The system setting prefers-reduced-motion is stronger: under it the
   button stays hidden and nothing is stored. A press toggles the attribute, writes 'off' or removes the key and fires
   `adrb:motion` on `document` (no data: listeners read html[data-motion]). Both labels come from the markup. */
(function () {
  'use strict';
  var root = document.documentElement;
  var mq = window.matchMedia('(prefers-reduced-motion: reduce)');

  function init() {
    var btn = document.querySelector('[data-testid="motion-toggle"]');
    if (!btn) return;
    var off = btn.querySelector('.label-off'), on = btn.querySelector('.label-on');
    function render() {
      var stopped = root.dataset.motion === 'off';
      if (off) off.hidden = stopped;
      if (on) on.hidden = !stopped;
      btn.hidden = mq.matches;
    }
    btn.addEventListener('click', function () {
      if (root.dataset.motion === 'off') {
        delete root.dataset.motion;
        try { localStorage.removeItem('adrb-motion'); } catch (e) { /* storage unavailable */ }
      } else {
        root.dataset.motion = 'off';
        try { localStorage.setItem('adrb-motion', 'off'); } catch (e) { /* storage unavailable */ }
      }
      render();
      document.dispatchEvent(new CustomEvent('adrb:motion'));
    });
    (mq.addEventListener ? mq.addEventListener.bind(mq, 'change') : mq.addListener.bind(mq))(render);
    render();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
