#!/usr/bin/env python3
"""Radar neige - assemblage du site public (GitHub Pages). Python standard uniquement.

  python3 -I site.py prev URL_DU_SITE DOSSIER
      Telecharge les donnees actuellement en ligne (slf.json, meteosuisse.json, radar.json, lieux.json et
      lieux/NN.json). Elles servent de repli pour une source dont la collecte echoue, et a reprendre les
      releves manuels du SLF (--prev de radar.py). Rien n'est telecharge si le site n'existe pas encore.

  python3 -I site.py build COLLECTE PRECEDENT SITE
      Ecrit dans SITE le site a publier : fichiers valides de la collecte (liste COLLECTE/publish.json),
      sinon la version precedente, plus les fichiers fixes du depot. meteo.json (bulletins des exploitants,
      search.ch : installations et pistes ouvertes, neige annoncee) est facultatif. Le site public ne reprend
      pas les fiches de profil du SLF : la page renvoie vers son site. widget.json resume la prevision de
      chaque station pour le widget iPhone (widget.js, a coller dans l'app Scriptable).
      Les thermiques (dossier para/) viennent de COLLECTE/para s'il existe, sinon de la branche para-donnees
      du depot, ou les depose le calcul des thermiques (para.py). La carte avalanches (dossier av/) vient de la
      branche avalanche-donnees (avalanche/avalanche.py).
"""
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request

DATA = ['slf.json', 'meteosuisse.json', 'radar.json', 'meteo.json', 'climat.json']
STATIC = ['index.html', 'mesures.json', 'regions.json', 'manifest.webmanifest', 'apple-touch-icon.png', 'icon-192.png', 'icon-512.png', 'widget.js', 'avalanche/carte.js', 'avalanche/itineraire.js', 'avalanche/three.min.js', 'avalanche/geotiff.js']
HERE = os.path.dirname(os.path.abspath(__file__))


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'Cache-Control': 'no-cache'}), timeout=60) as r:
        return r.read()


def prev(url, folder, lieux=True):
    url = url.rstrip('/') + '/'
    os.makedirs(os.path.join(folder, 'lieux'), exist_ok=True)
    got = []
    for name in DATA + ['lieux.json']:
        try:
            data = get(url + name)
            json.loads(data)
            open(os.path.join(folder, name), 'wb').write(data)
            got.append(name)
        except Exception as e:
            print('precedent %s absent (%s)' % (name, e))
    if lieux and 'lieux.json' in got:
        ix = json.load(open(os.path.join(folder, 'lieux.json'), encoding='utf-8'))
        for i in range(math.ceil(ix['n'] / ix['size'])):
            for name in ('lieux/%02d.json' % i, 'lieux/m%02d.json' % i):  # mNN : meteogrammes, facultatifs
                try:
                    data = get(url + name)
                    json.loads(data)
                    open(os.path.join(folder, name), 'wb').write(data)
                except Exception as e:
                    print('precedent %s absent (%s)' % (name, e))
    print('donnees precedentes : %s' % (', '.join(got) or 'aucune'))
    return 0


def lieux_complete(folder):
    try:
        ix = json.load(open(os.path.join(folder, 'lieux.json'), encoding='utf-8'))
        names = ['lieux/%02d.json' % i for i in range(math.ceil(ix['n'] / ix['size']))]
        return names if all(os.path.exists(os.path.join(folder, n)) for n in names) else None
    except Exception:
        return None


def para(out, dst):
    """thermiques : calcul du jour, sinon derniere sauvegarde (branche para-donnees)"""
    src = os.path.join(out, 'para')
    tmp = None
    if not os.path.exists(os.path.join(src, 'index.json')):
        url = os.environ.get('PARA_SOURCE') or ('https://github.com/%s.git' % os.environ['GITHUB_REPOSITORY'] if os.environ.get('GITHUB_REPOSITORY') else '')
        if not url:
            return 'absent'
        tmp = tempfile.mkdtemp()
        r = subprocess.run(['git', 'clone', '-q', '--depth', '1', '--branch', 'para-donnees', url, tmp], capture_output=True, text=True)
        src = os.path.join(tmp, 'para')
        if r.returncode != 0 or not os.path.exists(os.path.join(src, 'index.json')):
            shutil.rmtree(tmp, ignore_errors=True)
            return 'absent'
    try:
        json.load(open(os.path.join(src, 'index.json'), encoding='utf-8'))
        shutil.copytree(src, os.path.join(dst, 'para'))
        return 'precedent' if tmp else 'nouveau'
    except Exception as e:
        print('thermiques illisibles (%s)' % e)
        shutil.rmtree(os.path.join(dst, 'para'), ignore_errors=True)
        return 'absent'
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)


def avalanches(dst):
    """carte de risque : dernier calcul depose par avalanches.yml sur la branche avalanche-donnees"""
    url = os.environ.get('AVAL_SOURCE') or ('https://github.com/%s.git' % os.environ['GITHUB_REPOSITORY'] if os.environ.get('GITHUB_REPOSITORY') else '')
    if not url:
        return 'absent'
    tmp = tempfile.mkdtemp()
    try:
        r = subprocess.run(['git', 'clone', '-q', '--depth', '1', '--branch', 'avalanche-donnees', url, tmp], capture_output=True, text=True)
        src = os.path.join(tmp, 'av')
        if r.returncode != 0:
            return 'absent'
        json.load(open(os.path.join(src, 'index.json'), encoding='utf-8'))
        shutil.copytree(src, os.path.join(dst, 'av'))
        # fond fixe de l'itineraire (relief 10 m, parcours connus), depose une fois par relief.yml
        r = subprocess.run(['git', 'clone', '-q', '--depth', '1', '--branch', 'relief-donnees', url, os.path.join(tmp, 'fond')], capture_output=True, text=True)
        if r.returncode != 0:
            return 'sans itineraire'
        shutil.move(os.path.join(tmp, 'fond', 'fond'), os.path.join(dst, 'av', 'fond'))
        # fond satellite d'hiver, facultatif (satellite.yml)
        r = subprocess.run(['git', 'clone', '-q', '--depth', '1', '--branch', 'satellite-donnees', url, os.path.join(tmp, 'sat')], capture_output=True, text=True)
        if r.returncode == 0:
            shutil.move(os.path.join(tmp, 'sat', 's'), os.path.join(dst, 'av', 'fond', 's'))
        # parcours des stations d'apres OpenStreetMap, facultatifs (balises.yml)
        r = subprocess.run(['git', 'clone', '-q', '--depth', '1', '--branch', 'balises-donnees', url, os.path.join(tmp, 'bal')], capture_output=True, text=True)
        if r.returncode == 0:
            shutil.move(os.path.join(tmp, 'bal', 'b'), os.path.join(dst, 'av', 'fond', 'b'))
        return 'sauvegarde'
    except Exception as e:
        print('carte avalanches illisible (%s)' % e)
        shutil.rmtree(os.path.join(dst, 'av'), ignore_errors=True)
        return 'absent'
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def widget(dst):
    """widget.json (~30 ko) : par station, la prevision par demi-journee au sommet du domaine, comme la carte
    d'un favori : [neige cm, basse, haute, pluie mm, min, max, nuages %, rafales km/h]. Jamais bloquant."""
    try:
        ms = json.load(open(os.path.join(dst, 'meteosuisse.json'), encoding='utf-8'))
        page = open(os.path.join(HERE, 'index.html'), encoding='utf-8').read()
        cfg = json.loads(re.search(r'<script id="cfg" type="application/json">(.*?)</script>', page, re.S).group(1))
        r1 = lambda v: None if v is None else round(v, 1)
        r0 = lambda v: None if v is None else round(v)
        out = []
        for slug, r in sorted((ms.get('resorts') or {}).items()):
            c = cfg['resorts'].get(slug)
            if not c or not r.get('p'):
                continue
            ll = cfg.get('fallback', {}).get(slug)
            out.append({'s': slug, 'n': c.get('n', slug), 'c': c.get('c', ''), 'a': c.get('t') or (r.get('a') or [0, 0])[1],
                        'pt': [(r.get('b') or [''])[0], (r.get('t') or [''])[0]], 'll': ll,
                        'p': [None if x is None else [r1(x[0]), r1(x[1]), r1(x[2]), r1(x[4]), r0(x[7]), r0(x[8]), r0(x[12]), r0(x[10])]
                              for x in r['p']]})
        json.dump({'gen': ms.get('gen'), 'run': ms.get('run'), 'per': ms.get('per'), 'r': out},
                  open(os.path.join(dst, 'widget.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        return 'nouveau'
    except Exception as e:
        print('widget.json non ecrit (%s)' % e)
        return 'absent'


def build(out, old, dst):
    try:
        pub = json.load(open(os.path.join(out, 'publish.json'), encoding='utf-8'))
    except Exception:
        pub = {}
    if os.path.exists(dst):
        shutil.rmtree(dst)
    os.makedirs(os.path.join(dst, 'lieux'))
    state = {}
    for name in DATA:
        if name == 'climat.json' and os.path.exists(os.path.join(out, name)):  # ecart aux normales (climat.py), facultatif
            pub = list(pub) + [name]
        src = os.path.join(out if name in pub else old, name)
        if os.path.exists(src):
            shutil.copy(src, os.path.join(dst, name))
            state[name] = 'nouveau' if name in pub else 'precedent'
        else:
            state[name] = 'absent'
    base = out if 'lieux.json' in pub else old
    names = lieux_complete(base)
    if names:
        mets = [n.replace('lieux/', 'lieux/m') for n in names]
        for n in ['lieux.json'] + names + [m for m in mets if os.path.exists(os.path.join(base, *m.split('/')))]:
            shutil.copy(os.path.join(base, *n.split('/')), os.path.join(dst, *n.split('/')))
        state['lieux'] = 'nouveau' if base == out else 'precedent'
    else:
        state['lieux'] = 'absent'
    slf = os.path.join(dst, 'slf.json')
    if os.path.exists(slf):  # pas de fiches de profil sur le site public : la page met un lien vers le PDF du SLF
        d = json.load(open(slf, encoding='utf-8'))
        for p in d.get('profiles') or []:
            p.pop('img', None)
        json.dump(d, open(slf, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    for name in STATIC:
        shutil.copy(os.path.join(HERE, name), os.path.join(dst, os.path.basename(name)))
    # version de la page : la page compare la sienne a version.json et se recharge si une plus recente est en ligne
    page = open(os.path.join(HERE, 'index.html'), encoding='utf-8').read()
    ver = hashlib.sha256((page + ''.join(open(os.path.join(HERE, 'avalanche', n), encoding='utf-8').read() for n in ('carte.js', 'itineraire.js'))).encode('utf-8')).hexdigest()[:12]
    open(os.path.join(dst, 'index.html'), 'w', encoding='utf-8').write(page.replace("'__APPV__'", "'%s'" % ver))
    json.dump({'v': ver}, open(os.path.join(dst, 'version.json'), 'w'))
    state['thermiques'] = para(out, dst)
    state['avalanches'] = avalanches(dst)
    state['widget'] = widget(dst)
    print('site : ' + ', '.join('%s %s' % kv for kv in state.items()))
    if state['slf.json'] == 'absent' or state['meteosuisse.json'] == 'absent':
        print('ECHEC site : donnees indispensables absentes, rien a publier')
        return 1
    return 0


def main(a):
    if len(a) in (3, 4) and a[0] == 'prev':
        return prev(a[1], a[2], len(a) == 3)
    if len(a) == 4 and a[0] == 'build':
        return build(a[1], a[2], a[3])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
