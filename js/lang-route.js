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

  const otherUrl = (isEs ? enPath : '/es' + enPath) + location.hash;
  const HINT_KEY = 'langHint';

  function hintDone() {
    try { localStorage.setItem(HINT_KEY, 'done'); } catch (err) {}
  }

  document.addEventListener('click', (e) => {
    if (!e.target.closest('#lang-toggle')) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    hintDone();
    try { localStorage.setItem('lang', isEs ? 'en' : 'es'); } catch (err) {}
    location.href = otherUrl;
  }, true);

  // Spanish-speaking browsers on an English page get a one-time offer,
  // never an automatic redirect (that would also trap search crawlers).
  if (isEs) return;
  let seen = 'done';
  try { seen = localStorage.getItem(HINT_KEY); } catch (err) {}
  const prefersEs = (navigator.languages || [navigator.language || ''])[0].toLowerCase().startsWith('es');
  if (seen || !prefersEs) return;

  function showHint() {
    const bar = document.createElement('div');
    bar.setAttribute('role', 'region');
    bar.setAttribute('aria-label', 'Idioma');
    // Top of the page, below the navbar: the cookie banner owns the bottom
    bar.style.cssText = 'position:fixed;left:50%;top:76px;transform:translateX(-50%);z-index:2000;' +
      'display:flex;align-items:center;gap:12px;max-width:calc(100% - 32px);padding:10px 12px 10px 16px;' +
      'background:#111;color:#fff;border:2px solid #fff;border-radius:6px;font:15px/1.4 system-ui,sans-serif;' +
      'box-shadow:0 4px 16px rgba(0,0,0,.3)';
    bar.innerHTML = '<span>¿Prefieres ver esta página en español?</span>' +
      '<a href="' + otherUrl + '" style="color:#fff;font-weight:700;white-space:nowrap">Ver en español</a>' +
      '<button type="button" aria-label="Cerrar" style="background:none;border:0;color:#fff;font-size:20px;line-height:1;cursor:pointer;padding:0 4px">&times;</button>';
    bar.querySelector('a').addEventListener('click', () => {
      hintDone();
      try { localStorage.setItem('lang', 'es'); } catch (err) {}
    });
    bar.querySelector('button').addEventListener('click', () => {
      hintDone();
      bar.remove();
    });
    document.body.appendChild(bar);
  }

  if (document.body) showHint();
  else document.addEventListener('DOMContentLoaded', showHint);
})();
