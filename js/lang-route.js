/**
 * Language toggle routing.
 * Pages with a Spanish twin live under /es/. The ES/EN button moves between
 * the two URLs instead of swapping text in place, so each language has its
 * own address. Pages without a twin keep the in-page swap.
 * The page list is filled in by scripts/build_site.py at deploy time.
 */
(function() {
  const ES_PAGES = /*ES_PAGES*/[];

  const path = location.pathname.replace(/\/index\.html$/, '/');
  const isEs = path === '/es' || path.startsWith('/es/');
  const enPath = isEs ? (path.slice(3) || '/') : path;
  if (!ES_PAGES.includes(enPath)) return;

  document.addEventListener('click', (e) => {
    if (!e.target.closest('#lang-toggle')) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    try { localStorage.setItem('lang', isEs ? 'en' : 'es'); } catch (err) {}
    location.href = (isEs ? enPath : '/es' + enPath) + location.hash;
  }, true);
})();
