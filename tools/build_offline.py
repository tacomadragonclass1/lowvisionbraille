#!/usr/bin/env python3
"""Build the offline copy of the app into offline/.

    python3 tools/build_offline.py          # rebuild offline/
    python3 tools/build_offline.py --check  # exit 1 if offline/ is stale

The offline copy lives at its own URL (.../offline/) so the normal app is never
touched: if anything about the offline version misbehaves, the regular link
still works exactly as before.

What it is
----------
offline/index.html and offline/piano/index.html are GENERATED copies of the
real pages. Never edit them by hand -- edit index.html or piano/index.html and
re-run this script, or the two versions drift apart.

Each copy gets a <base href> pointing back at the real folder, so every
relative path in the app ("audio/...", "img/...", "samples.js") resolves to the
SAME files the normal app uses. Nothing in audio/ or img/ is duplicated.

On top of that the copies get:
  * the home-screen tags (manifest, apple-touch-icon, standalone) so "Add to
    Home Screen" on an iPad gives a full-screen app with its own icon;
  * a small script that registers offline/sw.js and shows a status pill
    ("Saving for offline... 40%" -> "Ready for offline");
  * on the home menu, a "Big Piano" card that opens the standalone piano;
  * on the piano, a "Back to home" button.

offline/sw.js downloads every page, script, image and clip on the first visit
and serves them from storage after that, so the app runs with no wifi. Each
file is listed with its content hash. On an update, unchanged files are copied
from the previous download instead of fetched again, and every fetched file is
checked against its hash, so a half-updated CDN can never be stored as current.
"""
import hashlib, json, posixpath, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'offline'
MEDIA = ('.wav', '.mp3', '.m4a', '.ogg', '.png', '.jpg', '.jpeg', '.svg', '.webp')

HOME_NAME = 'Braille'
PIANO_TITLE = 'Big Piano'


def sha(b):
    return hashlib.sha256(b).hexdigest()[:16]


def tracked(*paths):
    out = subprocess.run(['git', 'ls-files', '-z', *paths], cwd=ROOT,
                         capture_output=True, check=True).stdout
    return sorted(p for p in out.decode().split('\0') if p)


# ------------------------------------------------------------------ icons ---
def draw_icon(size):
    """Black square, the app's red print 'a' beside braille 'a' (dot 1)."""
    from PIL import Image, ImageDraw
    s = size / 512
    im = Image.new('RGB', (size, size), '#000000')
    d = ImageDraw.Draw(im)
    w = 34 * s
    # single-story a: bowl + stem, the school-print form the app teaches
    cx, cy, r = 170 * s, 300 * s, 78 * s
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline='#ff453a', width=round(w))
    d.line([cx + r - w / 2, cy - r - 4 * s, cx + r - w / 2, cy + r + 2 * s],
           fill='#ff453a', width=round(w))
    # braille cell: 2x3, only dot 1 filled
    for col in range(2):
        for row in range(3):
            x, y, dr = (330 + col * 82) * s, (170 + row * 92) * s, 30 * s
            if col == 0 and row == 0:
                d.ellipse([x - dr, y - dr, x + dr, y + dr], fill='#ffffff')
            else:
                d.ellipse([x - dr, y - dr, x + dr, y + dr], outline='#505050', width=round(6 * s))
    return im


def ensure_icons():
    for n in (180, 192, 512):
        p = OUT / f'icon-{n}.png'
        if not p.exists():
            OUT.mkdir(exist_ok=True)
            draw_icon(n).save(p, optimize=True)


# ---------------------------------------------------------------- pieces ---
BADGE_CSS = """
#lvbOffline { position:fixed; left:50%; top:max(8px,env(safe-area-inset-top)); transform:translateX(-50%);
  z-index:2147483000; pointer-events:none; padding:6px 14px; border-radius:999px;
  font:600 14px/1.2 Arial,Helvetica,sans-serif; color:#fff; background:rgba(40,40,40,.92);
  border:2px solid #666; white-space:nowrap; opacity:0; transition:opacity .4s; }
#lvbOffline.on { opacity:1; }
#lvbOffline.ok { border-color:#30d158; color:#30d158; }
#lvbOffline.bad { border-color:#ff453a; color:#ff9f97; }
"""

# Shared by both pages. SW and SCOPE are resolved against location.href, NOT
# the document's base URL -- the <base> tag points at the real app folder.
OFFLINE_JS = r"""
(function(){
  var VERSION=%(version)s, TOTAL=%(total)d, PREFIX='lvb-offline-';
  var SW=new URL(%(sw)s, location.href).href, SCOPE=new URL(%(scope)s, location.href).href;
  var pill=document.createElement('div'); pill.id='lvbOffline'; document.body.appendChild(pill);
  var hideT=0;
  function show(text,cls,ms){
    pill.textContent=text; pill.className='on'+(cls?' '+cls:'');
    clearTimeout(hideT); if(ms) hideT=setTimeout(function(){ pill.className=pill.className.replace('on',''); },ms);
  }
  var standalone=navigator.standalone===true ||
    (window.matchMedia && matchMedia('(display-mode: standalone)').matches);
  if(!('serviceWorker' in navigator) || !window.caches){
    show('This browser cannot save the app for offline use','bad',8000); return;
  }
  // A failed save (no wifi mid-download, or the site still updating right
  // after a change) says so and tries again by itself.
  var failed=false;
  function register(){
    failed=false;
    navigator.serviceWorker.register(SW,{scope:SCOPE}).catch(function(e){
      show('Could not save for offline: '+(e&&e.message||e),'bad',10000);
    });
  }
  navigator.serviceWorker.addEventListener('message',function(e){
    if(!e.data||!e.data.lvbError||failed) return;
    failed=true;
    show('Saving for offline paused — will retry. Keep wifi on.','bad');
    setTimeout(function(){ register(); setTimeout(poll,1000); },20000);
  });
  register();
  try{ if(navigator.storage&&navigator.storage.persist) navigator.storage.persist(); }catch(e){}
  // Ready = some offline cache carries the marker the worker writes LAST,
  // after every file is stored and checked. Progress is the count in this
  // version's cache while it fills.
  var tries=0;
  function poll(){
    caches.keys().then(function(keys){
      var ours=keys.filter(function(k){ return k.indexOf(PREFIX)===0; });
      return Promise.all(ours.map(function(k){
        return caches.open(k).then(function(c){
          return c.match(new URL('__complete__',SW).href).then(function(m){ return {k:k,done:!!m,c:c}; });
        });
      }));
    }).then(function(list){
      var done=list.some(function(x){ return x.done; });
      if(done){
        if(standalone) show('✓ Ready for offline','ok',4000);
        else show('✓ Saved for offline — now Share → Add to Home Screen','ok',12000);
        return;
      }
      var mine=list.filter(function(x){ return x.k===PREFIX+VERSION; })[0];
      var p=mine ? mine.c.keys().then(function(ks){ return ks.length; }) : Promise.resolve(0);
      return p.then(function(n){
        if(failed) return;   // the retry restarts polling
        if(++tries>3 || n>0) show('Saving for offline… '+Math.min(99,Math.floor(100*n/TOTAL))+'%%');
        setTimeout(poll,1000);
      });
    }).catch(function(){ setTimeout(poll,2000); });
  }
  poll();
%(extra)s
})();
"""

BIG_PIANO_CARD = r"""
  // The Big Piano card: the standalone piano, offline copy only. Added after
  // the app's own script has wired its cards, so the app never sees it.
  var row=document.getElementById('chooserModes');
  if(row){
    var b=document.createElement('button');
    b.className='card'; b.type='button'; b.setAttribute('data-mode','bigpiano');
    var NS='http://www.w3.org/2000/svg', svg=document.createElementNS(NS,'svg');
    var W=14, H=60, n=12;
    svg.setAttribute('viewBox','-2 -2 '+(n*W+4)+' '+(H+4));
    function rect(x,y,w,h,f){ var r=document.createElementNS(NS,'rect');
      r.setAttribute('x',x); r.setAttribute('y',y); r.setAttribute('width',w); r.setAttribute('height',h);
      r.setAttribute('rx','2'); r.setAttribute('fill',f); svg.appendChild(r); }
    for(var i=0;i<n;i++) rect(i*W+1,0,W-2,H,(i===2||i===9)?'#ffd60a':'#ffffff');
    [1,2,4,5,6,8,9,11,12].forEach(function(i){ if(i<n) rect(i*W-4,0,8,H*.6,'#000000'); });
    var sym=document.createElement('b'); sym.className='sym'; sym.appendChild(svg);
    var lab=document.createElement('span'); lab.textContent=%(title)s;
    b.appendChild(sym); b.appendChild(lab);
    b.addEventListener('click',function(){ location.href=new URL('piano/',location.href).href; });
    row.appendChild(b);
  }
"""

HOME_BUTTON = r"""
  // Top left, with the page's own Laptop/Classroom switch moved in beside it
  // so neither covers the other on a tablet held upright.
  var top=document.createElement('div'); top.id='lvbTop';
  var home=document.createElement('button');
  home.type='button'; home.id='lvbHome'; home.textContent='\u2302 Back to home';
  home.addEventListener('click',function(){ location.href=new URL('../',location.href).href; });
  top.appendChild(home);
  var lay=document.getElementById('layout'); if(lay) top.appendChild(lay);
  document.body.appendChild(top);
"""
HOME_CSS = """
#lvbTop { position:fixed; left:max(10px,env(safe-area-inset-left)); top:12px; z-index:6;
          display:flex; align-items:center; gap:clamp(8px,1.4vw,16px); }
#lvbTop #layout { position:static; }
#lvbHome { min-height:56px; }
/* The status pill sits above the sound pills here, clear of the top controls. */
#lvbOffline { top:auto; bottom:calc(max(14px,env(safe-area-inset-bottom)) + 76px); }
@media (max-width:640px) { #lvbHome { padding:10px 14px; font-size:16px; } }
"""


def page(src, base, page_dir, title, extra_js, extra_css, version, total):
    """Inject the offline pieces into one copy of a page.

    base     -- where the app's relative paths should resolve (the real folder)
    page_dir -- the copy's folder, relative to offline/ ('' or 'piano')
    """
    html = src.read_text(encoding='utf-8')
    base_dir = posixpath.normpath(posixpath.join('offline', page_dir, base))
    to_offline = posixpath.relpath('offline', base_dir)  # offline/ as seen through <base>

    def via_base(name):
        return posixpath.join(to_offline, name)

    up = '../' * (page_dir.count('/') + 1) if page_dir else ''
    head = (f'\n<base href="{base}">'
            f'\n<link rel="manifest" href="{via_base("manifest.webmanifest")}">'
            f'\n<link rel="apple-touch-icon" href="{via_base("icon-180.png")}">'
            '\n<meta name="apple-mobile-web-app-capable" content="yes">'
            '\n<meta name="mobile-web-app-capable" content="yes">'
            f'\n<meta name="apple-mobile-web-app-title" content="{HOME_NAME}">'
            '\n<meta name="apple-mobile-web-app-status-bar-style" content="black">'
            '\n<!-- GENERATED by tools/build_offline.py from the real page. Do not edit. -->')
    for tag in ('<meta charset="utf-8">', '<meta charset="UTF-8">'):
        if tag in html:
            html = html.replace(tag, tag + head, 1)
            break
    else:
        sys.exit(f'{src}: no <meta charset> to anchor the offline tags on')
    if title:
        html = html.replace(html[html.index('<title>'):html.index('</title>') + 8],
                            f'<title>{title}</title>', 1)
    js = OFFLINE_JS % dict(version=json.dumps(version), total=total,
                           sw=json.dumps(up + 'sw.js'), scope=json.dumps(up or './'),
                           extra=extra_js)
    tail = f'<style>{BADGE_CSS}{extra_css}</style>\n<script>{js}</script>\n'
    if html.count('</body>') != 1:
        sys.exit(f'{src}: expected exactly one </body>')
    return html.replace('</body>', tail + '</body>')


MANIFEST = {
    'name': 'Braille (offline)', 'short_name': HOME_NAME,
    'start_url': './', 'scope': './', 'display': 'standalone',
    'background_color': '#000000', 'theme_color': '#000000',
    'icons': [{'src': 'icon-192.png', 'sizes': '192x192', 'type': 'image/png'},
              {'src': 'icon-512.png', 'sizes': '512x512', 'type': 'image/png'}],
}


def build():
    """Return {path under offline/: bytes} for every generated file."""
    ensure_icons()
    files = {'manifest.webmanifest': (json.dumps(MANIFEST, indent=2) + '\n').encode()}

    # Shared files the copies load through <base>, as seen from offline/sw.js.
    shared = [p for p in tracked('audio', 'img') if p.lower().endswith(MEDIA)]
    shared += ['piano/samples.js', 'piano/choir.js']

    def listing(pages):
        own = dict(files, **pages)
        for n in (180, 192, 512):
            own[f'icon-{n}.png'] = (OUT / f'icon-{n}.png').read_bytes()
        rows = [(name, sha(b)) for name, b in sorted(own.items())]
        rows += [('../' + p, sha((ROOT / p).read_bytes())) for p in shared]
        return rows

    # The pages embed the version, and the version hashes the pages: hash the
    # pages with a placeholder version first, then stamp the real one in.
    def pages_for(version, total):
        return {
            'index.html': page(ROOT / 'index.html', '../', '', None,
                               BIG_PIANO_CARD % dict(title=json.dumps(PIANO_TITLE)), '',
                               version, total).encode(),
            'piano/index.html': page(ROOT / 'piano/index.html', '../../piano/', 'piano', PIANO_TITLE,
                                     HOME_BUTTON, HOME_CSS, version, total).encode(),
        }
    total = len(listing(pages_for('', 0))) + 1   # +1: the __complete__ marker counts as a key
    rows = listing(pages_for('', total))
    sw_src = (ROOT / 'tools' / 'offline_sw.js').read_text(encoding='utf-8')
    version = sha(json.dumps(rows).encode() + sw_src.encode())[:12]
    pages = pages_for(version, total)
    rows = listing(pages)
    sw = ('// GENERATED by tools/build_offline.py from tools/offline_sw.js. Do not edit.\n'
          f'const VERSION={json.dumps(version)};\n'
          'const ASSETS=[\n' + ''.join(f'  [{json.dumps(n)},{json.dumps(h)}],\n' for n, h in rows) + '];\n'
          + sw_src)
    files.update(pages)
    files['sw.js'] = sw.encode()
    return files


def main():
    check = '--check' in sys.argv
    files = build()
    stale = [n for n, b in files.items()
             if not (OUT / n).exists() or (OUT / n).read_bytes() != b]
    if check:
        if stale:
            print('offline/ is STALE -- run python3 tools/build_offline.py:', *stale, sep='\n  ')
            sys.exit(1)
        print('offline/ is up to date')
        return
    for n, b in files.items():
        p = OUT / n
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b)
    n_assets = files['sw.js'].decode().count('\n  [')
    print(f'offline/ built: {len(stale)} file(s) changed, {n_assets} files precached')


if __name__ == '__main__':
    main()
