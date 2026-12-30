#!/usr/bin/env python3
"""Radar neige - carte de risque d'avalanche pour toute la Suisse (indice experimental, non valide).

  avalanche.py relief REL        relief 10 m et couverture du sol (une fois, garde en cache), plus REL/pub (relief de la carte 3D)
  avalanche.py run REL SORTIE    telecharge bulletin, previsions, stations, neige ; calcule J a J+3 ; ecrit SORTIE/av et SORTIE/historique

Reprend sans les changer les formules et seuils du document de reprise du 30.12.2026 (prototype du Valais, vmet.py et vmodel.py).
Seule l'emprise change. Grille MN95 : coin nord-ouest E0, N1, mailles de 10 m, tuiles de 640 mailles.
"""
import base64, csv, gzip, io, json, math, os, re, sys, time, urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from multiprocessing import Pool
from zoneinfo import ZoneInfo
import numpy as np

E0, N1 = 2480000, 1302400
TX, TY, N = 57, 36, 640                       # tuiles de 6,4 km
W, H = TX * N, TY * N
NX, NY = W // 960 + 1, H // 960 + 1           # noeuds meteo tous les 9,6 km
HX, HY = W // 20 + 1, H // 20 + 1             # hauteur de neige tous les 200 m
A = np.array([500, 1000, 1500, 2000, 2500, 3000, 3500.])
SC = {'c': ('rka150p0', 'fu3010h0'), 'l': ('rreq10p0', 'fu3q10h0'), 'h': ('rreq90p0', 'fu3q90h0')}
CX = np.array([0, 10, 20, 30, 45, 60, 80, 100, 130, 170.])
CY = np.array([1, 1.7, 2.3, 2.7, 3.1, 3.5, 3.9, 4.1, 4.4, 4.7])
TH = [.06, .18, .5, 1.2, 3]
PAL = np.array([[0, 0, 0, 0], [255, 232, 120, 255], [255, 170, 50, 255], [238, 90, 40, 255], [190, 20, 35, 255],
                [95, 5, 30, 255], [110, 122, 134, 120]], 'u1')   # 6 : non evalue
JOBS = [('c', 0)] + [(s, d) for s in 'clh' for d in (1, 2, 3)]
P = 150
LUT = 2.0 ** (np.arange(81) / 8 - 6)
CH = ZoneInfo('Europe/Zurich')
STAC = 'https://data.geo.admin.ch/'
COG = '/vsicurl/' + STAC + 'ch.swisstopo.swissaltiregio/swissaltiregio/swissaltiregio_2056_5728.tif'
WCOV = '/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N45E0%02d_Map.tif'


def get(url, t=90, head=False):
    for k in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'radar-neige'}), timeout=t) as r:
                b = r.read()
                return (b, r.headers) if head else b
        except Exception as e:
            if k == 4:
                raise RuntimeError('%s : %s' % (url, e))
            time.sleep(3 * (k + 1))


def webp(a, f):
    from PIL import Image
    os.makedirs(os.path.dirname(f), exist_ok=True)
    Image.fromarray(a).save(f, 'WEBP', lossless=True, quality=60, method=4)


def dd(q):
    """altitude en metres -> differences doubles sur 16 bits (rouge fort, vert faible)"""
    q = np.round(q).astype(int)
    e = np.diff(np.diff(q, axis=1, prepend=0), axis=0, prepend=0) % 65536
    return np.dstack([e >> 8, e & 255, e * 0]).astype('u1')


# ------------------------------------------------------------------ relief
def relief(rel):
    import rasterio
    from rasterio.transform import from_origin
    from rasterio.warp import reproject, Resampling
    from rasterio.windows import from_bounds
    os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR', GDAL_HTTP_MULTIRANGE='YES', GDAL_HTTP_MAX_RETRY='6', GDAL_HTTP_RETRY_DELAY='3')
    os.makedirs(rel, exist_ok=True)
    t = time.time()
    z = np.lib.format.open_memmap(rel + '/z.npy', 'w+', 'i2', (H, W))   # pas de 0,2 m

    def rd(k):
        j, i = k
        with rasterio.open(COG) as s:
            a = s.read(1, window=from_bounds(E0 + i * 6400, N1 - (j + 1) * 6400, E0 + (i + 1) * 6400, N1 - j * 6400, s.transform))
        z[j * N:j * N + N, i * N:i * N + N] = np.round(np.where((a > -100) & (a < 5000), a, 0) * 5)
    with ThreadPoolExecutor(16) as ex:
        list(ex.map(rd, [(j, i) for j in range(TY) for i in range(TX)]))
    z.flush()
    print('relief 10 m en %.0f s, max %.0f m' % (time.time() - t, z[::4, ::4].max() / 5))
    lc = np.zeros((H, W), 'u1')
    for lon in (3, 6, 9):
        with rasterio.open(WCOV % lon) as s:
            w = s.window(max(lon, 5.7), 45.7, min(lon + 3, 10.7), 48)
            a, tr = s.read(1, window=w), s.window_transform(w)
            tmp = np.zeros((H, W), 'u1')
            reproject(a, tmp, src_transform=tr, src_crs=s.crs, dst_transform=from_origin(E0, N1, 10, 10), dst_crs='EPSG:2056',
                      resampling=Resampling.nearest, num_threads=4)
            np.maximum(lc, tmp, out=lc)
    np.save(rel + '/lc.npy', ((lc == 10) * 1 + (lc == 80) * 2 + (lc == 70) * 3).astype('u1'))
    z4 = np.zeros((H // 4, W // 4), 'f4')
    for j in range(TY):
        z4[j * 160:j * 160 + 160] = z[j * N:j * N + N].reshape(160, 4, W // 4, 4).mean((1, 3)) / 5
    np.save(rel + '/z4.npy', z4)
    webp(dd(z4.reshape(H // 16, 4, W // 16, 4).mean((1, 3))), rel + '/pub/0.webp')
    pad = np.pad(z4, ((0, -(H // 4) % 640), (0, -(W // 4) % 640)), mode='edge')
    for j in range(pad.shape[0] // 640):
        for i in range(pad.shape[1] // 640):
            webp(dd(pad[j * 640:j * 640 + 640, i * 640:i * 640 + 640]), rel + '/pub/1/%d_%d.webp' % (i, j))
    print('relief et couverture du sol prets en %.0f s' % (time.time() - t))


# ------------------------------------------------------------------ meteo, bulletin, neige
def num(r):
    v = {'low': 1, 'moderate': 2, 'considerable': 3, 'high': 4, 'very_high': 5}[r['mainValue']]
    return v + {'minus': -.33, 'plus': .33}.get(((r.get('customData') or {}).get('CH') or {}).get('subdivision'), 0)


def qd(T):
    return np.interp(T, [-14, -8, -2, 0, 1.5], [1.4, 1.2, 1, .5, 0])


G = {}


def fit(w, V, z):
    """regression ponderee par l'altitude, pente retenue vers la moyenne"""
    ok = np.isfinite(V).all(1); w = w[ok] / w[ok].sum(); zz = (z[ok] - 2000) / 1000; V = V[ok]; m = w @ zz; mv = w @ V
    b = (w * (zz - m)) @ V / ((w * (zz - m) ** 2).sum() + .02)
    return mv + ((A - 2000) / 1000 - m)[:, None] * b


def node(xy):
    x, y = xy
    e, n, z, F, lead, days, O, hrs, col = (G[k] for k in ('e', 'n', 'z', 'F', 'lead', 'days', 'O', 'hrs', 'col'))
    d2 = (e - x) ** 2 + (n - y) ** 2
    w0 = np.exp(-d2 / (2 * 8e3 ** 2)) + 1e-6 * np.exp(-d2 / (2 * 25e3 ** 2))
    nr = d2 < 1e10                                   # 100 km : au-dela, le poids est negligeable
    if nr.sum() < 20:
        nr = np.argsort(d2)[:200]
    w, zn = w0[nr] + 1e-300, z[nr]
    N_ = {}
    hh = [t for d in lead + days for t in hrs[d] if t in col['h']]
    ix = {t: i for i, t in enumerate(hh)}; jh = [col['h'][t] for t in hh]
    T = fit(w, F['tre200h0'][nr][:, jh], zn)
    R = np.nan_to_num(np.clip(fit(w, F['rre150h0'][nr][:, jh], zn), 0, None))
    hi = z > 2100
    for s, (rk, wk) in SC.items():
        c = np.zeros(7); a = np.zeros(7); r = dict(n=[], c=[], h=[], q=[])
        MM = np.clip(fit(w, F[rk][nr][:, [col['d'][d] for d in lead + days]], zn), 0, None)
        for i, d in enumerate(lead + days):
            if i == len(lead):
                c = np.zeros(7)
            j = [ix[t] for t in hrs[d] if t in ix]; Tj = T[:, j]; Rj = R[:, j] + .001
            q = (qd(Tj) * Rj).sum(1) / Rj.sum(1); cm = MM[:, i] * q
            k17 = [ix[t] for u, t in enumerate(hrs[d]) if t in ix and u < 17]
            fr = R[:, k17].sum(1) / np.maximum(R[:, j].sum(1), 1e-6) if R[:, j].sum() > 0 else np.zeros(7)
            if i >= len(lead):
                r['q'].append(c + cm * np.clip(fr, 0, 1))
            melt = 1.1 * np.clip(Tj, 0, None).mean(1); c = c * .92 + cm; a = a * .94 + cm - melt
            if i < len(lead):
                continue
            r['n'].append(cm); r['c'].append(c); r['h'].append(a)
        N_[s] = {k: np.round(np.array(v)[:4]).astype(int).tolist() for k, v in r.items()}
        N_[s]['w'] = []; N_[s]['t'] = []
        for i in range(4):
            ts = [col['h'][t] for d in days[:i + 1] for t in (hrs[d][:17] if d == days[i] else hrs[d]) if t in ix]
            V = F[wk][hi][:, ts]; D = F['dkl010h0'][hi][:, ts]; RR = np.nan_to_num(F['rre150h0'][hi][:, ts]) + .1
            g = w0[hi][:, None] * RR * (np.isfinite(V) & np.isfinite(D)); V = np.nan_to_num(V)
            se = np.round(np.nan_to_num(D) / 45).astype(int) % 8
            acc = np.bincount(se.ravel(), (g * V * V).ravel(), 8); t = g.sum()
            if not acc.sum() > 0:                    # tres loin des Alpes : pas de vent d'altitude, pas de transport
                N_[s]['w'].append([.12] * 8); N_[s]['t'].append(0.); continue
            N_[s]['w'].append(np.round(acc / acc.sum(), 2).tolist())
            N_[s]['t'].append(round(float(np.clip(((g * V).sum() / t - 12) / 25, 0, 1)), 2))
    ow = np.array([np.exp(-((a - x) ** 2 + (b - y) ** 2) / (2 * 12e3 ** 2)) + 1e-9 for a, b, _ in O])
    N_['o'] = np.round((ow[:, None] * np.array([q for *_, q in O])).sum(0) / ow.sum(), 2).tolist()
    return N_


def meteo(rel):
    import pandas as pd
    from PIL import Image
    from pyproj import Transformer
    from rasterio.features import rasterize
    from rasterio.transform import from_origin
    from scipy.ndimage import map_coordinates
    from shapely.geometry import shape
    from shapely.ops import transform as stf
    t0 = time.time()
    bull = json.loads(get('https://aws.slf.ch/api/bulletin/caaml/fr/geojson'))
    feats = [f for f in bull['features'] if f['properties'].get('dangerRatings')]
    pz = lambda t: datetime.fromisoformat(t.replace('Z', '+00:00')).astimezone(CH)
    BS, BE = Counter((f['properties']['validTime']['startTime'], f['properties']['validTime']['endTime']) for f in feats).most_common(1)[0][0]
    BD = datetime.combine(pz(BE).date(), datetime.min.time())
    # neige au sol SLF
    raw, hd = get('https://snow-maps-hs.slf.ch/public/hs/map/HS1D-v2/current/encoded', head=True)
    ex = json.loads(hd['ch.slf.snow-maps.extent']); HV = pz(hd['ch.slf.snow-maps.valid-at'])
    a = np.array(Image.open(io.BytesIO(raw)).convert('RGBA')).astype('f4'); h, w = a.shape[:2]
    v = np.where(a[..., 0] > 0, 1 + a[..., 0] / 255 * 399, 0)
    ee, nn = np.meshgrid(E0 + np.arange(HX) * 200., N1 - np.arange(HY) * 200.)
    x, y = Transformer.from_crs(2056, 3857, always_xy=True).transform(ee, nn)
    hs = map_coordinates(v, [(ex[3] - y) / (ex[3] - ex[1]) * h - .5, (x - ex[0]) / (ex[2] - ex[0]) * w - .5], order=1, cval=0)
    hs = np.clip(np.round(hs / 2), 0, 255) * 2
    np.save(rel + '/hs.npy', hs.astype('f4'))
    HD = min(datetime.combine(HV.date(), datetime.min.time()), BD)
    lead = [HD + timedelta(days=i) for i in range((BD - HD).days)]
    days = [BD + timedelta(days=i) for i in range(4)]
    # previsions MeteoSuisse : dernier passage complet
    C = 'ch.meteoschweiz.ogd-local-forecasting'
    run = None
    for back in (0, 1):
        J = (datetime.now(timezone.utc) - timedelta(days=back)).strftime('%Y%m%d')
        try:
            item = get(STAC + 'api/stac/v1/collections/%s/items/%s-ch' % (C, J)).decode()
        except RuntimeError:
            continue
        n = Counter(r for r, _ in set(re.findall(r'lssw\.(\d+)\.([a-z0-9]+)', item)))
        ok = sorted(r for r in n if n[r] >= 30)
        if ok:
            run = ok[-1]
            break
    if not run:
        raise RuntimeError('aucune prevision MeteoSuisse complete')
    pt = pd.read_csv(io.BytesIO(get(STAC + C + '/ogd-local-forecasting_meta_point.csv')), sep=';', encoding='latin1')
    pt = pt.rename(columns={'point_id': 'id', 'point_height_masl': 'z', 'point_coordinates_lv95_east': 'e', 'point_coordinates_lv95_north': 'n'})
    pt = pt.dropna(subset=['z', 'e', 'n']).drop_duplicates('id').set_index('id')
    K = ['rre150h0', 'tre200h0', 'fu3010h0', 'fu3q10h0', 'fu3q90h0', 'dkl010h0', 'rka150p0', 'rreq10p0', 'rreq90p0']

    def rd(k):
        d = pd.read_csv(io.BytesIO(get(STAC + '%s/%s-ch/vnut12.lssw.%s.%s.csv' % (C, J, run, k), 180)), sep=';', engine='pyarrow')
        return d[d.point_id.isin(pt.index)].pivot_table(index='point_id', columns='Date', values=k).reindex(pt.index)
    with ThreadPoolExecutor(3) as ex_:
        F = dict(zip(K, ex_.map(rd, K)))
    hc = sorted(set.intersection(*[set(F[k].columns) for k in K[:6]]))
    dk = lambda d: int(d.strftime('%Y%m%d0000'))
    dc = [d for d in lead + days if dk(d) in F['rka150p0'].columns]
    lead = [d for d in lead if d in dc]
    if any(d not in dc for d in days):
        raise RuntimeError('previsions incompletes pour %s' % days)
    # vent observe, stations IMIS de type vent
    tr = Transformer.from_crs(4326, 2056, always_xy=True)
    O = []

    def imis(s):
        try:
            d = json.loads(get('https://public-meas-data-v2.slf.ch/public/station-data/timeseries/week/current/IMIS/' + s['code'], 30))
        except Exception:
            return None
        di = {q['timestamp']: q['value'] for q in d.get('windDirectionMean') or []}; w = np.zeros(8)
        for q in d.get('windVelocityMean') or []:
            b, v = di.get(q['timestamp']), q['value']
            if b is not None and v is not None and v > 15:
                w[int(round(b / 45)) % 8] += v * v
        return (*tr.transform(s['lon'], s['lat']), w / w.sum()) if w.sum() > 0 else None
    st = [s for s in json.loads(get('https://measurement-api.slf.ch/public/api/imis/stations')) if s['type'] == 'WIND']
    with ThreadPoolExecutor(8) as ex_:
        O = [o for o in ex_.map(imis, st) if o]
    if len(O) < 10:
        raise RuntimeError('vent observe : %d stations seulement' % len(O))
    print('J = %s, bulletin %s -> %s, previsions %s, neige SLF %s (%d jour(s) d ecart), %d lieux, %d stations de vent'
          % (BD.date(), BS, BE, run, HV, len(lead), len(pt), len(O)))
    G.update(e=pt.e.values.astype(float), n=pt.n.values.astype(float), z=pt.z.values.astype(float), O=O, lead=lead, days=days,
             hrs={d: [int((d + timedelta(hours=h)).strftime('%Y%m%d%H00')) for h in range(24)] for d in lead + days},
             col={'h': {t: i for i, t in enumerate(hc)}, 'd': {d: i for i, d in enumerate(dc)}},
             F={k: (F[k][hc] if k in K[:6] else F[k][[dk(d) for d in dc]]).values.astype(float) for k in K})
    with Pool(4) as p:
        nodes = p.map(node, [(E0 + i * 9600., N1 - j * 9600.) for j in range(NY) for i in range(NX)], chunksize=8)

    def at(s, i, px, py):
        fx, fy = np.clip((px - E0) / 9600, 0, NX - 1.001), np.clip((N1 - py) / 9600, 0, NY - 1.001); a, b = int(fx), int(fy); u, v = fx - a, fy - b
        g = lambda r, c: np.array(nodes[r * NX + c][s]['q'][i], float)
        return float(np.interp(2500, A, (g(b, a) * (1 - u) + g(b, a + 1) * u) * (1 - v) + (g(b + 1, a) * (1 - u) + g(b + 1, a + 1) * u) * v))
    curve = lambda x: float(np.interp(x, CX, CY))
    AS = 'N NE E SE S SW W NW'.split(); rg = []; sh = []
    for f in feats:
        p = f['properties']; g = stf(tr.transform, shape(f['geometry']))
        ev = {x['date']: x['dangerRating'] for x in ((p.get('customData') or {}).get('CH') or {}).get('dangerRatingEvolution') or []}
        d0 = max(num(r) for r in p['dangerRatings']); k = str(days[1].date()); d1 = num(ev[k]) if k in ev else d0
        ap = p.get('avalancheProblems') or []
        pr = [[int((q.get('elevation') or {}).get('lowerBound') or 0), [int(s in (q.get('aspects') or AS)) for s in AS]] for q in ap]
        c = g.representative_point(); off = float(np.clip(d1 - curve(at('c', 1, c.x, c.y)), -.7, 1))
        dg = {s: [round(d0, 2)] + [round(max(curve(at(s, i, c.x, c.y)) + off, d1, d0), 2) for i in (1, 2, 3)] for s in SC}
        r = p['regions'][0]
        rg.append(dict(id=r['regionID'], n=r.get('name') or r['regionID'], d0=round(d0, 2), d1=round(d1, 2), p=pr, off=round(off, 2), dg=dg, pb=[q['problemType'] for q in ap]))
        sh.append((g, len(rg)))
    assert len(rg) < 255
    np.save(rel + '/reg.npy', rasterize(sh, (H // 10, W // 10), transform=from_origin(E0, N1, 100, 100), dtype='u1'))
    M = dict(day=str(BD.date()), bs=pz(BS).isoformat(), be=pz(BE).isoformat(), hv=HV.isoformat(), hd=len(lead), run=run, reg=rg, nodes=nodes)
    json.dump(M, open(rel + '/vmet.json', 'w'), separators=(',', ':'), ensure_ascii=False)
    print('%d regions, %d noeuds meteo en %.0f s' % (len(rg), len(nodes), time.time() - t0))
    return M


# ------------------------------------------------------------------ modele
def _runout():
    from numba import njit

    @njit(cache=False)
    def runout(order, z, R, tan, H, W):
        h = np.full(H * W, -1.0, np.float32); I = np.zeros(H * W, np.float32); dn = np.empty(8)
        for k in order:
            r = R[k]
            if r > .02 and r >= I[k]:
                I[k] = r
                if h[k] < 0: h[k] = 0
            if h[k] < 0 or I[k] < .02: continue
            y = k // W; x = k % W
            if y == 0 or x == 0 or y == H - 1 or x == W - 1: continue
            mxs = 0.; j = 0
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    if a == 0 and b == 0: continue
                    L = 14.142 if a and b else 10.; g = (z[k] - z[k + a * W + b]) / L; dn[j] = g; mxs = max(mxs, g); j += 1
            if mxs <= 0: continue
            j = 0
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    if a == 0 and b == 0: continue
                    g = dn[j]; j += 1
                    if g <= 0: continue
                    L = 14.142 if a and b else 10.; q = k + a * W + b
                    hh = min(h[k] + z[k] - z[q] - L * tan[k], 200.)
                    if hh < 0: continue
                    v = I[k] * (g / mxs) ** .35 * .995
                    if v > I[q]: I[q] = v
                    if hh > h[q]: h[q] = hh
        return np.maximum(R, .6 * I * np.clip(h / 20, 0, 1))
    return runout


S_ = {}


def init(rel, out):
    M = json.load(open(rel + '/vmet.json'))
    S_.update(M=M, rel=rel, out=out, reg=np.load(rel + '/reg.npy'), hs=np.load(rel + '/hs.npy'), z=np.load(rel + '/z.npy', mmap_mode='r'),
              lc=np.load(rel + '/lc.npy', mmap_mode='r'), run=_runout())


def blend(x, y):
    fx = np.clip(x / 960, 0, NX - 1.001); fy = np.clip(y / 960, 0, NY - 1.001); a = fx.astype(int); b = fy.astype(int); u = fx - a; v = fy - b
    return [(b * NX + a, (1 - u) * (1 - v)), (b * NX + a + 1, u * (1 - v)), ((b + 1) * NX + a, (1 - u) * v), ((b + 1) * NX + 1 + a, u * v)]


def field(nodes, bl, z, s, k, d):
    zi = np.clip((z - 500) / 500, 0, 5.999); i0 = zi.astype(int); f = zi - i0
    T = np.array([n[s][k][d] for n in nodes], 'f4')
    return sum(p * (T[n, i0] * (1 - f) + T[n, i0 + 1] * f) for n, p in bl)


def window(z, lc, x0, y0, jobs):
    """z, lc : fenetre ; x0, y0 : coin en mailles de 10 m ; rend {(s, d): indice} ou None si aucun depart possible"""
    from scipy import ndimage as nd
    M, reg = S_['M'], S_['reg']; nodes, RG = M['nodes'], M['reg']
    h, w = z.shape; g_ = lambda a, s: nd.gaussian_filter(a, s, truncate=3, mode='nearest')
    X = np.arange(x0, x0 + w) + .5; Y = np.arange(y0, y0 + h) + .5
    r = reg[np.ix_(np.clip((Y / 10).astype(int), 0, H // 10 - 1), np.clip((X / 10).astype(int), 0, W // 10 - 1))]
    zs = g_(z, .7); gy, gx = np.gradient(zs, 10); sl = np.degrees(np.arctan(np.hypot(gx, gy))).astype('f4'); asp = np.degrees(np.arctan2(-gx, gy)) % 360
    cur = g_(z, 3) - g_(z, 9)
    S = np.interp(sl, [25, 30, 35, 38, 42, 50, 60], [0, .35, .9, 1, .95, .5, .1]) * np.clip(1 - cur / 12, .8, 1.2) * np.where(lc == 1, .25, 1)
    S[lc == 2] = 0; S = np.clip(g_(S.astype('f4'), 1.5), 0, 1)
    if (S * (r > 0)).max() < .002:
        return None
    xx, yy = np.meshgrid(X, Y); bl = blend(xx, yy); hs = nd.map_coordinates(S_['hs'], [yy / 20, xx / 20], order=1, mode='nearest')
    SX = []; ay, ax = np.arange(h), np.arange(w)
    for t in range(8):
        dx, dy = math.sin(math.radians(t * 45)), -math.cos(math.radians(t * 45)); m = np.full(z.shape, -9., 'f4')
        for k in (3, 6, 10, 15, 22, 30):
            q = z[np.ix_(np.clip(ay + int(math.floor(dy * k + .5)), 0, h - 1), np.clip(ax + int(math.floor(dx * k + .5)), 0, w - 1))]
            m = np.maximum(m, (q - z) / (k * 10))
        SX.append(np.clip(np.degrees(np.arctan(m)) / 25, -1, 1))

    def sx(f):
        T = np.array([f(n) for n in nodes], 'f4'); return sum(p * sum(T[n, t] * SX[t] for t in range(8)) for n, p in bl)
    ex = lambda f: np.array([0] + [f(q) for q in RG], 'f4')[r]
    d0, d1, off = ex(lambda q: q['d0']), ex(lambda q: q['d1']), ex(lambda q: q['off']); core = np.zeros_like(z)
    sa = asp / 45; k0 = sa.astype(int) % 8; fa = sa - np.floor(sa)
    for j in range(max([len(q['p']) for q in RG] + [0])):
        ha = ex(lambda q: len(q['p']) > j) > 0; lo = ex(lambda q: q['p'][j][0] if len(q['p']) > j else 9999)
        T = np.array([[0] * 8] + [q['p'][j][1] if len(q['p']) > j else [0] * 8 for q in RG], 'f4')
        core = np.maximum(core, np.where(ha, (T[r, k0] * (1 - fa) + T[r, (k0 + 1) % 8] * fa) * np.clip((z - lo + 100) / 200, 0, 1), 0))
    b0 = np.maximum(1, d0 - 1); b1 = np.maximum(1, d1 - 1); D0 = b0 + core * (d0 - b0); F1 = np.maximum(D0, b1 + core * (d1 - b1))
    od = np.argsort(-z.ravel(), kind='stable'); out = {}
    for s, d in jobs:
        if d == 0:
            D = D0 + .3 * core * np.clip(sx(lambda n: n['o']), 0, 1)
        else:
            tr = np.array([n[s]['t'][d] for n in nodes], 'f4'); tt = sum(p * tr[n] for n, p in bl)
            D = np.clip(np.maximum(np.interp(field(nodes, bl, z, s, 'q', d) * (1 + .5 * tt * sx(lambda n: n[s]['w'][d])), CX, CY) + off, F1), 1, 4.7)
        dep = np.maximum(0, hs * .99 ** (d + M['hd']) + field(nodes, bl, z, s, 'h', d))
        R = (S * np.clip((dep - 15) / 25, 0, 1) * 4.0 ** (D - 3) * (r > 0)).astype('f4')
        tan = np.tan(np.radians(np.interp(ex(lambda q: q['dg'][s][d]), [2, 3, 4], [28, 26, 23]))).astype('f4')
        out[s, d] = S_['run'](od, z.ravel(), R.ravel(), tan.ravel(), h, w).reshape(h, w)
    return out


def enc(v):
    return np.clip(np.round((np.log2(np.maximum(v, 2 ** -6)) + 6) * 8), 0, 80).astype('u1')


def tile(k):
    j, i = k; y, x = j * N, i * N; reg = S_['reg'][y // 10:y // 10 + 64, x // 10:x // 10 + 64]
    if not reg.any():
        return k, '.', None
    ya, yb, xa, xb = max(0, y - P), min(H, y + N + P), max(0, x - P), min(W, x + N + P)
    o = window(S_['z'][ya:yb, xa:xb].astype('f4') / 5, np.array(S_['lc'][ya:yb, xa:xb]), xa, ya, JOBS)
    if o is None:
        return k, '0', None
    no = np.repeat(np.repeat(reg == 0, 10, 0), 10, 1); res = {}
    for (s, d), v in o.items():
        v = v[y - ya:y - ya + N, x - xa:x - xa + N]
        res[s, d] = enc(v.reshape(160, 4, 160, 4).mean((1, 3)))
        res[s, d] = res[s, d], enc(v.reshape(128, 5, 128, 5).mean((1, 3))).reshape(64, 2, 64, 2).max((1, 3))   # 40 m ; 100 m pour l'itineraire
        if s == 'c':
            c = np.digitize(v, TH); c[no] = 6
            webp(PAL[c], '%s/av/2/%d/%d_%d.webp' % (S_['out'], d, i, j))
    return k, '1', res


def run(rel, out):
    t = time.time()
    M = meteo(rel); init(rel, out); reg, nodes = S_['reg'], M['nodes']
    code = {k: np.zeros((H // 4, W // 4), 'u1') for k in JOBS}; c100 = {k: np.zeros((H // 10, W // 10), 'u1') for k in JOBS}; state = [['.'] * TX for _ in range(TY)]
    ks = [(j, i) for j in range(TY) for i in range(TX)]
    with Pool(4, init, (rel, out)) as p:
        for (j, i), st, r in p.imap_unordered(tile, ks, chunksize=4):
            state[j][i] = st
            if r:
                for q, v in r.items():
                    code[q][j * 160:j * 160 + 160, i * 160:i * 160 + 160] = v[0]
                    c100[q][j * 64:j * 64 + 64, i * 64:i * 64 + 64] = v[1]
    n = sum(s == '1' for r in state for s in r)
    print('%d tuiles calculees en %.0f s' % (n, time.time() - t))
    if n < 300:
        raise RuntimeError('trop peu de tuiles calculees')
    ev = np.kron(reg > 0, np.ones((5, 5), bool))[::2, ::2]          # 100 m -> 40 m
    ev = ev[:H // 4, :W // 4]; T1 = set(); share = {}
    for (s, d), v in code.items():
        x = LUT[v]; c = np.digitize(x, TH); c[~ev] = 6; share['%s%d' % (s, d)] = [round(100 * float((c[ev] == q).mean()), 1) for q in range(6)]
        c0 = np.digitize(x.reshape(H // 16, 4, W // 16, 4).mean((1, 3)), TH); c0[~ev[::4, ::4]] = 6
        webp(PAL[c0], '%s/av/0/%d%s.webp' % (out, d, s))
        c = np.pad(c, ((0, -(H // 4) % 640), (0, -(W // 4) % 640)), constant_values=6)
        for j in range(c.shape[0] // 640):
            for i in range(c.shape[1] // 640):
                q = c[j * 640:j * 640 + 640, i * 640:i * 640 + 640]
                if (q != 6).any():
                    webp(PAL[q], '%s/av/1/%d%s/%d_%d.webp' % (out, d, s, i, j)); T1.add('%d_%d' % (i, j))
    # neige au sol a 200 m, 4 jours empiles, pas de 2 cm ; regions a 100 m
    z20 = np.load(rel + '/z4.npy').reshape(H // 20, 5, W // 20, 5).mean((1, 3))
    xx, yy = np.meshgrid((np.arange(W // 20) + .5) * 20, (np.arange(H // 20) + .5) * 20); bl = blend(xx, yy); hs = S_['hs'][:-1, :-1]
    sn = np.vstack([np.clip(np.round(np.maximum(0, hs * .99 ** (d + M['hd']) + field(nodes, bl, z20, 'c', 'h', d)) / 2), 0, 255) for d in range(4)]).astype('u1')
    webp(np.dstack([sn] * 3), out + '/av/neige.webp'); webp(np.dstack([reg] * 3), out + '/av/regions.webp')
    # itineraire : indice a 100 m par carres de 25,6 km, et donnees du modele, que le telephone refait tourner a 10 m
    for (s, d), v in c100.items():
        v = np.pad(v, ((0, -(H // 10) % 256), (0, -(W // 10) % 256)))
        for j in range(v.shape[0] // 256):
            for i in range(v.shape[1] // 256):
                q = v[j * 256:j * 256 + 256, i * 256:i * 256 + 256]
                if q.any():
                    webp(np.dstack([q] * 3), '%s/av/k/%d%s/%d_%d.webp' % (out, d, s, i, j))
    webp(np.dstack([(S_['hs'] / 2).astype('u1')] * 3), out + '/av/hs.webp')
    for s in SC:
        json.dump(dict(hd=M['hd'], reg=[{k: r[k] for k in ('d0', 'd1', 'p', 'off', 'dg')} for r in M['reg']],
                       nodes=[{s: {k: n[s][k] for k in 'hqwt'}, 'o': n['o']} for n in nodes]), open('%s/av/m_%s.json' % (out, s), 'w'), separators=(',', ':'))
    now = datetime.now(timezone.utc).isoformat(timespec='seconds')
    json.dump(dict(gen=now, day=M['day'], bs=M['bs'], be=M['be'], hv=M['hv'], run=M['run'], e0=E0, n1=N1, tx=TX, ty=TY,
                   reg=[{k: r[k] for k in ('id', 'n', 'd0', 'd1', 'dg', 'pb')} for r in M['reg']], t2=''.join(''.join(r) for r in state), t1=sorted(T1), part=share),
              open(out + '/av/index.json', 'w'), separators=(',', ':'), ensure_ascii=False)
    os.makedirs(out + '/historique', exist_ok=True)
    with gzip.open(out + '/historique/avalanche-%s.json.gz' % now[:16].replace(':', ''), 'wt', encoding='utf-8') as f:
        json.dump(dict(M, hs=base64.b64encode((S_['hs'] / 2).astype('u1').tobytes()).decode()), f, separators=(',', ':'), ensure_ascii=False)
    print('part de surface par classe (%) :', share); print('OK avalanche en %.0f s' % (time.time() - t))


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['relief']:
        relief(a[1])
    elif a[:1] == ['run']:
        run(a[1], a[2])
    else:
        print(__doc__); sys.exit(2)
