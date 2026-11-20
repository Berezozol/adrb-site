/* Theme toggle. The initial data-theme is set by the inline script in <head> (base.html). */
(function () {
  var root = document.documentElement;
  var button = document.querySelector('[data-testid="theme-toggle"]');
  if (!button) return;
  button.addEventListener('click', function () {
    var dark = root.dataset.theme === 'dark';
    var next = dark ? 'light' : 'dark';
    root.dataset.theme = next;
    try { localStorage.setItem('adrb-theme', next); } catch (e) { /* storage unavailable */ }
    button.setAttribute('aria-pressed', String(next === 'dark'));
  });
  button.setAttribute('aria-pressed', String(root.dataset.theme === 'dark'));
})();
