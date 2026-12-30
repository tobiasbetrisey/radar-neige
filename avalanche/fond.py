#!/usr/bin/env python3
"""Radar neige - fond fixe de l'itineraire (une seule fois, branche relief-donnees).

  fond.py REL SORTIE   REL : relief prepare par avalanche.py relief ; ecrit SORTIE/fond :
    t/i_j.webp    tuiles de 640 mailles de 10 m : altitude en pas de 0,2 m (rouge fort, vert faible), bleu 1 foret, 2 eau, 3 glacier
    g/i_j.webp    carres de 25,6 km a 100 m : altitude en metres (rouge, vert), pente moyenne en demi-degres (bleu)
    rt/i_j.bin    parcours connus : classe u8, nombre de pas u16, depart i16 x2 (pas de 5 m), deplacements i8 x2
    index.json    tuiles et carres disponibles
Parcours : 1 ski, 2 raquettes, 3 chemin d'hiver balise, 4 sentier d'ete (reprise de routes.py du prototype).
"""
import io, json, os, re, sqlite3, struct, sys, time, zipfile
from collections import defaultdict
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import avalanche as A
E0, N1, TX, TY, N, W, H = A.E0, A.N1, A.TX, A.TY, A.N, A.W, A.H
D = 'https://data.geo.admin.ch/'
SRC = [(1, 'ch.swisstopo-karto.skitouren/skitouren/skitouren_2056.gpkg.zip', 'ski_network_2056', '1=1'),
       (2, 'ch.swisstopo-karto.schneeschuhrouten/schneeschuhrouten/schneeschuhrouten_2056.gpkg.zip', 'snowshoe_network_2056', "discipline='snowshoe_tour'"),
       (2, 'ch.astra.schneeschuhwanderwege/schneeschuhwanderwege/schneeschuhwanderwege_2056.gpkg', 'Schneeschuhwanderwege', '1=1'),
       (3, 'ch.astra.winterwanderwege/winterwanderwege/winterwanderwege_2056.gpkg', 'Winterwanderwege', '1=1'),
       (4, 'ch.swisstopo.swisstlm3d-wanderwege/swisstlm3d-wanderwege/swisstlm3d-wanderwege_2056_5728.gpkg.zip', 'tlm_strassen_strasse',
        "wanderwege in ('Wanderweg','Bergwanderweg') and kunstbaute<>'Tunnel'")]


def lines(b):
    o = 8 + [0, 32, 48, 48, 64][(b[3] >> 1) & 7]

    def g(o):
        e = '<' if b[o] else '>'; t, = struct.unpack_from(e + 'I', b, o + 1); o += 5
        hz = bool(t & 0x80000000) or (t % 10000) // 1000 in (1, 3); hm = bool(t & 0x40000000) or (t % 10000) // 1000 in (2, 3)
        k = (t & 0xffff) % 1000; d = 2 + hz + hm
        if k == 2:
            n, = struct.unpack_from(e + 'I', b, o); o += 4
            return [np.frombuffer(b, e + 'f8', n * d, o).reshape(n, d)[:, :2]], o + 8 * n * d
        if k in (5, 7):
            n, = struct.unpack_from(e + 'I', b, o); o += 4; r = []
            for _ in range(n):
                x, o = g(o); r += x
            return r, o
        raise ValueError('geometrie %d' % k)
    return g(o)[0]


def dp(p, t):
    if len(p) < 3:
        return p
    k = np.zeros(len(p), bool); k[[0, -1]] = 1; st = [(0, len(p) - 1)]
    while st:
        a, b = st.pop()
        if b - a < 2:
            continue
        v = p[b] - p[a]; q = p[a + 1:b] - p[a]; n = v @ v
        u = np.clip(q @ v / n, 0, 1)[:, None] if n else 0
        d = np.hypot(*(q - u * v).T); i = d.argmax()
        if d[i] > t:
            k[a + 1 + i] = 1; st += [(a, a + 1 + i), (a + 1 + i, b)]
    return p[k]


def merge(L):
    key = lambda p: tuple(np.round(p).astype(int)); ends = defaultdict(list)
    for i, a in enumerate(L):
        for e in (0, -1):
            ends[key(a[e])].append(i)
    used = [0] * len(L); out = []
    for i in range(len(L)):
        if used[i]:
            continue
        used[i] = 1; c = [L[i]]
        for side in (0, 1):
            while 1:
                k = key(c[-1][-1]); o = ends[k]
                if len(o) != 2:
                    break
                j = o[0] if used[o[1]] else o[1]
                if used[j]:
                    break
                used[j] = 1; b = L[j]
                c.append((b if key(b[0]) == k else b[::-1])[1:])
            c = [x[::-1] for x in c[::-1]]
        out.append(np.vstack(c))
    return out


def swissalti3d():
    """annee la plus recente du relief a 2 m, par km2 : 231 lignes (N 1302 -> 1072) de 365 signes (E 2480 -> 2844), base 36 de l'annee - 2000"""
    u = D + 'api/stac/v1/collections/ch.swisstopo.swissalti3d/items?limit=100'; Y = {}
    while u:
        d = json.loads(A.get(u))
        for f in d['features']:
            for a in f['assets'].values():
                m = re.search(r'swissalti3d_(\d{4})_(\d{4})-(\d{4})_2_2056_5728\.tif$', a['href'])
                if m:
                    k = int(m[2]), int(m[3]); Y[k] = max(Y.get(k, 0), int(m[1]))
        u = next((x['href'] for x in d['links'] if x['rel'] == 'next'), None)
    print('relief 2 m : %d km2, annees %s' % (len(Y), sorted(set(Y.values()))))
    assert len(Y) > 40000
    b = '0123456789abcdefghijklmnopqrstuvwxyz'
    return ''.join(b[Y[e, n] - 2000] if (e, n) in Y else '.' for n in range(1302, 1071, -1) for e in range(2480, 2845))


def main(rel, out):
    import rasterio.features as rf
    from rasterio.transform import from_origin
    from scipy.ndimage import binary_dilation
    from pyproj import Transformer
    from shapely.geometry import shape
    from shapely.ops import transform as stf
    t0 = time.time(); F = out + '/fond'
    # toutes les regions du bulletin, evaluees ou non, avec la marge de propagation de 1,5 km
    tr = Transformer.from_crs(4326, 2056, always_xy=True).transform
    fs = json.loads(A.get('https://aws.slf.ch/api/bulletin/caaml/fr/geojson'))['features']
    m = rf.rasterize([(stf(tr, shape(f['geometry'])), 1) for f in fs], (H // 10, W // 10), transform=from_origin(E0, N1, 100, 100), dtype='u1')
    m = binary_dilation(m, iterations=15)
    ok = m.reshape(TY, 64, TX, 64).any((1, 3))
    z = np.load(rel + '/z.npy', mmap_mode='r'); lc = np.load(rel + '/lc.npy', mmap_mode='r'); size = 0

    def dd(q):
        e = np.diff(np.diff(q.astype(int), axis=1, prepend=0), axis=0, prepend=0) % 65536
        return e >> 8, e & 255
    from concurrent.futures import ThreadPoolExecutor

    def tile(k):
        j, i = k; s = (slice(j * N, j * N + N), slice(i * N, i * N + N)); a, b = dd(np.array(z[s])); f = '%s/t/%d_%d.webp' % (F, i, j)
        A.webp(np.dstack([a, b, lc[s]]).astype('u1'), f); return os.path.getsize(f)
    with ThreadPoolExecutor(4) as ex:
        size = sum(ex.map(tile, [(j, i) for j in range(TY) for i in range(TX) if ok[j, i]]))
    print('%d tuiles de relief, %.0f Mo, %.0f s' % (ok.sum(), size / 1e6, time.time() - t0))
    z50 = np.vstack([z[j * N:j * N + N].reshape(128, 5, W // 5, 5).mean((1, 3)) / 5 for j in range(TY)]).astype('f4')
    gy, gx = np.gradient(z50, 50); sl = np.degrees(np.arctan(np.hypot(gx, gy))) * 2
    mean2 = lambda a: a.reshape(H // 10, 2, W // 10, 2).mean((1, 3))
    zc, sc = np.round(mean2(z50)), np.clip(np.round(mean2(sl)), 0, 255)
    pad = lambda a: np.pad(a, ((0, -(H // 10) % 256), (0, -(W // 10) % 256)), mode='edge')
    zc, sc, mc = pad(zc), pad(sc), pad(m); G = []
    for j in range(zc.shape[0] // 256):
        for i in range(zc.shape[1] // 256):
            s = (slice(j * 256, j * 256 + 256), slice(i * 256, i * 256 + 256))
            if mc[s].any():
                a, b = dd(zc[s]); A.webp(np.dstack([a, b, sc[s]]).astype('u1'), '%s/g/%d_%d.webp' % (F, i, j)); G.append('%d_%d' % (i, j))
    # parcours connus, decoupes en carres de 25,6 km
    box = defaultdict(list)
    for cl, u, t, w in SRC:
        b = A.get(D + u, 600)
        if u.endswith('.zip'):
            zf = zipfile.ZipFile(io.BytesIO(b)); b = zf.read(sorted((n for n in zf.namelist() if n.lower().endswith('.gpkg')), key=lambda n: t not in n)[0])
        open(rel + '/rt.gpkg', 'wb').write(b); c = sqlite3.connect(rel + '/rt.gpkg')
        g, = c.execute('select column_name from gpkg_geometry_columns where lower(table_name)=lower(?)', (t,)).fetchone()
        L = [a for r in c.execute('select "%s" from "%s" where %s' % (g, t, w)) if r[0] for a in lines(r[0]) if len(a) > 1]
        c.close(); os.remove(rel + '/rt.gpkg'); L = merge(L); km = 0
        for a in L:
            a = dp(a, 3.); km += np.hypot(*np.diff(a, axis=0).T).sum() / 1000
            q = np.round((a - [E0, N1]) * [1, -1] / 5).astype(int); r = [q[0]]
            for p in q[1:]:
                d = p - r[-1]; k = int(np.ceil(abs(d).max() / 125)); o = r[-1]
                r += [np.round(o + d * z_ / k).astype(int) for z_ in range(1, k + 1)] if k else []
            r = np.array(r)
            if len(r) < 2:
                continue
            c_ = r // 5120; ids = sorted({tuple(x) for x in c_})
            for x in ids:
                on = (c_ == x).all(1); seg = on[:-1] | on[1:]; i = 0
                while i < len(seg):
                    if not seg[i]:
                        i += 1; continue
                    j = i
                    while j < len(seg) and seg[j] and j - i < 60000:
                        j += 1
                    dl = np.diff(r[i:j + 1], axis=0); s = r[i] - np.array(x) * 5120
                    box['%d_%d' % x].append(struct.pack('<BHhh', cl, len(dl), *map(int, s)) + dl.astype('i1').tobytes()); i = j
        print('parcours', cl, t, len(L), 'lignes', round(km), 'km')
        assert km > 100
    os.makedirs(F + '/rt', exist_ok=True); R = [k for k in box if k in set(G)]
    for k in R:
        open('%s/rt/%s.bin' % (F, k), 'wb').write(b''.join(box[k]))
    json.dump(dict(t=''.join('1' if x else '.' for x in ok.ravel()), g=sorted(G), rt=sorted(R), z2=swissalti3d()), open(F + '/index.json', 'w'), separators=(',', ':'))
    print('parcours %.1f Mo, %d carres, OK en %.0f s' % (sum(map(len, sum((box[k] for k in R), []))) / 1e6, len(G), time.time() - t0))


if __name__ == '__main__':
    main(*sys.argv[1:3])
