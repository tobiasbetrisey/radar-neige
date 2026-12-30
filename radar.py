#!/usr/bin/env python3
"""Radar neige Magic Pass - collecte des donnees dans le cloud (aucune dependance, aucun navigateur).

  python3 -I radar.py collect DOSSIER [--prev SLF_PUBLIE.json] [--only meteosuisse,slf,meteo] [--run AAAAMMJJHHMM]
      Ecrit DOSSIER/meteosuisse.json, radar.json, lieux.json (+ lieux/NN.json), slf.json (+ profils/pNN.webp)
      et meteo.json.
      Une ligne par fichier : "OK ..." = fichier valide, "ECHEC ..." = fichier non ecrit (ne pas le publier).
      Ecrit aussi DOSSIER/publish.json : la liste exacte des fichiers valides a publier.
      --prev : slf.json actuellement publie, pour reprendre les releves manuels du matin.

  python3 -I radar.py unwrap INDEX_PUBLIE.html SOURCE.html
      Retire l'enveloppe ajoutee par le service d'artefacts autour de la page publiee et ecrit la
      source telle qu'elle doit etre repassee a l'outil de publication (page inchangee).

  python3 -I radar.py summary DOSSIER INDEX.html
      Deux lignes de resume a partir de DOSSIER/meteosuisse.json et de la config de la page.

Le radar mesure (fichiers HDF5) est lu avec h5py, installe depuis PyPI s'il manque ; sans lui, la carte garde
la prevision seule. Domaines appeles : data.geo.admin.ch, aws.slf.ch, public-meas-data-v2.slf.ch, snow-maps-sds.slf.ch,
whiterisk.ch, search.ch. Ils doivent etre autorises dans l'acces reseau de l'environnement cloud.
"""
import datetime
import gzip
from array import array
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser

UA = 'Mozilla/5.0 (X11; Linux x86_64) RadarNeigeMagicPass/2 (collecte personnelle, 3 fois par jour)'

# slug search.ch -> [latitude, longitude, altitude bas, altitude haut]
STATIONS = {"anzere":[46.295,7.394,1500,2420],"blatten-belalp":[46.359,7.984,1322,3100],"eischoll":[46.294,7.783,1230,2200],"la-forclaz-espace-dent-blanche":[46.085,7.522,1700,2200],"arolla-espace-dent-blanche":[46.025,7.483,2000,3000],"evolene-espace-dent-blanche":[46.121,7.477,1380,2680],"grimentz-zinal-anniviers":[46.176,7.573,1572,2900],"staldenried-gspon":[46.225,7.902,1154,2250],"lauchernalp-loetschental":[46.402,7.778,1420,3111],"les-marecottes-la-creusaz":[46.111,7.006,1100,2200],"leukerbad":[46.38,7.626,1411,2610],"buerchen-moosalpregion":[46.281,7.818,1480,2500],"ovronnaz":[46.205,7.161,1350,2500],"nax-mont-noble":[46.231,7.43,1300,2640],"rosswald":[46.314,8.026,1800,2600],"saas-almagell":[46.092,7.958,1670,2400],"saas-fee":[46.106,7.928,1800,3600],"st-luc-chandolin":[46.22,7.603,1650,3000],"unterbaech-brandalp-ginals":[46.284,7.801,1221,2400],"vercorin":[46.254,7.534,1330,2370],"visperterminen":[46.259,7.904,1340,2300],"verbier":[46.094,7.234,1500,3330],"nendaz-4-vallees":[46.181,7.292,1350,3330],"thyon-4-vallees":[46.197,7.343,1800,2700],"zermatt-matterhorn":[46.02,7.748,1620,3883],"crans-montana":[46.313,7.486,1500,2927],"portes-du-soleil-champery-les-crosets-champoussin-morgins":[46.177,6.871,1050,2277],"aletsch-arena":[46.392,8.064,1950,2869],"graechen":[46.197,7.842,1619,2868],"champex-lac":[46.029,7.117,1466,2194],"la-fouly":[45.933,7.098,1600,2200],"les-diablerets-glacier-3000":[46.354,7.206,1200,2971],"villars-gryon":[46.299,7.054,1250,2120],"les-mosses-les-mosses-lecherette":[46.397,7.102,1450,1900],"leysin-les-mosses-lecherette":[46.346,7.016,1263,2200],"blonay-les-pleiades":[46.465,6.895,1200,1360],"rochers-de-naye-caux":[46.432,6.925,1000,2042],"st-cergue":[46.447,6.157,1044,1170],"sainte-croix-les-rasses":[46.822,6.501,1200,1583],"la-dole-jura-sur-leman":[46.48,6.057,1228,1678],"charmey.ch":[46.618,7.168,900,1630],"jaun-gastlosen":[46.611,7.275,1050,1570],"la-berra-la-roche":[46.687,7.155,1040,1719],"moleson-s-gruyeres":[46.563,7.036,1100,2002],"les-paccots-la-veveyse":[46.53,6.907,1061,1500],"rathvel-s-chatel-st-denis":[46.529,6.878,1265,1496],"schwarzsee-fr":[46.671,7.29,1050,1750],"les-bugnenets-savagnieres":[47.127,7.006,1030,1460],"neuchatel-le-paquier-cret-du-puy":[47.093,6.982,1000,1260],"val-de-travers-la-robella":[46.886,6.551,800,1450],"tramelan":[47.223,7.1,925,1228],"pres-d-orvin-chasseral":[47.161,7.214,1000,1250],"ferienregion-gstaad":[46.468,7.282,1050,2156],"meiringen-hasliberg":[46.745,8.197,1175,2433],"brienz-axalp":[46.719,8.037,1400,2000],"oey-diemtigen-diemtigtal-wiriehorn":[46.613,7.534,1200,1860],"beatenberg-niederhorn":[46.692,7.786,1200,1950],"bergbahnen-diemtigtal":[46.66,7.579,1200,1870],"kiental-ramslauenen":[46.586,7.724,1000,1500],"jaunpass-boltigen":[46.591,7.338,850,1680],"gurnigel-gantrisch":[46.812,7.48,1340,1590],"adelboden":[46.493,7.559,1353,2362],"lenk-im-simmental":[46.453,7.437,1068,2100],"grindelwald-wengen":[46.623,8.036,1050,2500],"muerren-schilthorn":[46.563,7.896,1650,2970],"klewenalp-stockhuette":[46.966,8.473,1284,1920],"melchsee-frutt":[46.803,8.279,1920,2255],"soerenberg":[46.821,8.034,1166,2350],"marbach-marbachegg-escholzmatt":[46.85,7.896,884,1500],"sattel-hochstuckli":[47.079,8.636,790,1570],"engelberg-titlis":[46.821,8.406,1050,3020],"andermatt-andermatt-oberalp-sedrun":[46.633,8.592,1444,2962],"laax-flims-laax-falera":[46.82,9.264,1050,3018],"davos-klosters-parsenn":[46.808,9.838,1560,2844],"arosa-lenzerheide":[46.784,9.679,1800,2865],"engadin-st.moritz":[46.483,9.833,1822,3057],"jeizinen":[46.328,7.722,1530,2200]}

# ordre d'affichage historique de la page (search.ch)
SEARCH_ORDER = 'anzere blatten-belalp eischoll arolla-espace-dent-blanche evolene-espace-dent-blanche la-forclaz-espace-dent-blanche grimentz-zinal-anniviers staldenried-gspon jeizinen lauchernalp-loetschental les-marecottes-la-creusaz leukerbad buerchen-moosalpregion nax-mont-noble ovronnaz rosswald saas-almagell saas-fee st-luc-chandolin unterbaech-brandalp-ginals vercorin visperterminen verbier nendaz-4-vallees thyon-4-vallees zermatt-matterhorn crans-montana portes-du-soleil-champery-les-crosets-champoussin-morgins aletsch-arena graechen champex-lac la-fouly les-diablerets-glacier-3000 villars-gryon les-mosses-les-mosses-lecherette leysin-les-mosses-lecherette blonay-les-pleiades rochers-de-naye-caux st-cergue sainte-croix-les-rasses la-dole-jura-sur-leman charmey.ch jaun-gastlosen la-berra-la-roche les-paccots-la-veveyse moleson-s-gruyeres rathvel-s-chatel-st-denis schwarzsee-fr les-bugnenets-savagnieres neuchatel-le-paquier-cret-du-puy val-de-travers-la-robella tramelan pres-d-orvin-chasseral ferienregion-gstaad meiringen-hasliberg brienz-axalp beatenberg-niederhorn oey-diemtigen-diemtigtal-wiriehorn bergbahnen-diemtigtal jaunpass-boltigen kiental-ramslauenen gurnigel-gantrisch adelboden lenk-im-simmental grindelwald-wengen muerren-schilthorn klewenalp-stockhuette melchsee-frutt soerenberg marbach-marbachegg-escholzmatt sattel-hochstuckli engelberg-titlis andermatt-andermatt-oberalp-sedrun laax-flims-laax-falera davos-klosters-parsenn arosa-lenzerheide engadin-st.moritz'.split()
SEARCH_FALLBACK_XY = {'arolla-espace-dent-blanche': [603435, 97052], 'zermatt-matterhorn': [623958, 96542],
                      'la-fouly': [573576, 86881], 'champex-lac': [575094, 97547]}


class Blocked(Exception):
    """domaine refuse par le proxy de l'environnement cloud"""


class Failed(Exception):
    """controle ou collecte en echec : le fichier ne doit pas etre publie"""


def fetch(url, tries=3, timeout=120):
    host = url.split('/')[2]
    last = '?'
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={
                'User-Agent': UA, 'Accept-Encoding': 'gzip', 'Accept-Language': 'fr-CH,fr;q=0.9'})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = r.read()
                if (r.headers.get('Content-Encoding') or '').lower() == 'gzip':
                    data = gzip.decompress(data)
                return data
        except urllib.error.HTTPError as e:
            last = 'HTTP %d' % e.code
            if e.code in (401, 403, 404, 407):
                break
        except Exception as e:  # reseau, delai, proxy
            last = str(e)
            if 'Tunnel connection failed' in last:
                raise Blocked('%s est bloque par le reseau de l\'environnement cloud (%s)' % (host, last))
        time.sleep(1.5 * (k + 1))
    raise Failed('%s : %s' % (url.split('?')[0], last))


def fetch_json(url):
    return json.loads(fetch(url).decode('utf-8'))


def jsround(x):
    return math.floor(x + 0.5)


def r1(x):
    if x is None or x != x:
        return None
    v = jsround(x * 10) / 10
    return int(v) if v == int(v) else v


def km(a, b, c, d):
    r = math.pi / 180
    x = (d - b) * r * math.cos((a + c) / 2 * r)
    y = (c - a) * r
    return math.sqrt(x * x + y * y) * 6371


def last_sunday(y, m):
    d = datetime.date(y, m, 31)
    return d - datetime.timedelta(days=(d.weekday() + 1) % 7)


def zurich(dt):
    """UTC -> heure suisse (regle europeenne d'heure d'ete)"""
    a = datetime.datetime.combine(last_sunday(dt.year, 3), datetime.time(1))
    b = datetime.datetime.combine(last_sunday(dt.year, 10), datetime.time(1))
    return dt + datetime.timedelta(hours=2 if a <= dt < b else 1)


def now_iso():
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.') + '000Z'


# ----------------------------------------------------------------------------------------------
# MeteoSuisse : previsions locales (open data, licence CC BY, source : MeteoSuisse)
# ----------------------------------------------------------------------------------------------
MS_ROOT = 'https://data.geo.admin.ch/'
MS_ID = 'ch.meteoschweiz.ogd-local-forecasting'
MS_DAILY = ['rka150p0', 'rreq10p0', 'rreq90p0', 'tre200pn', 'tre200px', 'jp2000d0']
MS_HOURLY = ['rre150h0', 'zprfr0hs', 'sre000h0', 'fu3010h0', 'fu3010h1', 'dkl010h0']
MS_OPTIONAL = ['tre200h0', 'rp0003i0', 'nprolohs', 'npromths', 'nprohihs', 'treq10h0', 'treq90h0', 'jww003i0']  # fiche detaillee, meteogramme
LIEUX_SIZE = 150  # lieux par fichier lieux/NN.json
HIST_BACK = (12, 24)  # calculs precedents compares dans la fiche station (heures avant le calcul courant)
NAN = float('nan')
GRID = {'x0': 5.90, 'y0': 45.78, 'dx': 0.026, 'dy': 0.018, 'nx': 180, 'ny': 118}  # mailles d'environ 2 km
GRID_THR = [0.1, 0.3, 0.6, 1, 2, 4, 7, 10, 20, 40]  # intensite en mm par heure -> niveaux 1..10
LIM_STEP = 4  # limite pluie-neige sur une grille 4 fois plus lache (environ 8 km)
RADAR_ITEMS = MS_ROOT + 'api/stac/v1/collections/ch.meteoschweiz.ogd-radar-precip/items/'
B36 = '0123456789abcdefghijklmnopqrstuvwxyz'


def lv95(lat, lon):
    """WGS84 -> coordonnees suisses LV95 (formules approchees de swisstopo, precision de l'ordre du metre)"""
    p = (lat * 3600 - 169028.66) / 10000
    l = (lon * 3600 - 26782.5) / 10000
    e = 2600072.37 + 211455.93 * l - 10938.51 * l * p - 0.36 * l * p * p - 44.54 * l ** 3
    n = 1200147.07 + 308807.95 * p + 3745.25 * l * l + 76.63 * p * p - 194.56 * l * l * p + 119.79 * p ** 3
    return e, n


def h5_module():
    """h5py (lecture des fichiers radar HDF5), installe depuis PyPI s'il manque"""
    try:
        import h5py
        return h5py
    except ImportError:
        pass
    try:
        subprocess.run([sys.executable, '-m', 'pip', 'install', '--quiet', '--disable-pip-version-check',
                        '--break-system-packages', 'h5py'], capture_output=True, timeout=300)
        import importlib
        importlib.invalidate_caches()
        import h5py
        return h5py
    except Exception:
        return None


def radar_measured(cells, hours=24):
    """cumuls horaires mesures des dernieres heures : produit CombiPrecip de MeteoSuisse (radar ajuste aux
    pluviometres, grille de 1 km, ligne 0 au nord), moyenne de 2 x 2 km par maille.
    Renvoie [(fin de l'heure en heures UTC depuis 1970, [mm ou None par maille])]."""
    h5py = h5_module()
    if h5py is None:
        raise Failed('lecteur HDF5 (h5py) indisponible')
    import io
    import numpy as np
    now = datetime.datetime.now(datetime.timezone.utc)
    files = {}
    for back in (1, 0):
        day = (now - datetime.timedelta(days=back)).strftime('%Y%m%d')
        try:
            item = fetch_json(RADAR_ITEMS + day + '-ch')
        except Failed:
            continue
        for k, a in (item.get('assets') or {}).items():
            m = re.match(r'cpc(\d\d)(\d{3})(\d\d)00\d_00060\.', k)
            if m and a.get('href'):
                t = datetime.datetime(2000 + int(m.group(1)), 1, 1, tzinfo=datetime.timezone.utc) + \
                    datetime.timedelta(days=int(m.group(2)) - 1, hours=int(m.group(3)))
                files[int(t.timestamp() // 3600)] = a['href']
    ends = sorted(files)[-hours:]
    if not ends:
        raise Failed('aucun cumul horaire radar')
    rr, cc = [], []
    for la, lo in cells:
        e, n = lv95(la, lo)
        cc.append(int((e - 2255000) / 1000 - 0.5))
        rr.append(int((1480000 - n) / 1000 - 0.5))
    rr = np.clip(np.array(rr), 0, 638)
    cc = np.clip(np.array(cc), 0, 708)

    def one(h):
        with h5py.File(io.BytesIO(fetch(files[h], tries=2, timeout=60)), 'r') as f:
            d = f['dataset1/data1/data'][()].astype('float64')
        blk = np.stack([d[rr, cc], d[rr + 1, cc], d[rr, cc + 1], d[rr + 1, cc + 1]])
        ok = ~np.isnan(blk)
        cnt = ok.sum(axis=0)
        mean = np.where(cnt > 0, np.where(ok, blk, 0).sum(axis=0) / np.maximum(cnt, 1), np.nan)
        return h, [None if v != v else float(v) for v in mean]

    with ThreadPoolExecutor(6) as ex:
        return list(ex.map(one, ends))


def ms_rows(data, want=None):
    """lignes 'point_id;point_type_id;Date;valeur' -> (cle, date, valeur)"""
    first = True
    for line in data.split(b'\n'):
        if first:
            first = False
            continue
        p = line.split(b';')
        if len(p) < 4:
            continue
        k = p[0] + b';' + p[1]
        if want is not None and k not in want:
            continue
        v = p[3].strip()
        if not v:
            continue
        try:
            yield k, p[2].decode('ascii'), float(v)
        except ValueError:
            continue


def collect_meteosuisse(force_run=None):
    items = fetch_json(MS_ROOT + 'api/stac/v1/collections/' + MS_ID + '/items')
    assets = {}
    for f in items.get('features') or []:
        for k, a in (f.get('assets') or {}).items():
            m = re.search(r'\.(\d{12})\.([a-z0-9]+)\.csv$', k)
            if m:
                assets.setdefault(m.group(1), {})[m.group(2)] = a.get('href')
    need = MS_DAILY + MS_HOURLY
    runs = [r for r in sorted(assets, reverse=True) if all(assets[r].get(p) for p in need)]
    if force_run:
        runs = [r for r in runs if r == force_run]
    if not runs:
        raise Failed('aucun calcul MeteoSuisse complet')
    run = runs[0]
    A = assets[run]

    t0 = fetch(A['rka150p0'])
    has = {k for k, _, _ in ms_rows(t0)}
    pts = []
    meta = fetch(MS_ROOT + MS_ID + '/ogd-local-forecasting_meta_point.csv').decode('iso-8859-1')
    for line in re.split(r'\r?\n', meta)[1:]:
        r = line.split(';')
        if len(r) < 8:
            continue
        try:
            p = {'k': (r[0] + ';' + r[1]).encode('ascii'), 'ty': int(r[1]), 'id': int(r[0]),
                 'z': int(r[3]) if r[3].strip().isdigit() else 0,
                 'n': re.sub(r'\s+', ' ', (r[4] or '').replace('"', '')).strip(),
                 'e': jsround(float(r[-5])), 'la': float(r[-2]), 'lo': float(r[-1])}
        except ValueError:
            continue
        if p['k'] in has and 45 < p['la'] < 48.5 and 5 < p['lo'] < 11 and p['e'] > 0:
            has.discard(p['k'])  # la liste contient quelques lignes en double
            pts.append(p)
    if len(pts) < 3000:
        raise Failed('liste des points MeteoSuisse incomplete (%d)' % len(pts))

    def best(cands, ref):
        b = None
        for d, p in cands:
            s = d + abs(p['e'] - ref) / 100
            if b is None or s < b[0]:
                b = (s, d, p)
        return (b[1], b[2]) if b else None

    sel, want = {}, set()
    for s, (la, lo, b, t) in STATIONS.items():
        c = []
        for p in pts:
            d = km(la, lo, p['la'], p['lo'])
            if d <= 8:
                c.append((d, p))
        pb = best(c, b)
        pt = best([x for x in c if x[0] <= 6 and x[1]['e'] >= b + 300], b + 0.75 * (t - b))
        sel[s] = (pb, pt)
        for x in (pb, pt):
            if x:
                want.add(x[1]['k'])

    dcache = {}

    def dd(ts):
        d = dcache.get(ts)
        if d is None:
            d = dcache[ts] = ts[0:4] + '-' + ts[4:6] + '-' + ts[6:8]
        return d

    # toutes les valeurs sont lues pour tous les points : stations, carte animee et fiches par lieu
    V = {}
    for p in MS_DAILY:
        m = V[p] = {}
        for k, ts, v in ms_rows(t0 if p == 'rka150p0' else fetch(A[p])):
            m.setdefault(k, {})[dd(ts)] = v

    # --- valeurs horaires : un tableau par point, indexe par heure (horodatage = fin de l'intervalle, UTC) ---
    def hidx(ts):
        return int(datetime.datetime(int(ts[0:4]), int(ts[4:6]), int(ts[6:8]), int(ts[8:10]),
                                     tzinfo=datetime.timezone.utc).timestamp() // 3600)

    base, NH = hidx(run) - 30, 270
    tpl = array('f', [NAN] * NH)
    icache = {}
    HV = {}
    for p in MS_HOURLY + [q for q in MS_OPTIONAL if A.get(q)]:
        m = HV[p] = {}
        for k, ts, v in ms_rows(fetch(A[p])):
            i = icache.get(ts)
            if i is None:
                i = icache[ts] = hidx(ts) - base
            if 0 <= i < NH:
                a = m.get(k)
                if a is None:
                    a = m[k] = array('f', tpl)
                a[i] = v
    LD, LH = [], []  # jour et heure suisses du milieu de chaque intervalle horaire
    for i in range(NH):
        lt = zurich(datetime.datetime(1970, 1, 1) + datetime.timedelta(hours=base + i, minutes=-30))
        LD.append(lt.strftime('%Y-%m-%d'))
        LH.append(lt.hour)
    DAYIDX = {}
    for i in range(NH):
        DAYIDX.setdefault(LD[i], []).append(i)

    def hday(p, k, day):  # {indice horaire: valeur} d'un jour suisse
        a = HV[p].get(k)
        return {} if a is None else {i: a[i] for i in DAYIDX.get(day, ()) if a[i] == a[i]}

    scache = {}

    def scaled(k, dparam):
        """precipitations horaires du point k, recalees sur le total journalier MeteoSuisse dparam
        (au-dela de quelques jours les valeurs horaires sont quasi nulles alors que le total du jour ne l'est pas)"""
        if dparam == 'rka150p0':
            hit = scache.get(k)
            if hit is not None:
                return hit
            res = scache[k] = scaled_raw(k, dparam)
            return res
        return scaled_raw(k, dparam)

    def scaled_raw(k, dparam):
        a = HV['rre150h0'].get(k)
        res = [0.0] * NH
        if a is None:
            return res
        dv = V[dparam].get(k) or {}
        for day, idxs in DAYIDX.items():
            have = [i for i in idxs if a[i] == a[i]]
            if not have:
                continue
            s = sum(a[i] for i in have)
            tot = dv.get(day)
            if tot is None:
                if dparam == 'rka150p0':
                    for i in have:
                        res[i] = a[i]
            elif s >= 0.3:
                f = tot / s
                for i in have:
                    res[i] = a[i] * f
            else:
                for i in have:
                    res[i] = tot / len(have)
        return res

    days = sorted({d for k in want for d in (V['rka150p0'].get(k) or {})})

    def fr(alt, z):  # part de neige : limite pluie-neige 300 m sous l'isotherme 0, transition sur 200 m
        return max(0.0, min(1.0, (alt - z + 400) / 200))

    LAPSE = 0.0065  # degre par metre

    def frac(i, alt, zser, tser, talt):
        """part de neige de l'heure i a l'altitude alt : d'apres la temperature de l'air prevue au point (altitude talt),
        ramenee a alt (6,5 degres par km) ; 100 % jusqu'a 0 degre, 50 % a +1, 0 % des +2. Sans temperature : isotherme 0."""
        tc = val(tser, i)
        if tc is not None:
            return max(0.0, min(1.0, (2.0 - (tc - LAPSE * (alt - talt))) / 2.0))
        z = val(zser, i)
        return fr(alt, z) if z is not None else 0.0

    def part(alt, z, p, tser=None, talt=0):
        sw = sf = sl = mf = ml = 0.0
        n = 0
        for ts, zv in z.items():
            f = frac(ts, alt, None, tser, talt) if val(tser, ts) is not None else fr(alt, zv)
            w = p.get(ts) or 0
            sw += w
            sf += w * f
            sl += w * zv
            n += 1
            mf += f
            ml += zv
        if not n:
            return None
        return (sf / sw, sl / sw - 300) if sw >= 0.3 else (mf / n, ml / n - 300)

    def g(p, k, d):
        return (V[p].get(k) or {}).get(d)

    def sn(x, f):
        return None if (x is None or not f) else r1(x * f[0])

    def daytime(p, k, day):  # valeurs horaires entre 7 h et 17 h, heure suisse
        return [(i, v) for i, v in hday(p, k, day).items() if 7 <= LH[i] <= 16]

    # --- decoupages pour la fiche par station : tranches de 3 h (72 h) et demi-journees (jour 6-18 h, nuit 18-6 h) ---
    nowh = int(time.time() // 3600)
    t0h = nowh - nowh % 3  # debut de la tranche de 3 h en cours, UTC
    FR3 = [[t0h + 3 * j + 1 - base + x for x in range(3)] for j in range(24)]
    FR3 = [f for f in FR3 if f[-1] < NH]
    FR1 = [i for i in (nowh + j + 1 - base for j in range(24)) if i < NH]  # heures, a partir de l'heure en cours
    # grille jours x heures (heure suisse) : 9 jours a partir d'aujourd'hui, 24 heures de 0 h a 23 h
    g0 = zurich(datetime.datetime(1970, 1, 1) + datetime.timedelta(hours=nowh)).date()
    G9 = [(g0 + datetime.timedelta(days=j)).isoformat() for j in range(9)]
    gpos = {}
    for i in range(NH):
        gpos.setdefault((LD[i], LH[i]), i)
    GIDX = [gpos.get((day, hh)) for day in G9 for hh in range(24)]
    zref = HV['zprfr0hs'].get(next(iter(want)))
    last = max((i for i in range(NH) if zref is not None and zref[i] == zref[i]), default=-1)
    pk, PER = {}, []
    for i in range(NH):
        if i > last:
            break
        if 6 <= LH[i] < 18:
            key = (LD[i], 'J')
        elif LH[i] >= 18:
            key = (LD[i], 'N')
        else:
            key = ((datetime.date.fromisoformat(LD[i]) - datetime.timedelta(days=1)).isoformat(), 'N')
        pk.setdefault(key, []).append(i)
    nowi = nowh + 1 - base
    for key in sorted(pk, key=lambda x: (x[0], x[1] == 'N')):
        idxs = pk[key]
        if idxs[-1] >= nowi and len(idxs) >= 10:
            PER.append((key[0] + key[1], idxs))
    PER = PER[:18]

    def series(p, k):
        return HV[p].get(k) if p in HV else None

    def val(a, i):
        return a[i] if (a is not None and 0 <= i < NH and a[i] == a[i]) else None

    def station_series(b, t, kb, kt, has_top, eb, et):
        zt, zb = series('zprfr0hs', kt), series('zprfr0hs', kb)
        tst, tsb = series('tre200h0', kt), series('tre200h0', kb)
        pm, p1, p9, pbm = scaled(kt, 'rka150p0'), scaled(kt, 'rreq10p0'), scaled(kt, 'rreq90p0'), scaled(kb, 'rka150p0')
        tt = series('tre200h0', kt) if has_top else None
        cl = [series(c, kt) for c in ('nprolohs', 'npromths', 'nprohihs')]
        pr, wi, gu, wd, su = (series(x, kt) for x in ('rp0003i0', 'fu3010h0', 'fu3010h1', 'dkl010h0', 'sre000h0'))

        def agg(idxs, full):
            sn_ = s1 = s9 = sb = pp = wz = wsum = zn = zsum = 0.0
            temps, winds, gusts, probs, clouds, sun, sx, sy = [], [], [], [], [], 0.0, 0.0, 0.0
            for i in idxs:
                z = val(zt, i)
                f = frac(i, t, zt, tst, et)
                sn_ += pm[i] * f
                s1 += p1[i] * f
                s9 += p9[i] * f
                sb += pbm[i] * frac(i, b, zb, tsb, eb)
                pp += pm[i]
                if z is not None:
                    wz += pm[i] * z
                    wsum += pm[i]
                    zsum += z
                    zn += 1
                    temps.append(val(tt, i) if val(tt, i) is not None else (z - t) * 0.0065)
                w, gg, dr = val(wi, i), val(gu, i), val(wd, i)
                if w is not None:
                    winds.append(w)
                    if dr is not None:
                        sx += w * math.sin(math.radians(dr))
                        sy += w * math.cos(math.radians(dr))
                if gg is not None:
                    gusts.append(gg)
                if val(pr, i) is not None:
                    probs.append(val(pr, i))
                cs = [val(c, i) for c in cl]
                if any(c is not None for c in cs):
                    clear = 1.0
                    for c in cs:
                        clear *= 1 - max(0.0, min(1.0, c or 0.0))
                    clouds.append(1 - clear)
                sun += val(su, i) or 0.0
            lim = (wz / wsum - 300) if wsum >= 0.1 else ((zsum / zn - 300) if zn else None)
            wdir = int(jsround(math.degrees(math.atan2(sx, sy)) % 360 / 10) * 10) % 360 if abs(sx) + abs(sy) > 0.5 else None
            ri = lambda v: None if v is None else int(jsround(v))
            common = [r1(pp), ri(max(probs)) if probs else None, ri(lim / 50) * 50 if lim is not None else None]
            if not full:  # tranche de 3 h
                return [r1(sn_)] + common + [r1(sum(temps) / len(temps)) if temps else None,
                                             ri(sum(winds) / len(winds)) if winds else None, ri(max(gusts)) if gusts else None,
                                             ri(100 * max(clouds)) if clouds else None, ri(sun),
                                             r1(sum(p1[i] for i in idxs)), r1(sum(p9[i] for i in idxs))]
            return [r1(sn_), r1(s1), r1(s9), r1(sb)] + common + [
                r1(min(temps)) if temps else None, r1(max(temps)) if temps else None,
                ri(sum(winds) / len(winds)) if winds else None, ri(max(gusts)) if gusts else None, wdir,
                ri(100 * sum(clouds) / len(clouds)) if clouds else None, r1(sun / 60),
                r1(sum(p1[i] for i in idxs)), r1(sum(p9[i] for i in idxs))]  # precipitations q10 et q90

        def hour1(i):  # heure : [precipitations mm, neige haut cm, q10, q90]
            return [r1(pm[i]), r1(pm[i] * frac(i, t, zt, tst, et)), r1(p1[i]), r1(p9[i])]

        # grille 9 jours x 24 h : precipitations en dixiemes de mm et part de neige en haut en dixiemes (null : pas de valeur)
        raw = HV['rre150h0'].get(kt)
        g, gf = [], []
        for i in GIDX:
            if i is None or raw is None or raw[i] != raw[i]:
                g.append(None)
                gf.append(None)
                continue
            v = int(jsround(pm[i] * 10))
            g.append(v)
            gf.append(0 if not v else int(jsround(10 * frac(i, t, zt, tst, et))))  # part de neige utile seulement s'il tombe quelque chose
        # meteogramme sur la meme grille : temperature a l'altitude t et fourchette (dixiemes de degre), precipitations
        # q10 et q90 (dixiemes de mm), soleil (min), vent et rafales (km/h), direction (dizaines de degres), pictogramme 3 h
        dz = LAPSE * (t - et)
        tq1, tq9, sy = series('treq10h0', kt), series('treq90h0', kt), series('jww003i0', kt)
        m = {k_: [] for k_ in ('t', 'tl', 'th', 'q1', 'q9', 's', 'w', 'gu', 'dd', 'y', 'p')}

        def tenth(a, i, off=0.0):
            v = val(a, i)
            return None if v is None else int(jsround((v - off) * 10))

        for i in GIDX:
            ok = i is not None and raw is not None and raw[i] == raw[i]
            m['t'].append(tenth(tst, i, dz) if ok else None)
            m['tl'].append(tenth(tq1, i, dz) if ok else None)
            m['th'].append(tenth(tq9, i, dz) if ok else None)
            m['q1'].append(int(jsround(p1[i] * 10)) if ok else None)
            m['q9'].append(int(jsround(p9[i] * 10)) if ok else None)
            for k_, a in (('s', su), ('w', wi), ('gu', gu)):
                v = val(a, i) if ok else None
                m[k_].append(None if v is None else int(jsround(v)))
            v = val(wd, i) if ok else None
            m['dd'].append(None if v is None else int(jsround(v / 10)) % 36)
            yv = None
            if ok and sy is not None:
                for j in range(i, min(i + 3, NH)):
                    if sy[j] == sy[j]:
                        yv = int(sy[j])
                        break
            m['y'].append(yv)
            v = next((x for x in (val(pr, j) for j in range(i, min(i + 3, NH))) if x is not None), None) if ok else None
            m['p'].append(None if v is None else int(jsround(v)))  # probabilite de precipitations sur 3 h, %
        return [agg(idxs, True) for _, idxs in PER], [agg(idxs, False) for idxs in FR3], [hour1(i) for i in FR1], [g, gf, m]

    def daily_rows(b, t, kb, kt, has_top, eb, et):
        d = []
        for day in days:
            zb = hday('zprfr0hs', kb, day)
            zs = list(zb.values())
            ft = part(t, hday('zprfr0hs', kt, day), hday('rre150h0', kt, day), HV['tre200h0'].get(kt), et)
            fb = part(b, zb, hday('rre150h0', kb, day), HV['tre200h0'].get(kb), eb)
            rr = g('rka150p0', kb, day)
            sun = sum(hday('sre000h0', kt, day).values())
            wv = daytime('fu3010h0', kt, day)
            gv = daytime('fu3010h1', kt, day)
            dirs = dict(daytime('dkl010h0', kt, day))
            wdir = None
            if wv:
                sx = sum(v * math.sin(math.radians(dirs[ts])) for ts, v in wv if ts in dirs)
                sy = sum(v * math.cos(math.radians(dirs[ts])) for ts, v in wv if ts in dirs)
                if abs(sx) + abs(sy) > 0.5:
                    wdir = int(jsround(math.degrees(math.atan2(sx, sy)) % 360 / 10) * 10) % 360
            sym = g('jp2000d0', kb, day)
            symt = g('jp2000d0', kt, day)
            d.append([
                r1(g('tre200pn', kb, day)), r1(g('tre200px', kb, day)), None if sym is None else int(sym),
                r1(rr), r1(g('rreq90p0', kb, day)),
                int(jsround(min(zs) / 10) * 10) if zs else None, int(jsround(max(zs) / 10) * 10) if zs else None,
                int(jsround(ft[1] / 50) * 50) if ft else None,
                sn(g('rka150p0', kt, day), ft), sn(g('rreq10p0', kt, day), ft), sn(g('rreq90p0', kt, day), ft),
                sn(rr, fb),
                # --- champs ajoutes pour la vue freeride (point de montagne s'il existe) ---
                r1(g('tre200pn', kt, day)) if has_top else None, r1(g('tre200px', kt, day)) if has_top else None,
                None if symt is None else int(symt),
                r1(sun / 60),
                int(jsround(sum(v for _, v in wv) / len(wv))) if wv else None,
                int(jsround(max(v for _, v in gv))) if gv else None,
                wdir])
        return d

    out, ok = {}, 0
    for s, (la, lo, b, t) in STATIONS.items():
        pb, pt = sel[s]
        if not pb:
            out[s] = {'err': 'nopoint'}
            continue
        kb, kt = pb[1]['k'], (pt or pb)[1]['k']
        eb, et = pb[1]['e'], (pt or pb)[1]['e']
        d = daily_rows(b, t, kb, kt, bool(pt), eb, et)
        per, h3, h1, gg = station_series(b, t, kb, kt, bool(pt), eb, et)
        out[s] = {'a': [b, t], 'b': [pb[1]['n'], pb[1]['e'], r1(pb[0]), pb[1]['ty']],
                  't': [pt[1]['n'], pt[1]['e'], r1(pt[0]), pt[1]['ty']] if pt else None, 'd': d, 'p': per, 'h': h3, 'u': h1,
                  'g': gg[0], 'gf': gg[1], 'm': gg[2]}
        if any(x[0] is not None and x[8] is not None for x in d):
            ok += 1

    # --- calculs precedents (environ 12 h et 24 h plus tot), stations seulement : precipitations et neige en haut
    #     par demi-journee, pour suivre l'evolution de la prevision d'un calcul a l'autre. Un echec n'empeche rien. ---
    hist_runs = []
    try:
        rt = datetime.datetime.strptime(run, '%Y%m%d%H%M')
        tops = {s: (sel[s][1] or sel[s][0])[1]['k'] for s in STATIONS if sel[s][0]}
        tk = set(tops.values())

        def rescale(a, dv):
            res = [0.0] * NH
            if a is None:
                return res
            for day, idxs in DAYIDX.items():
                have = [i for i in idxs if a[i] == a[i]]
                if not have:
                    continue
                s_, tot = sum(a[i] for i in have), dv.get(day)
                for i in have:
                    res[i] = a[i] if tot is None else (a[i] * tot / s_ if s_ >= 0.3 else tot / len(have))
            return res

        for back in HIST_BACK:
            target = (rt - datetime.timedelta(hours=back)).strftime('%Y%m%d%H%M')
            r0 = next((r for r in runs if r <= target), None)
            if r0 is None or r0 in hist_runs or \
                    (rt - datetime.datetime.strptime(r0, '%Y%m%d%H%M')).total_seconds() > (back + 3) * 3600:
                continue
            B = assets[r0]
            dv = {}
            for k, ts, v in ms_rows(fetch(B['rka150p0']), tk):
                dv.setdefault(k, {})[dd(ts)] = v
            hp, hz = {}, {}
            for par, m in (('rre150h0', hp), ('zprfr0hs', hz)):
                for k, ts, v in ms_rows(fetch(B[par]), tk):
                    i = hidx(ts) - base
                    if 0 <= i < NH:
                        a = m.get(k)
                        if a is None:
                            a = m[k] = array('f', tpl)
                        a[i] = v
            for s, k in tops.items():
                a, z, t = hp.get(k), hz.get(k), STATIONS[s][3]
                pm, row = rescale(a, dv.get(k) or {}), []
                for _, idxs in PER:
                    ok_ = [i for i in idxs if a is not None and z is not None and a[i] == a[i] and z[i] == z[i]]
                    if len(ok_) * 2 < len(idxs):
                        row.append(None)
                        continue
                    row.append([r1(sum(pm[i] for i in ok_)), r1(sum(pm[i] * fr(t, z[i]) for i in ok_))])
                out[s].setdefault('x', []).append(row)
            hist_runs.append(r0)
    except Exception as e:
        print('ATTENTION calculs precedents non produits : %s: %s' % (type(e).__name__, e), flush=True)
        hist_runs = []
        for s in out:
            out[s].pop('x', None)

    iso = lambda h: (datetime.datetime(1970, 1, 1) + datetime.timedelta(hours=h)).strftime('%Y-%m-%dT%H:%M:%SZ')
    ms = {'gen': now_iso(), 'src': 'MeteoSwiss', 'run': run, 'days': days, 'per': [k for k, _ in PER],
          'h0': iso(t0h), 'u0': iso(nowh), 'g0': G9[0], 'hist': hist_runs, 'resorts': out}

    # --- fiches par lieu : les memes series que pour une station, pour chaque point de prevision MeteoSuisse
    #     (stations de mesure, centres de codes postaux, sommets et cabanes), a l'altitude du point ---
    lieux = None
    try:
        zall, pall = HV['zprfr0hs'], HV['rre150h0']
        ordered = sorted((p for p in pts if p['k'] in zall and p['k'] in pall), key=lambda p: (p['ty'], p['id']))
        rows = []
        for p in ordered:
            e, k = p['e'], p['k']
            per, h3, h1, gg = station_series(e, e, k, k, True, e, e)
            rows.append({'d': daily_rows(e, e, k, k, True, e, e), 'p': per, 'h': h3, 'u': h1, 'g': gg[0], 'gf': gg[1], 'm': gg[2]})
        head = {'gen': ms['gen'], 'run': run, 'days': days, 'per': ms['per'], 'h0': ms['h0'], 'u0': ms['u0'], 'g0': ms['g0']}
        index = dict(head, size=LIEUX_SIZE, n=len(ordered),
                     id=[p['id'] for p in ordered], ty=[p['ty'] for p in ordered], nm=[p['n'] for p in ordered],
                     z=[p['z'] for p in ordered], e=[p['e'] for p in ordered],
                     la=[round(p['la'], 4) for p in ordered], lo=[round(p['lo'], 4) for p in ordered])
        mets = [r.pop('m') for r in rows]
        chunks = [dict(head, i0=i0, k=['%d-%d' % (p['ty'], p['id']) for p in ordered[i0:i0 + LIEUX_SIZE]],
                       pts=rows[i0:i0 + LIEUX_SIZE], m=mets[i0:i0 + LIEUX_SIZE]) for i0 in range(0, len(ordered), LIEUX_SIZE)]
        lieux = {'index': index, 'chunks': chunks}
    except Exception as e:  # les fiches par lieu sont un plus : leur echec ne bloque pas les stations
        lieux = {'err': '%s: %s' % (type(e).__name__, e)}

    # --- carte des precipitations : 24 h mesurees par le radar, puis prevision heure par heure (48 h) et par 3 h
    #     (jusqu'a 72 h), sur une grille de 2 km ; limite pluie-neige d'apres l'isotherme 0 degre des previsions ---
    radar = None
    try:
        G = GRID
        nx, ny, ls = G['nx'], G['ny'], LIM_STEP
        y1g = G['y0'] + ny * G['dy']
        cells = [(y1g - (iy + 0.5) * G['dy'], G['x0'] + (ix + 0.5) * G['dx']) for iy in range(ny) for ix in range(nx)]
        lnx, lny = (nx + ls - 1) // ls, (ny + ls - 1) // ls
        lcells = [(y1g - (iy + 0.5) * ls * G['dy'], G['x0'] + (ix + 0.5) * ls * G['dx']) for iy in range(lny) for ix in range(lnx)]
        zall, pall = HV['zprfr0hs'], HV['rre150h0']
        usable = [p for p in pts if p['k'] in zall and p['k'] in pall]
        bx, by = 0.1, 0.07  # casiers d'environ 7,5 km pour trouver les voisins
        buckets = {}
        for n_, p in enumerate(usable):
            buckets.setdefault((int(p['lo'] / bx), int(p['la'] / by)), []).append(n_)

        def neighbours(la, lo, rmax, k, ring):
            near = []
            cx, cy = int(lo / bx), int(la / by)
            for ax in range(cx - ring, cx + ring + 1):
                for ay in range(cy - ring, cy + ring + 1):
                    for n_ in buckets.get((ax, ay), ()):
                        dkm = km(la, lo, usable[n_]['la'], usable[n_]['lo'])
                        if dkm <= rmax:
                            near.append((dkm, n_))
            near.sort()
            return near[:k]

        def weights(nb):
            w = [(1 / max(0.5, dkm) ** 2, n_) for dkm, n_ in nb]
            sw = sum(x for x, _ in w)
            return [(x / sw, n_) for x, n_ in w]

        fw = []  # prevision : points a moins de 7,5 km, le plus proche a moins de 5 km
        for la, lo in cells:
            nb = neighbours(la, lo, 7.5, 6, 1)
            fw.append(weights(nb) if nb and nb[0][0] <= 5 else None)
        lw = []  # limite pluie-neige : points les plus proches jusqu'a 50 km
        for la, lo in lcells:
            nb = neighbours(la, lo, 50, 6, 7)
            lw.append(weights(nb) if nb else None)

        nowh = int(time.time() // 3600)
        meas = []
        try:
            meas = radar_measured(cells)
        except Blocked:
            raise
        except Exception as e:  # sans radar mesure, la carte garde la prevision
            print('ATTENTION radar mesure indisponible : %s: %s' % (type(e).__name__, e), flush=True)
        tr = meas[-1][0] if meas else nowh
        spans = [(h - 1, 1) for h, _ in meas] + [(tr + j, 1) for j in range(48)] + [(tr + 48 + 3 * j, 3) for j in range(8)]
        spans = [(st_, du) for st_, du in spans if st_ + du + 1 - base < NH]

        zr = {}  # isotherme 0 par point : premier et dernier indice disponibles (repli pour les heures passees)
        for n_, p in enumerate(usable):
            a = zall[p['k']]
            ok_ = [i for i in range(NH) if a[i] == a[i]]
            zr[n_] = (ok_[0], ok_[-1]) if ok_ else None

        def zat(n_, i):
            a, r = zall[usable[n_]['k']], zr[n_]
            if r is None:
                return None
            i = min(max(i, r[0]), r[1])
            v = a[i]
            if v != v:
                for d in range(1, 6):
                    for j in (i - d, i + d):
                        if r[0] <= j <= r[1] and a[j] == a[j]:
                            return a[j]
                return None
            return v

        def rle(levels):
            out, i = [], 0
            while i < len(levels):
                if levels[i] == '0':
                    j = i
                    while j < len(levels) and levels[j] == '0':
                        j += 1
                    if j - i >= 4:
                        out.append('~' + B36[(j - i) // 1296] + B36[(j - i) // 36 % 36] + B36[(j - i) % 36])
                    else:
                        out.append('0' * (j - i))
                    i = j
                else:
                    out.append(levels[i])
                    i += 1
            return ''.join(out)

        mvals = dict(meas)
        frames, nm = [], 0
        for start, du in spans:
            hidxs = [start + 1 + x - base for x in range(du)]  # valeurs horaires datees de la fin de l'heure
            if du == 1 and start + 1 in mvals:
                vals = mvals[start + 1]
                nm += 1
            else:
                pv = [sum(scaled(p['k'], 'rka150p0')[i] for i in hidxs) / du for p in usable]
                vals = [None if w is None else sum(x * pv[n_] for x, n_ in w) for w in fw]
            lev = ''.join('0' if v is None else B36[sum(1 for th in GRID_THR if v >= th)] for v in vals)
            zp = []
            for n_ in range(len(usable)):
                zz = [zat(n_, i) for i in hidxs]
                zz = [z for z in zz if z is not None]
                zp.append(sum(zz) / len(zz) if zz else None)
            gm = [z for z in zp if z is not None]
            gm = sum(gm) / len(gm) if gm else 1500
            lim = []
            for w in lw:
                ws = [(x, zp[n_]) for x, n_ in (w or []) if zp[n_] is not None]
                z = sum(x * zz for x, zz in ws) / sum(x for x, _ in ws) if ws else gm
                lim.append(B36[max(0, min(35, int(jsround((z - 300) / 100))))])
            frames.append([rle(lev), ''.join(lim)])
        iso = lambda h: (datetime.datetime(1970, 1, 1) + datetime.timedelta(hours=h)).strftime('%Y-%m-%dT%H:%M:%SZ')
        radar = dict(G, v=2, gen=ms['gen'], run=run, thr=GRID_THR, ls=ls, lnx=lnx, lny=lny, nm=nm,
                     t=[iso(a) for a, _ in spans], d=[b for _, b in spans], f=frames,
                     src='MeteoSuisse : CombiPrecip (radar ajuste aux pluviometres) et previsions locales')
    except Exception as e:  # la carte est un plus : son echec ne bloque pas les previsions
        print('ATTENTION carte des precipitations non produite : %s: %s' % (type(e).__name__, e), flush=True)
    return ms, radar, lieux


# ----------------------------------------------------------------------------------------------
# SLF / White Risk : bulletin d'avalanches, mesures, profils, avalanches
# ----------------------------------------------------------------------------------------------
TEST_RE = re.compile(r'^\s*\d+:\s*((?:RB|ECT|CT|PST|DT|ST)[A-Z]*\d*(?:@\s*\d+(?:\.\d+)?\s*cm)?)')


def pdf_text(data):
    """texte d'un PDF (pdftotext, sinon pypdf) ; chaine vide si aucun outil n'est disponible"""
    try:
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as f:
            f.write(data)
            name = f.name
        try:
            r = subprocess.run(['pdftotext', '-layout', name, '-'], capture_output=True, timeout=60)
            if r.returncode == 0 and r.stdout:
                return r.stdout.decode('utf-8', 'replace')
        finally:
            os.remove(name)
    except Exception:
        pass
    try:
        import io
        import pypdf
        return '\n'.join((pg.extract_text() or '') for pg in pypdf.PdfReader(io.BytesIO(data)).pages)
    except Exception:
        return ''


def parse_profile(txt):
    """champs utiles de la fiche de profil SLF : lieu, altitude, exposition, pente, hauteur de neige, tests, remarques"""
    o = {}
    def grab(key, pat, conv=str):
        m = re.search(pat, txt)
        if m and m.group(1).strip():
            try:
                o[key] = conv(m.group(1).strip())
            except ValueError:
                pass
    num = lambda v: (int(float(v)) if float(v) == int(float(v)) else float(v))
    grab('lieu', r'Lieu:[ \t]*(.*?)(?:[ \t]{2,}|\n)')
    grab('alt', r'Altitude:[ \t]*(\d+)[ \t]*m', int)
    grab('expo', r'Exposition:[ \t]*([A-Z]{1,3})[ \t]*/')
    grab('incl', r'Inclinaison:[ \t]*(\d+)', int)
    grab('hs', r'Hauteur de neige:[ \t]*([\d.]+)[ \t]*cm', num)
    grab('ta', r"Temp[ée]rature de l'air:[ \t]*(-?[\d.]+)", num)
    tests, rem, body = [], [], False
    for line in txt.split('\n'):
        if 'sistance au battage [N]' in line:
            body = True
            continue
        if not body:
            continue
        m = TEST_RE.match(line)
        if m:
            tests.append(re.sub(r'\s+', '', m.group(1)))
            continue
        t = re.sub(r'[ \t]{2,}\d{1,3}$', '', line.rstrip()).strip()  # graduation de l'axe en fin de ligne
        if len(t) >= 12 and len(re.findall(r'[A-Za-zÀ-ÿ]{3,}', t)) >= 3 and not re.search(r'\d{2,}[ \t]+\d{2,}[ \t]+\d{2,}', t) \
                and not re.match(r'^(Hauteur de neige|Temp[ée]rature de la neige|R[ée]sistance)', t):
            rem.append(re.sub(r'\s+', ' ', t))
    if tests:
        o['tests'] = tests[:6]
    if rem:
        o['rem'] = ' '.join(rem)[:700]
    return o


def collect_slf(folder=None):
    def strip(h):
        return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', h or '')).strip()

    texts = []

    def ti(s):
        s = strip(s)
        if not s:
            return -1
        if s not in texts:
            texts.append(s)
        return texts.index(s)

    def ch(o):
        return ((o or {}).get('customData') or {}).get('CH') or {}

    def num0(v):  # equivalent de +v||null
        try:
            v = float(v)
        except (TypeError, ValueError):
            return None
        if v != v or v == 0:
            return None
        return int(v) if v == int(v) else v

    B = fetch_json('https://aws.slf.ch/api/bulletin/caaml/v5/fr/geojson')
    regions, valid, nxt = {}, None, None
    for f in B.get('features') or []:
        p = f.get('properties') or {}
        r = (p.get('regions') or [{}])[0] or {}
        rid = r.get('regionID') or f.get('id')
        if not rid:
            continue
        o = {'n': r.get('name') or ''}
        if p.get('bulletinID'):
            valid = valid or p.get('validTime')
            nxt = nxt or p.get('nextUpdate')
            dr = (p.get('dangerRatings') or [{}])[0] or {}
            if dr.get('mainValue') is not None:
                o['d'] = dr.get('mainValue')
            if ch(dr).get('subdivision') is not None:
                o['sub'] = ch(dr).get('subdivision')
            o['p'] = [{'t': a.get('problemType'), 'lo': num0((a.get('elevation') or {}).get('lowerBound')),
                       'hi': num0((a.get('elevation') or {}).get('upperBound')), 'a': a.get('aspects') or [],
                       'c': ti(a.get('comment')), 'z': ti(ch(a).get('coreZoneText'))}
                      for a in (p.get('avalancheProblems') or [])]
            ws = []
            for w in ch(p).get('weather') or []:
                tsr = w.get('timeSeries') or {}
                sl = [x.get('elevationM') for x in (tsr.get('snowfallLimit') or []) if x.get('elevationM') is not None]
                tt = [x.get('valueC') for x in (tsr.get('temperatures') or []) if x.get('valueC') is not None]
                wd = w.get('wind')
                ws.append({'s': (w.get('period') or {}).get('start'), 'e': (w.get('period') or {}).get('end'),
                           'ns': [[n.get('elevationM'), n.get('snowCm'), n.get('precipitationType') or '']
                                  for n in (w.get('newSnow') or [])],
                           'wind': [wd.get('speedKmh'), wd.get('direction')] if wd else None,
                           'sl': [min(sl), max(sl)] if sl else None, 't': [min(tt), max(tt)] if tt else None})
            o['w'] = ws
            o['ev'] = [[x.get('date'), (x.get('dangerRating') or {}).get('mainValue'),
                        ch(x.get('dangerRating')).get('subdivision')]
                       for x in (ch(p).get('dangerRatingEvolution') or [])]
            o['sp'] = ti((p.get('snowpackStructure') or {}).get('comment'))
            o['td'] = [i for i in (ti(t.get('comment')) for t in (p.get('tendency') or [])) if i >= 0]
        regions[rid] = o

    P = ['HEIGHT_NEW_SNOW_1D', 'HEIGHT_NEW_SNOW_3D', 'HEIGHT_NEW_SNOW_7D', 'SNOW_HEIGHT', 'TEMPERATURE_AIR']
    K = ['hn1', 'hn3', 'hn7', 'hs', 'ta']
    st = {}
    for i, par in enumerate(P):
        j = fetch_json('https://public-meas-data-v2.slf.ch/public/station-data/timepoint/' + par + '/current/geojson')
        for f in j.get('features') or []:
            p = f.get('properties') or {}
            if p.get('value') is None:
                continue
            c = '%s:%s' % (p.get('network'), p.get('code'))
            co = (f.get('geometry') or {}).get('coordinates') or [None, None]
            s = st.get(c)
            if s is None:
                s = st[c] = {'c': p.get('code'), 'net': p.get('network'), 'l': p.get('label'), 'e': p.get('elevation'),
                             'lat': round(float(co[1]), 4), 'lon': round(float(co[0]), 4)}
            s[K[i]] = r1(float(p['value']))
            if i < 4 and p.get('timestamp') and (not s.get('t') or p['timestamp'] > s['t']):
                s['t'] = p['timestamp']
    stations = [s for s in st.values() if s.get('hs') is not None or s.get('hn1') is not None or s.get('hn3') is not None]

    profiles, avalanches = [], []
    try:
        j = fetch_json('https://snow-maps-sds.slf.ch/public/sds/map/SDS7D/v2/current/geojson')
        for f in j.get('features') or []:
            p, co = f.get('properties') or {}, (f.get('geometry') or {}).get('coordinates') or [None, None]
            profiles.append({'id': p.get('id'), 'd': p.get('obsDate'), 'type': p.get('type'), 'st': p.get('stabilityLevel'),
                             'lat': round(float(co[1]), 4), 'lon': round(float(co[0]), 4)})
    except Blocked:
        raise
    except Exception:
        profiles = []
    try:
        j = fetch_json('https://whiterisk.ch/api/current-avalanches')
        for f in j.get('features') or []:
            p, co = f.get('properties') or {}, (f.get('geometry') or {}).get('coordinates') or []
            avalanches.append({'d': p.get('triggerDateTime'), 'size': p.get('avalancheSize'), 'type': p.get('avalancheType'),
                               'trig': p.get('triggerType'), 'moist': p.get('avalancheMoisture'),
                               'asp': p.get('startZoneAspect'), 'el': p.get('startZoneElevation'),
                               'lat': round(float(co[1]), 4) if len(co) > 1 and co[1] is not None else None,
                               'lon': round(float(co[0]), 4) if len(co) > 0 and co[0] is not None else None})
    except Blocked:
        raise
    except Exception:
        avalanches = []
    # fiches des profils proches des stations : image (webp) + texte du PDF. Emplacements fixes profils/pNN.webp.
    images = []
    if folder and profiles:
        chosen = {}
        for la, lo, _, _ in STATIONS.values():
            near = sorted((km(la, lo, p['lat'], p['lon']), i) for i, p in enumerate(profiles))
            for dkm, i in near[:3]:
                if dkm <= 30:
                    chosen[i] = 1
        order = sorted(chosen, key=lambda i: profiles[i].get('d') or '', reverse=True)[:40]
        os.makedirs(os.path.join(folder, 'profils'), exist_ok=True)
        root = 'https://snow-maps-sds.slf.ch/public/sds/profile/v2/'
        def sheet(job):
            n, i = job
            p = profiles[i]
            if not re.fullmatch(r'[0-9a-fA-F-]{8,64}', p.get('id') or ''):
                return None
            try:
                img = fetch(root + p['id'] + '/fr/webp', tries=2, timeout=60)
                if img[:4] != b'RIFF' or len(img) < 2000:
                    return None
                info = {}
                try:
                    info = parse_profile(pdf_text(fetch(root + p['id'] + '/fr/pdf', tries=2, timeout=60)))
                except Blocked:
                    raise
                except Exception:
                    pass
                return i, 'profils/p%02d.webp' % n, img, info
            except Blocked:
                raise
            except Exception:
                return None

        with ThreadPoolExecutor(max_workers=4) as ex:
            for res in ex.map(sheet, list(enumerate(order, 1))):
                if not res:
                    continue
                i, name, img, info = res
                with open(os.path.join(folder, name), 'wb') as f:
                    f.write(img)
                profiles[i].update(info)
                profiles[i]['img'] = name
                images.append(name)
    return {'gen': now_iso(), 'src': 'whiterisk.ch / SLF',
            'bulletin': {'valid': valid, 'next': nxt, 'regions': regions, 'texts': texts},
            'stations': stations, 'profiles': profiles, 'avalanches': avalanches, 'images': images}


def merge_prev(d, prev_path):
    """Le SLF ne renvoie que les stations mesurees dans les dernieres heures : les releves manuels du
    matin disparaissent des collectes suivantes. On les reprend du slf.json precedent (moins de 26 h)."""
    try:
        prev = json.load(open(prev_path, encoding='utf-8'))
    except (OSError, ValueError):
        return 0
    have = {(s.get('net'), s.get('c')) for s in d.get('stations') or []}
    try:
        lim = (datetime.datetime.strptime((d.get('gen') or '')[:19], '%Y-%m-%dT%H:%M:%S')
               - datetime.timedelta(hours=26)).strftime('%Y-%m-%dT%H:%M:%S')
    except ValueError:
        return 0
    kept = 0
    for s in prev.get('stations') or []:
        if (s.get('net'), s.get('c')) in have or (s.get('t') or '')[:19] < lim:
            continue
        s = dict(s)
        s['old'] = 1
        d['stations'].append(s)
        kept += 1
    return kept


# ----------------------------------------------------------------------------------------------
# search.ch : bulletins d'enneigement des exploitants
# ----------------------------------------------------------------------------------------------
class SnowPage(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.in_body = False
        self.text = []
        self.h1 = None
        self._h1 = None
        self.rows = []
        self._table = 0
        self._row = None
        self._cell = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ('script', 'style'):
            self.skip += 1
        elif tag == 'body':
            self.in_body = True
        elif tag == 'h1' and self.h1 is None:
            self._h1 = []
        elif tag == 'table':
            if self._table:
                self._table += 1
            elif 'snow-resort-overview' in (a.get('class') or '').split():
                self._table = 1
        elif self._table and tag == 'tr':
            self._row = []
        elif self._table and tag in ('td', 'th') and self._row is not None:
            self._cell = []

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.skip = max(0, self.skip - 1)
        elif tag == 'h1' and self._h1 is not None:
            self.h1 = re.sub(r'\s+', ' ', ''.join(self._h1)).strip()
            self._h1 = None
        elif tag == 'table' and self._table:
            self._table -= 1
        elif tag in ('td', 'th') and self._cell is not None and self._row is not None:
            self._row.append(re.sub(r'\s+', ' ', ''.join(self._cell)).strip())
            self._cell = None
        elif tag == 'tr' and self._row is not None:
            self.rows.append(self._row)
            self._row = None

    def handle_data(self, data):
        if self.skip:
            return
        if self.in_body:
            self.text.append(data)
        if self._h1 is not None:
            self._h1.append(data)
        if self._cell is not None:
            self._cell.append(data)


def snow_num(s):
    m = re.search(r'-?\d+(\.\d+)?', re.sub(r"['’\s]", '', s or ''))
    if not m:
        return None
    v = float(m.group(0))
    return int(v) if v == int(v) else v


def search_one(s):
    o = {'s': s}
    try:
        t = fetch('https://search.ch/meteo/snow/' + s, timeout=60).decode('utf-8', 'replace')
        pg = SnowPage()
        pg.feed(t)
        if pg.h1:
            o['n'] = pg.h1
        for c in pg.rows:
            lab = (c[0] if c else '').lower()
            c = c + ['', '', '']
            if re.match(r'(altitude|höhe)', lab):
                o['at'], o['ab'] = snow_num(c[1]), snow_num(c[2])
            elif re.search(r'(hauteur de la neige|schneehöhe)', lab):
                o['hst'], o['hsb'] = snow_num(c[1]), snow_num(c[2])
            elif re.search(r'(neige fraîche|neuschnee)', lab):
                o['nst'], o['nsb'] = snow_num(c[1]), snow_num(c[2])
        tx = re.sub(r'\s+', ' ', ''.join(pg.text))
        m = re.search(r'(?:Dernière chute de neige|Letzter Schneefall) (.{3,40}?)(?= Saison| mis à jour| aktualisiert|$)', tx)
        if m:
            o['last'] = m.group(1).strip()
        m = re.search(r'(?:mis à jour|aktualisiert): ?([\d.]+)', tx)
        if m:
            o['upd'] = m.group(1)
        m = re.search(r'(?:Installations ouvertes|Offene Anlagen|Anlagen offen) (\d+)(?: ?/ ?(\d+))?', tx)
        if m:
            o['lifts'] = int(m.group(1))
            if m.group(2):
                o['liftsT'] = int(m.group(2))  # nombre total d'installations
        m = re.search(r'(?:Longueur des pistes|Länge aller Pisten) ([\d.]+)(?: ?/ ?([\d.]+))? km', tx)
        if m:  # km de pistes ouvertes / km de pistes au total
            o['pk'] = snow_num(m.group(1))
            if m.group(2):
                o['pkT'] = snow_num(m.group(2))
        m = re.search(r"Saison (?:de|von) ([\d.]+) (?:jusqu'à|bis) ([\d.]+)", tx)
        if m:
            o['season'] = m.group(1) + '-' + m.group(2)
        m = re.search(r'search\.ch/map/(\d{6}),(\d{6})', t)
        xy = [int(m.group(1)), int(m.group(2))] if m else SEARCH_FALLBACK_XY.get(s)
        if xy:
            o['cy'], o['cx'] = xy
        else:
            o['err'] = 'nocoords'
    except Blocked:
        raise
    except Exception as e:
        o['err'] = 'absent' if 'HTTP 404' in str(e) else str(e)[-80:]
    time.sleep(0.12)
    return o


def collect_meteo():
    fetch('https://search.ch/meteo/snow', timeout=60)  # verifie l'acces avant de lancer les 77 pages
    with ThreadPoolExecutor(max_workers=3) as ex:
        res = list(ex.map(search_one, SEARCH_ORDER))
    return {'gen': now_iso(), 'src': 'search.ch', 'resorts': res}


# ----------------------------------------------------------------------------------------------
# controles, ecriture, outils
# ----------------------------------------------------------------------------------------------
def check(kind, d):
    if kind == 'slf':
        regs = (d.get('bulletin') or {}).get('regions') or {}
        if len(regs) < 100:
            raise Failed('%d regions (minimum 100)' % len(regs))
        if len(d.get('stations') or []) < 150:
            raise Failed('%d stations de mesure (minimum 150)' % len(d.get('stations') or []))
        return '%d regions dont %d evaluees, %d stations, %d profils, %d avalanches' % (
            len(regs), sum(1 for r in regs.values() if r.get('d')), len(d['stations']),
            len(d.get('profiles') or []), len(d.get('avalanches') or []))
    if kind == 'meteo':
        res = d.get('resorts') or []
        named = [r for r in res if r.get('n')]
        located = [r for r in res if r.get('cy')]
        if len(res) < 70 or len(named) < 70:
            raise Failed('%d stations dont %d lues (minimum 70)' % (len(res), len(named)))
        if len(located) < 65:
            raise Failed('%d stations avec coordonnees (minimum 65)' % len(located))
        gone = [x.get('s') for x in res if x.get('err') == 'absent']
        return '%d stations, %d avec coordonnees%s' % (
            len(res), len(located), (' ; page introuvable sur search.ch : ' + ', '.join(gone)) if gone else '')
    res = d.get('resorts') or {}
    days = d.get('days') or []
    good = [s for s, r in res.items()
            if sum(1 for x in (r.get('d') or []) if x and x[0] is not None and x[8] is not None) >= 5]
    if not d.get('run') or len(days) < 5:
        raise Failed('calcul ou jours manquants (%s, %d jours)' % (d.get('run'), len(days)))
    if len(res) < 70 or len(good) < 70:
        raise Failed('%d stations dont %d avec previsions (minimum 70)' % (len(res), len(good)))
    return 'calcul %s UTC, %d jours, %d stations avec previsions, %d calculs precedents' % (
        d['run'], len(days), len(good), len(d.get('hist') or []))


def write_lieux(folder, lieux, publish):
    """ecrit lieux.json (index) et lieux/NN.json (previsions par paquets de LIEUX_SIZE lieux)"""
    if not lieux or lieux.get('err'):
        raise Failed((lieux or {}).get('err') or 'non produits')
    index, chunks = lieux['index'], lieux['chunks']
    rows = [r for c in chunks for r in c['pts']]
    good = sum(1 for r in rows if sum(1 for x in r['d'] if x and x[0] is not None and x[8] is not None) >= 5)
    if index['n'] < 4000 or len(rows) != index['n'] or good < 0.9 * index['n'] or len(chunks) > 99:
        raise Failed('%d lieux dont %d avec previsions (minimum 4000 et 90 %%)' % (index['n'], good))
    os.makedirs(os.path.join(folder, 'lieux'), exist_ok=True)
    names = ['lieux.json'] + ['lieux/%02d.json' % i for i in range(len(chunks))]
    mets = [{'i0': c['i0'], 'k': c['k'], 'g0': c.get('g0'), 'm': c.pop('m')} for c in chunks if 'm' in c]
    if len(mets) == len(chunks):
        names += ['lieux/m%02d.json' % i for i in range(len(chunks))]
        chunks = chunks + mets
    size = 0
    for name, d in zip(names, [index] + chunks):
        out = os.path.join(folder, *name.split('/'))
        with open(out, 'w', encoding='utf-8') as f:
            json.dump(d, f, ensure_ascii=False, separators=(',', ':'))
        size += os.path.getsize(out)
    publish.extend(names)
    return '%d lieux dont %d avec previsions, %d fichiers, %.1f Mo' % (index['n'], good, len(names), size / 1e6)


def collect(folder, prev=None, only=None, force_run=None):
    os.makedirs(folder, exist_ok=True)
    jobs = [('meteosuisse', lambda: collect_meteosuisse(force_run)), ('slf', lambda: collect_slf(folder)), ('meteo', collect_meteo)]
    bad, publish = 0, []
    for kind, fn in jobs:
        if only and kind not in only:
            continue
        out = os.path.join(folder, kind + '.json')
        olds = [out]
        if kind == 'meteosuisse':
            ldir = os.path.join(folder, 'lieux')
            olds += [os.path.join(folder, 'radar.json'), os.path.join(folder, 'lieux.json')]
            olds += [os.path.join(ldir, x) for x in (os.listdir(ldir) if os.path.isdir(ldir) else []) if x.endswith('.json')]
        for old in olds:
            if os.path.exists(old):
                os.remove(old)
        try:
            d = fn()
            extra = lieux = None
            if kind == 'meteosuisse':
                d, extra, lieux = d
            kept = merge_prev(d, prev) if (kind == 'slf' and prev) else 0
            images = d.pop('images', []) if kind == 'slf' else []
            info = check(kind, d) + (', dont %d stations reprises de la collecte precedente' % kept if kept else '')
            if kind == 'slf':
                info += ', %d fiches de profil' % len(images)
            with open(out, 'w', encoding='utf-8') as f:
                json.dump(d, f, ensure_ascii=False, separators=(',', ':'))
            publish.append(kind + '.json')
            publish.extend(images)
            print('OK %s : %s ; collecte %s -> %s' % (kind, info, d.get('gen'), out), flush=True)
            if extra:
                with open(os.path.join(folder, 'radar.json'), 'w', encoding='utf-8') as f:
                    json.dump(extra, f, ensure_ascii=False, separators=(',', ':'))
                publish.append('radar.json')
                print('OK radar : %d heures mesurees, %d tranches de prevision, grille de %d x %d mailles' % (
                    extra['nm'], len(extra['f']) - extra['nm'], extra['nx'], extra['ny']), flush=True)
            if kind == 'meteosuisse':
                try:
                    print('OK lieux : %s' % write_lieux(folder, lieux, publish), flush=True)
                except Exception as e:  # les stations restent publiees ; les anciens fichiers de lieux restent en ligne
                    bad += 1
                    print('ECHEC lieux : %s' % e, flush=True)
        except Blocked as e:
            bad += 1
            print('ECHEC %s : %s. Ajouter ce domaine dans "Allowed domains" de l\'environnement cloud.' % (kind, e), flush=True)
        except Failed as e:
            bad += 1
            print('ECHEC %s : %s' % (kind, e), flush=True)
        except Exception as e:  # ne jamais publier un fichier douteux
            bad += 1
            print('ECHEC %s : erreur inattendue %s: %s' % (kind, type(e).__name__, e), flush=True)
    with open(os.path.join(folder, 'publish.json'), 'w', encoding='utf-8') as f:
        json.dump({x: x for x in publish}, f, ensure_ascii=False, indent=0)
    print('A publier : %d fichiers, liste exacte dans %s' % (len(publish), os.path.join(folder, 'publish.json')), flush=True)
    return 1 if bad else 0


def unwrap(src, dst):
    s = open(src, encoding='utf-8').read()
    mark, tail = '</head><body>\n', '\n</body></html>'
    if s.startswith('<title>'):
        inner = s  # deja une source, pas d'enveloppe
    else:
        i = s.find(mark)
        if i < 0 or not s.startswith('<!doctype html>') or not s.rstrip('\n').endswith('</body></html>'):
            print('ECHEC unwrap : enveloppe non reconnue, ne pas republier la page')
            return 1
        if '<script' in s[:i] or i > 4000:
            print('ECHEC unwrap : en-tete inattendu, ne pas republier la page')
            return 1
        inner = s[i + len(mark):s.rstrip('\n').rfind(tail)]
    if '<title>Radar neige Magic Pass</title>' not in inner[:4000] or '<script id="cfg"' not in inner \
            or not inner.rstrip('\n').endswith('</script>'):
        print('ECHEC unwrap : source inattendue, ne pas republier la page')
        return 1
    with open(dst, 'w', encoding='utf-8') as f:
        f.write(inner)
    print('OK unwrap : %d caracteres -> %s (sha256 %s)' % (len(inner), dst, hashlib.sha256(inner.encode('utf-8')).hexdigest()[:16]))
    return 0


def summary(folder, index):
    html = open(index, encoding='utf-8').read()
    m = re.search(r'<script id="cfg" type="application/json">(.*?)</script>', html, re.S)
    cfg = json.loads(m.group(1))['resorts'] if m else {}
    ms = json.load(open(os.path.join(folder, 'meteosuisse.json'), encoding='utf-8'))
    rows = []
    for s, r in (ms.get('resorts') or {}).items():
        c = cfg.get(s) or {}
        if not c.get('mp'):
            continue
        d = [x for x in (r.get('d') or []) if x]
        rows.append((int(jsround(sum((x[8] or 0) for x in d[:3]))), c.get('n', s)))
    rows.sort(key=lambda x: -x[0])
    print('Collecte du %s (calcul MeteoSuisse %s UTC), %d stations Magic Pass.' % (ms.get('gen'), ms.get('run'), len(rows)))
    top = [r for r in rows if r[0] > 0][:3]
    if top:
        print('Neige prevue sur 3 jours en haut du domaine : ' + ', '.join('%s %d cm' % (n, v) for v, n in top) + '.')
    else:
        print('Aucune chute de neige prevue sur 3 jours pour les stations Magic Pass.')
    return 0


def main(a):
    if len(a) >= 2 and a[0] == 'collect':
        opt = {'--prev': None, '--only': None, '--run': None}
        rest = a[2:]
        for i in range(0, len(rest) - 1, 2):
            if rest[i] in opt:
                opt[rest[i]] = rest[i + 1]
        return collect(a[1], opt['--prev'], opt['--only'].split(',') if opt['--only'] else None, opt['--run'])
    if len(a) == 3 and a[0] == 'unwrap':
        return unwrap(a[1], a[2])
    if len(a) == 3 and a[0] == 'summary':
        return summary(a[1], a[2])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
