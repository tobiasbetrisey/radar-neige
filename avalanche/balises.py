#!/usr/bin/env python3
"""Radar neige - parcours de ski de randonnee absents du reseau swisstopo, surtout les parcours balises des stations.

  balises.py EXTRAIT.osm.pbf SORTIE
Source : OpenStreetMap (ODbL), objets piste:type=skitour. Les troncons deja couverts par les itineraires swisstopo (a moins de
60 m) sont retires. Ecrit SORTIE/b/i_j.json (carres de 25,6 km) : [[nom, difficulte, [x, y, dx, dy...]]], pas de 5 m, et b/index.json.
"""
import io, json, os, sqlite3, sys, zipfile
from collections import defaultdict
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import avalanche as A
import fond


def main(pbf, out):
    import osmium
    from pyproj import Transformer
    from rasterio.features import rasterize
    from rasterio.transform import from_origin
    from shapely.geometry import LineString
    ski = lambda t: 'skitour' in (t.get('piste:type') or '').split(';')
    rel = {}

    class R(osmium.SimpleHandler):
        def relation(self, r):
            if ski(r.tags):
                for m in r.members:
                    if m.type == 'w':
                        rel[m.ref] = (r.tags.get('piste:name') or r.tags.get('name') or r.tags.get('ref') or '', r.tags.get('piste:difficulty') or '')
    R().apply_file(pbf); W = []

    class L(osmium.SimpleHandler):
        def way(self, w):
            if (ski(w.tags) or w.id in rel) and w.tags.get('piste:abandoned') != 'yes' and w.tags.get('area') != 'yes':
                try:
                    p = [(n.lon, n.lat) for n in w.nodes]
                except osmium.InvalidLocationError:
                    return
                q = rel.get(w.id, ('', ''))
                if len(p) > 1:
                    W.append((w.tags.get('piste:name') or q[0] or w.tags.get('name') or '', w.tags.get('piste:difficulty') or q[1], np.array(p)))
    L().apply_file(pbf, locations=True)
    tr = Transformer.from_crs(4326, 2056, always_xy=True)
    b = A.get(fond.D + fond.SRC[0][1], 600); zf = zipfile.ZipFile(io.BytesIO(b))
    open('sac.gpkg', 'wb').write(zf.read(sorted((n for n in zf.namelist() if n.lower().endswith('.gpkg')), key=lambda n: fond.SRC[0][2] not in n)[0]))
    c = sqlite3.connect('sac.gpkg'); g, = c.execute('select column_name from gpkg_geometry_columns where table_name=?', (fond.SRC[0][2],)).fetchone()
    sac = [LineString(a).buffer(60) for r in c.execute('select "%s" from "%s"' % (g, fond.SRC[0][2])) if r[0] for a in fond.lines(r[0]) if len(a) > 1]
    M = rasterize([(s, 1) for s in sac], (A.H // 2, A.W // 2), transform=from_origin(A.E0, A.N1, 20, 20), dtype='u1')
    box = defaultdict(list); km = tot = 0; anz = []
    # un parcours nomme, surtout nouveau, est garde en entier ; un parcours surtout present chez swisstopo ne l'est que pour ses parties nouvelles
    part = defaultdict(lambda: [0., 0.])
    for n, d, p in W:
        xy = np.column_stack(tr.transform(p[:, 0], p[:, 1])); s = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]; t = np.arange(0, s[-1], 20)
        ij = ((np.column_stack([np.interp(t, s, xy[:, k]) for k in (0, 1)]) - [A.E0, A.N1]) * [1, -1] / 20).astype(int)
        ij = ij[((ij >= 0) & (ij < [A.W // 2, A.H // 2])).all(1)]; part[n][0] += len(ij); part[n][1] += (M[ij[:, 1], ij[:, 0]] == 0).sum()
    for n, d, p in W:
        xy = np.column_stack(tr.transform(p[:, 0], p[:, 1])); s = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]
        if s[-1] < 1:
            continue
        tot += s[-1] / 1000; t = np.unique(np.r_[s, np.arange(0, s[-1], 20)]); q = np.column_stack([np.interp(t, s, xy[:, k]) for k in (0, 1)])
        ij = ((q - [A.E0, A.N1]) * [1, -1] / 20).astype(int); ok = ((ij >= 0) & (ij < [A.W // 2, A.H // 2])).all(1)
        new = ok.copy(); new[ok] = M[ij[ok][:, 1], ij[ok][:, 0]] == 0
        if n and part[n][1] > .4 * part[n][0]:
            new = ok.copy()
        i = 0
        while i < len(q):
            if not new[i]:
                i += 1; continue
            j = i
            while j + 1 < len(q) and new[j + 1]:
                j += 1
            seg = q[max(0, i - 1):j + 2]; i = j + 1; ln = np.hypot(*np.diff(seg, axis=0).T).sum() if len(seg) > 1 else 0
            if ln < min(150, .45 * s[-1]) or not ok[max(0, j - 1)]:
                continue
            km += ln / 1000; v = np.round((fond.dp(seg, 3.) - [A.E0, A.N1]) * [1, -1] / 5).astype(int)
            row = [n, d, np.r_[v[:1], np.diff(v, axis=0)].ravel().tolist()]
            for k in {tuple(x) for x in np.vstack([v, ((v[1:] + v[:-1]) // 2)]) // 5120}:
                box['%d_%d' % k].append(row)
            if 2592000 < seg[:, 0].mean() < 2600000 and 1125000 < seg[:, 1].mean() < 1133000:
                anz.append((n, d, round(ln)))
    print('%d objets OSM, %.0f km, dont %.0f km absents de swisstopo ; Anzere : %s' % (len(W), tot, km, anz))
    assert tot > 200
    os.makedirs(out + '/b', exist_ok=True)
    for k, v in box.items():
        json.dump(v, open('%s/b/%s.json' % (out, k), 'w', encoding='utf-8'), separators=(',', ':'), ensure_ascii=False)
    json.dump(sorted(box), open(out + '/b/index.json', 'w'))


if __name__ == '__main__':
    main(*sys.argv[1:3])
