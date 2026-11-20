/* Mobile menu toggle. Without JS the menu stays open (see .js rules in main.css). */
(function () {
  var button = document.querySelector('.menu-toggle');
  var nav = document.getElementById('main-nav');
  if (!button || !nav) return;
  button.addEventListener('click', function () {
    var open = nav.dataset.open === 'true';
    nav.dataset.open = String(!open);
    button.setAttribute('aria-expanded', String(!open));
  });
})();
