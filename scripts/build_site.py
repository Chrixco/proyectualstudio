#!/usr/bin/env python3
"""
Build the deployable site: real Spanish pages and lighter images.

The source pages carry both languages (data-en / data-es) and swap them in the
browser, so search engines only ever see English. This script copies the site
to an output folder and adds /es/<page> versions whose HTML is already in
Spanish, with Spanish titles/descriptions (scripts/es-meta.json), lang="es",
self-canonicals and hreflang pairs. Large photos on those pages are served
as 1600 px WebP copies; the lightbox still opens the original (data-full).
Source files are never modified.

Usage: python3 scripts/build_site.py [--out _site]
Needs: beautifulsoup4, pillow
"""
import argparse
import json
import posixpath
import re
import shutil
from pathlib import Path
from urllib.parse import unquote
from bs4 import BeautifulSoup
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SITE = 'https://proyectualst.com'
META = json.loads((ROOT / 'scripts' / 'es-meta.json').read_text(encoding='utf-8'))
# Unfinished pages listed in scripts/drafts.txt stay in the repo but are not published
DRAFTS = {line.strip() for line in (ROOT / 'scripts' / 'drafts.txt').read_text(encoding='utf-8').splitlines()
          if line.strip() and not line.startswith('#')}
ES_PAGES = set(META) - DRAFTS  # source paths, e.g. 'index.html', 'pages/c3.html'

# Never published
SKIP_DIRS = {'.git', '.github', 'venv', '_site', 'scripts', '__pycache__'}
SKIP_FILE = re.compile(r'(^\._|^\.!\d+!|^\.DS_Store$)')

OUT = None  # output folder, set in main()
WEBP_MIN_BYTES = 150_000
WEBP_MAX_EDGE = 1600

URL_ATTRS = ('href', 'src', 'poster', 'action', 'data-src', 'data-full', 'data-href')
NOT_RELATIVE = re.compile(r'^(?:[a-z][a-z0-9+.-]*:|//|/|#|\$\{|\{\{)', re.I)


def public_url(path):
    """Site URL for a source path ('index.html' -> '/')."""
    if path == 'index.html':
        return '/'
    return '/' + path


def es_url(path):
    return '/es' + public_url(path)


def resolve(page, ref):
    """Turn a relative reference on `page` into a root path, or None if not relative."""
    if not ref or NOT_RELATIVE.match(ref.strip()):
        return None
    target, rest = re.match(r'([^?#]*)(.*)', ref.strip()).groups()
    joined = posixpath.normpath(posixpath.join(posixpath.dirname(page), target)) if target else page
    if joined == '.':
        joined = 'index.html'
    # Links to an ES page stay in Spanish; everything else points at the shared file.
    root = es_url(joined) if joined in ES_PAGES else public_url(joined)
    return root + rest


def resolve_rooted(ref):
    """'/' or '/pages/x.html' written as a root path: send it to the ES twin."""
    m = re.match(r'^(/(?!/)[^?#]*)(.*)$', (ref or '').strip())
    if not m:
        return None
    path = m.group(1).lstrip('/') or 'index.html'
    return es_url(path) + m.group(2) if path in ES_PAGES else None


def rewrite_srcset(page, value):
    parts = []
    for item in value.split(','):
        bits = item.strip().split(None, 1)
        if not bits:
            continue
        new = resolve(page, bits[0])
        parts.append(' '.join([new or bits[0]] + bits[1:]))
    return ', '.join(parts)


def lighter_images(soup, out_page):
    """Swap large JPEG/PNG photos for a WebP copy; keep the original for the lightbox."""
    for img in soup.find_all('img', src=True):
        src = img['src']
        if not re.search(r'\.(jpe?g|png)$', src, re.I) or NOT_RELATIVE.match(src) and not src.startswith('/'):
            continue
        rel = src.lstrip('/') if src.startswith('/') else posixpath.normpath(
            posixpath.join(posixpath.dirname(out_page), src))
        original = OUT / unquote(rel)
        if not original.is_file() or original.stat().st_size < WEBP_MIN_BYTES:
            continue
        variant = original.with_name(re.sub(r'\.(jpe?g|png)$', '.w1600.webp', original.name, flags=re.I))
        if not variant.exists():
            with Image.open(original) as im:
                im = im.convert('RGBA' if im.mode in ('RGBA', 'LA', 'P') else 'RGB')
                im.thumbnail((WEBP_MAX_EDGE, WEBP_MAX_EDGE), Image.LANCZOS)
                im.save(variant, 'WEBP', quality=80, method=6)
        if not img.has_attr('data-full'):
            img['data-full'] = src
        img['src'] = re.sub(r'\.(jpe?g|png)$', '.w1600.webp', src, flags=re.I)


def set_meta(soup, attr, key, value):
    tag = soup.find('meta', attrs={attr: key})
    if tag is not None:
        tag['content'] = value


def set_alternates(soup, page):
    head = soup.head
    for link in head.find_all('link', rel='alternate', hreflang=True):
        link.decompose()
    for lang, url in (('en', SITE + public_url(page)), ('es', SITE + es_url(page)),
                      ('x-default', SITE + public_url(page))):
        head.append(soup.new_tag('link', rel='alternate', hreflang=lang, href=url))


def add_lang_route(soup, prefix):
    tag = soup.new_tag('script', src=prefix + 'js/lang-route.js', defer=True)
    soup.body.append(tag)


def build_es(page):
    src = (ROOT / page).read_text(encoding='utf-8')
    soup = BeautifulSoup(src, 'html.parser')
    meta = META[page]

    # Spanish content into the HTML itself
    for el in soup.select('[data-es]'):
        value = el['data-es']
        # Plain wording around live child elements (e.g. a currency span the
        # calculator updates by id): replace only the text, as js/tools/i18n.js does
        text = next((t for t in el.find_all(string=True, recursive=False) if t.strip()), None)
        if '<' not in value and el.find(True) is not None and text is not None:
            lead, trail = re.match(r'^(\s*).*?(\s*)$', str(text), re.S).groups()
            text.replace_with(lead + value + trail)
            continue
        el.clear()
        if '<' in value:
            el.append(BeautifulSoup(value, 'html.parser'))
        else:
            el.string = value
    soup.html['lang'] = 'es'

    # Keep the page in Spanish even if this browser last chose English
    pin = soup.new_tag('script')
    pin.string = "try{localStorage.setItem('lang','es')}catch(e){}"
    soup.head.insert(0, pin)

    title = soup.find('title')
    if title is not None:
        title.string = meta['title']
    for attr, key, val in (('name', 'description', meta['description']),
                           ('property', 'og:title', meta['title']),
                           ('property', 'og:description', meta['description']),
                           ('name', 'twitter:title', meta['title']),
                           ('name', 'twitter:description', meta['description']),
                           ('property', 'og:url', SITE + es_url(page)),
                           ('property', 'og:locale', 'es_EC')):
        set_meta(soup, attr, key, val)
    canonical = soup.find('link', rel='canonical')
    if canonical is not None:
        canonical['href'] = SITE + es_url(page)
    set_alternates(soup, page)

    # Relative URLs would break one folder deeper: make them root paths
    for el in soup.find_all(True):
        for attr in URL_ATTRS:
            if el.has_attr(attr):
                new = resolve(page, el[attr]) or (attr == 'href' and resolve_rooted(el[attr]))
                if new:
                    el[attr] = new
        if el.has_attr('srcset'):
            el['srcset'] = rewrite_srcset(page, el['srcset'])
    for script in soup.find_all('script', src=False):
        if script.string and page.startswith('pages/'):
            script.string = re.sub(r"""(['"`])\.\./""", r'\1/', script.string)

    add_lang_route(soup, '/')
    lighter_images(soup, 'es/' + page)
    return str(soup)


def patch_en(page):
    """English page: point its hreflang 'es' at the real Spanish page."""
    soup = BeautifulSoup((ROOT / page).read_text(encoding='utf-8'), 'html.parser')
    # The URL decides the language: /es/ is Spanish, everything else English
    pin = soup.new_tag('script')
    pin.string = "try{localStorage.setItem('lang','en')}catch(e){}"
    soup.head.insert(0, pin)
    set_alternates(soup, page)
    add_lang_route(soup, '../' if page.startswith('pages/') else '')
    lighter_images(soup, page)
    return str(soup)


def build_sitemap(out):
    src = (ROOT / 'sitemap.xml').read_text(encoding='utf-8')
    if 'xmlns:xhtml' not in src:
        src = src.replace('<urlset ', '<urlset xmlns:xhtml="http://www.w3.org/1999/xhtml" ', 1)
    for page in DRAFTS:
        loc = re.escape(SITE + public_url(page))
        src = re.sub(r'\s*<url>\s*<loc>' + loc + r'</loc>.*?</url>', '', src, flags=re.S)
    extra = []
    for page in sorted(ES_PAGES):
        en, es = SITE + public_url(page), SITE + es_url(page)
        alts = (f'<xhtml:link rel="alternate" hreflang="en" href="{en}"/>'
                f'<xhtml:link rel="alternate" hreflang="es" href="{es}"/>')
        src = src.replace(f'<loc>{en}</loc>', f'<loc>{en}</loc>{alts}', 1)
        extra.append(f'  <url><loc>{es}</loc>{alts}</url>')
    src = src.replace('</urlset>', '\n'.join(extra) + '\n</urlset>')
    (out / 'sitemap.xml').write_text(src, encoding='utf-8')


def main():
    ap = argparse.ArgumentParser()
    global OUT
    ap.add_argument('--out', default='_site')
    out = OUT = (ROOT / ap.parse_args().out).resolve()
    if out.exists():
        shutil.rmtree(out)

    for path in ROOT.rglob('*'):
        rel = path.relative_to(ROOT)
        if (any(p in SKIP_DIRS for p in rel.parts) or SKIP_FILE.search(path.name)
                or rel.as_posix() in DRAFTS):
            continue
        if path.is_file():
            dest = out / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, dest)

    for page in sorted(ES_PAGES):
        (out / page).write_text(patch_en(page), encoding='utf-8')
        dest = out / 'es' / page
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(build_es(page), encoding='utf-8')

    # Tell the language toggle which pages have a Spanish twin
    route = (ROOT / 'js' / 'lang-route.js').read_text(encoding='utf-8')
    pages = sorted(public_url(p) for p in ES_PAGES)
    (out / 'js' / 'lang-route.js').write_text(
        route.replace('/*ES_PAGES*/[]', json.dumps(pages)), encoding='utf-8')

    build_sitemap(out)
    print(f'built {len(ES_PAGES)} Spanish pages into {out}')


if __name__ == '__main__':
    main()
