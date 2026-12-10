#!/usr/bin/env python3
"""Radar neige - thermiques pour le vol libre, sur une grille de 200 m.

  python3 -I para.py run SORTIE [--prev DOSSIER] [--jours 5] [--max N] [--travail DOSSIER]
      Calcule les thermiques des prochains jours et ecrit SORTIE/para/ (index.json, un fichier par zone et
      par heure, images du relief). --prev : dossier para/ de la publication precedente, pour garder les
      heures deja passees de la journee. --max : nombre maximal d'heures (essais).

  python3 -I para.py relief DHM200.asc para_relief.npz
  python3 -I para.py relief-regio para_relief.npz   (swissALTIRegio de swisstopo, moyenne a la maille CS ; rasterio)
      Convertit le modele de terrain swisstopo DHM25/200 (une fois pour toutes).

Principe : le relief fin (pente, orientation, ombres portees) dit combien de soleil recoit chaque maille ;
les modeles ICON-CH1 (1 km, 33 h) et ICON-CH2 (2 km, 5 jours) de MeteoSuisse donnent le rayonnement, la
chaleur cedee par le sol, la neige et le profil de l'air. Une parcelle d'air partant de chaque maille,
rechauffee selon la chaleur recue, monte jusqu'a rejoindre un air aussi chaud qu'elle : c'est le sommet du
thermique. Sa force est la vitesse convective w* = (g/T x flux x epaisseur)^(1/3).
Dependances : numpy, scipy, eccodes, pillow.
"""
import base64
import concurrent.futures as cf
import datetime as dt
import json
import math
import os
import shutil
import struct
import sys
import threading
import time
import urllib.request
import warnings
import zlib

import numpy as np

try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo('Europe/Zurich')
except Exception:                   # repli : heure d'hiver
    TZ = dt.timezone(dt.timedelta(hours=1))

API = 'https://data.geo.admin.ch/api/stac/v1'
COLL = {'ch1': 'ch.meteoschweiz.ogd-forecasting-icon-ch1', 'ch2': 'ch.meteoschweiz.ogd-forecasting-icon-ch2'}
SPAN = {'ch1': 33, 'ch2': 120}      # portee en heures
EVERY = {'ch1': 3, 'ch2': 6}        # un calcul toutes les n heures
NLEV = 54                           # niveaux du modele gardes depuis le sol (jusque vers 7500 m)
CS = 100.0                          # maille de la grille fine (m)
HK = 2                              # horizons calcules sur une grille HK fois plus lache, puis ramenes a la grille fine
MARGIN = 20000                      # relief pris en compte autour de la zone pour les ombres portees (m)
ZL = np.arange(300.0, 6600.0, 100.0)  # altitudes du profil d'air (m)
ZC = np.arange(300.0, 7600.0, 100.0)  # altitudes du profil de nuages (m)
CLOUD_MIN = 30.0                    # une couche de nuages commence la ou la nebulosite d'un niveau atteint 30 %
NA = 36                             # directions d'horizon
WIND_LEVELS = [1500, 2000, 2500, 3000, 3500, 4000]
WIND_STEP = int(round(4000 / CS))   # une fleche tous les 4 km
WIND_OFF = WIND_STEP // 2
WIND_SOL = ['10 m au-dessus du sol', '250 m au-dessus du sol', 'rafales à 10 m']   # apres les nuages, en fin de fichier
GRAD_LEVELS = list(range(500, 4501, 250))   # gradient de temperature (stabilite), meme grille de 4 km, apres le vent au sol
SUN_MIN = 12.0                      # hauteur minimale du soleil pour calculer une heure (degres)
LOCAL_HOURS = range(10, 20)         # fin de l'heure, en heure suisse : de 9-10 h a 18-19 h
BETA_BARE, BETA_SNOW = 0.40, 0.25   # part de l'ecart d'ensoleillement convertie en chaleur sensible
EXCESS, EXCESS_MAX = 0.9, 3.5       # rechauffement de la parcelle : K par 100 W/m2, plafonne
FLUX_MIN = 20.0                     # pas de thermique en dessous (W/m2)
G, CP, RD = 9.80665, 1005.0, 287.05

ZONES = [
    {'id': 'valais', 'nom': 'Valais', 'e0': 548000, 'e1': 680000, 'n0': 78000, 'n1': 168000,
     'lieux': [('Sion', 46.233, 7.360), ('Martigny', 46.102, 7.073), ('Brigue', 46.317, 7.988), ('Verbier', 46.096, 7.228),
               ('Zermatt', 46.020, 7.748), ('Sierre', 46.292, 7.535), ('Monthey', 46.254, 6.955), ('Fiesch', 46.403, 8.135),
               ('Crans-Montana', 46.310, 7.480), ('Saas-Fee', 46.108, 7.928), ('Leukerbad', 46.379, 7.627),
               ('Champéry', 46.178, 6.870), ('Visp', 46.294, 7.882), ('Anzère', 46.296, 7.396), ('Nendaz', 46.187, 7.305),
               ('Grimentz', 46.180, 7.576), ('Évolène', 46.113, 7.495), ('Ovronnaz', 46.199, 7.173), ('Münster', 46.487, 8.263)]},
    {'id': 'vaud', 'nom': 'Vaud – Fribourg', 'e0': 490000, 'e1': 620000, 'n0': 115000, 'n1': 205000,
     'lieux': [('Lausanne', 46.520, 6.632), ('Genève', 46.210, 6.144), ('Montreux', 46.435, 6.912), ('Fribourg', 46.804, 7.156),
               ('Bulle', 46.620, 7.058), ("Château-d'Oex", 46.474, 7.134), ('Leysin', 46.344, 7.013), ('Les Diablerets', 46.351, 7.159),
               ('Le Moléson', 46.546, 7.018), ('Villars-sur-Ollon', 46.298, 7.056), ('La Dôle', 46.425, 6.099), ('Charmey', 46.621, 7.165),
               ('Le Sentier', 46.606, 6.230), ('Le Chasseron', 46.852, 6.538), ('Yverdon-les-Bains', 46.778, 6.641), ('Nyon', 46.386, 6.230),
               ('Rochers de Naye', 46.432, 6.976), ('Les Mosses', 46.395, 7.101), ('Jaun', 46.610, 7.281)]},
    {'id': 'jura', 'nom': 'Jura – Plateau', 'e0': 515000, 'e1': 655000, 'n0': 195000, 'n1': 285000,
     'lieux': [('Berne', 46.948, 7.447), ('Bienne', 47.141, 7.249), ('Neuchâtel', 46.995, 6.929), ('Bâle', 47.557, 7.589),
               ('Soleure', 47.209, 7.532), ('Delémont', 47.365, 7.348), ('Chasseral', 47.133, 7.059), ('Weissenstein', 47.255, 7.508),
               ('La Chaux-de-Fonds', 47.100, 6.825), ('Aarau', 47.391, 8.048), ('Olten', 47.349, 7.910), ('Moutier', 47.278, 7.370),
               ('Porrentruy', 47.417, 7.075), ('Mont-Soleil', 47.154, 6.970), ('Le Locle', 47.056, 6.749), ('Langenbruck', 47.350, 7.768)]},
    {'id': 'oberland', 'nom': 'Oberland bernois', 'e0': 580000, 'e1': 690000, 'n0': 135000, 'n1': 210000,
     'lieux': [('Interlaken', 46.684, 7.859), ('Thoune', 46.755, 7.624), ('Grindelwald', 46.626, 8.032), ('Gstaad', 46.473, 7.286),
               ('Adelboden', 46.492, 7.563), ('Lauterbrunnen', 46.595, 7.908), ('Kandersteg', 46.495, 7.674), ('Lenk', 46.456, 7.444),
               ('Meiringen', 46.728, 8.182), ('Brienz', 46.741, 8.061), ('Niesen', 46.646, 7.652), ('Mürren', 46.560, 7.893),
               ('Wengen', 46.605, 7.921), ('Zweisimmen', 46.551, 7.385), ('Frutigen', 46.586, 7.648), ('Beatenberg', 46.697, 7.795),
               ('Schilthorn', 46.557, 7.835), ('Spiez', 46.687, 7.677), ('Saanenmöser', 46.516, 7.309), ('Brienzer Rothorn', 46.787, 8.047)]},
    {'id': 'centre', 'nom': 'Suisse centrale', 'e0': 640000, 'e1': 745000, 'n0': 160000, 'n1': 250000,
     'lieux': [('Lucerne', 47.048, 8.301), ('Zurich', 47.372, 8.542), ('Zoug', 47.175, 8.515), ('Schwytz', 47.023, 8.654),
               ('Altdorf', 46.878, 8.640), ('Engelberg', 46.820, 8.408), ('Andermatt', 46.635, 8.594), ('Glaris', 47.042, 9.064),
               ('Pilatus', 46.979, 8.256), ('Rigi Kaltbad', 47.044, 8.466), ('Stans', 46.963, 8.361), ('Sarnen', 46.898, 8.248),
               ('Brunnen', 46.999, 8.605), ('Einsiedeln', 47.129, 8.747), ('Klausenpass', 46.868, 8.855), ('Elm', 46.920, 9.170),
               ('Braunwald', 46.940, 8.997), ('Sörenberg', 46.824, 8.030), ('Titlis', 46.772, 8.438)]},
    {'id': 'tessin', 'nom': 'Tessin', 'e0': 670000, 'e1': 740000, 'n0': 75000, 'n1': 160000,
     'lieux': [('Lugano', 46.008, 8.953), ('Locarno', 46.166, 8.794), ('Bellinzona', 46.194, 9.022), ('Airolo', 46.528, 8.614),
               ('Biasca', 46.358, 8.969), ('Cimetta', 46.201, 8.791), ('Monte Generoso', 45.931, 9.020), ('Mendrisio', 45.870, 8.983),
               ('Faido', 46.479, 8.798), ('Olivone', 46.529, 8.937), ('Monte Tamaro', 46.104, 8.866), ('Bosco/Gurin', 46.317, 8.493),
               ('Monte Lema', 46.041, 8.833), ('Cevio', 46.316, 8.603), ('Acquarossa', 46.456, 8.938)]},
    {'id': 'grisons', 'nom': 'Grisons', 'e0': 700000, 'e1': 835000, 'n0': 115000, 'n1': 215000,
     'lieux': [('Coire', 46.856, 9.526), ('Davos', 46.796, 9.823), ('Saint-Moritz', 46.492, 9.835), ('Disentis', 46.704, 8.853),
               ('Ilanz', 46.774, 9.204), ('Scuol', 46.797, 10.300), ('Poschiavo', 46.325, 10.058), ('Klosters', 46.868, 9.887),
               ('Flims', 46.836, 9.288), ('Lenzerheide', 46.726, 9.556), ('Arosa', 46.780, 9.678), ('Thusis', 46.699, 9.441),
               ('Samedan', 46.534, 9.873), ('Zernez', 46.699, 10.094), ('Savognin', 46.597, 9.598), ('Splügen', 46.552, 9.321),
               ('San Bernardino', 46.462, 9.188), ('Pontresina', 46.491, 9.904), ('Müstair', 46.626, 10.447), ('Vals', 46.615, 9.179)]},
    {'id': 'est', 'nom': 'Suisse orientale', 'e0': 680000, 'e1': 800000, 'n0': 200000, 'n1': 290000,
     'lieux': [('Saint-Gall', 47.424, 9.374), ('Zurich', 47.372, 8.542), ('Säntis', 47.249, 9.343), ('Appenzell', 47.330, 9.409),
               ('Wildhaus', 47.202, 9.347), ('Walenstadt', 47.124, 9.313), ('Flumserberg', 47.090, 9.297), ('Wattwil', 47.300, 9.089),
               ('Ebenalp', 47.283, 9.411), ('Hoher Kasten', 47.284, 9.485), ('Rapperswil', 47.228, 8.825), ('Winterthour', 47.500, 8.729),
               ('Frauenfeld', 47.557, 8.894), ('Schaffhouse', 47.705, 8.636), ('Vaduz', 47.141, 9.518), ('Amden', 47.148, 9.146),
               ('Kreuzlingen', 47.646, 9.176), ('Bad Ragaz', 47.006, 9.502), ('Hörnli', 47.371, 8.942)]},
]
NEAR = MARGIN + 8000                # mailles du modele prises en compte autour d'une zone (statistiques par altitude)

# differences de pression : fœhn du sud (Lugano - Kloten) et bise (Kloten - Geneve)
PRESS = [('KLO', 'Kloten', 47.4797, 8.5361), ('LUG', 'Lugano', 46.0042, 8.9603), ('GVE', 'Genève', 46.2475, 6.1278)]
SMN = 'ch.meteoschweiz.ogd-smn'
# mers de brouillard : grille de 2 km sur toute la Suisse (LV03)
FOG_E0, FOG_N1, FOG_STEP, FOG_NX, FOG_NY = 480000, 300000, 2000, 180, 115
FOG_BASE_AGL = 600                  # base de la couche a moins de 600 m du sol du modele
FOG_TOP_MAX = 3000                  # sommet de la nappe au plus a 3000 m
BAL_MARGIN = 3000                   # balises : stations SwissMetNet de la zone (marge en m)

_lock = threading.Lock()
STAT = {'octets': 0, 'fichiers': 0}


def log(*a):
    print(*a, flush=True)


# ---------------------------------------------------------------- coordonnees et soleil
def lv03(lat, lon):
    p = (lat * 3600 - 169028.66) / 10000
    l = (lon * 3600 - 26782.5) / 10000
    e = 600072.37 + 211455.93 * l - 10938.51 * l * p - 0.36 * l * p * p - 44.54 * l ** 3
    n = 200147.07 + 308807.95 * p + 3745.25 * l * l + 76.63 * p * p - 194.56 * l * l * p + 119.79 * p ** 3
    return e, n


def wgs(e, n):
    y = (e - 600000) / 1e6
    x = (n - 200000) / 1e6
    lon = 2.6779094 + 4.728982 * y + 0.791484 * y * x + 0.1306 * y * x * x - 0.0436 * y ** 3
    lat = 16.9023892 + 3.238272 * x - 0.270978 * y * y - 0.002528 * x * x - 0.0447 * y * y * x - 0.0140 * x ** 3
    return lat * 100 / 36, lon * 100 / 36


def sun(when, lat, lon):
    """hauteur et azimut du soleil (radians) a l'instant UTC donne"""
    doy = when.timetuple().tm_yday
    hour = when.hour + when.minute / 60
    g = 2 * math.pi / 365 * (doy - 1 + (hour - 12) / 24)
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
            + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    eqt = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g) - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    tst = hour * 60 + eqt + 4 * lon
    ha = math.radians(tst / 4 - 180)
    la = math.radians(lat)
    el = math.asin(math.sin(la) * math.sin(decl) + math.cos(la) * math.cos(decl) * math.cos(ha))
    az = math.atan2(-math.sin(ha) * math.cos(decl), math.cos(la) * math.sin(decl) - math.sin(la) * math.cos(decl) * math.cos(ha))
    return el, az % (2 * math.pi)


# ---------------------------------------------------------------- acces aux donnees MeteoSuisse
def http(url, data=None, headers=None, timeout=120, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers=headers or {})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read(), r.headers
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(3 + 4 * i)


def iso(t):
    return t.strftime('%Y-%m-%dT%H:%M:%SZ')


def search(model, ref, h, var=None):
    body = {'collections': [COLL[model]], 'forecast:reference_datetime': iso(ref),
            'forecast:horizon': 'P%dDT%02dH00M00S' % (h // 24, h % 24), 'forecast:perturbed': False, 'limit': 100}
    if var:
        body['forecast:variable'] = var.upper()
    raw, _ = http(API + '/search', data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
    out = {}
    for f in json.loads(raw).get('features', []):
        v = (f.get('properties') or {}).get('forecast:variable')
        for a in f['assets'].values():
            if v:
                out[v.lower()] = a['href']
    return out


_hrefs = {}


def href(model, ref, h, var):
    key = (model, ref, h)
    with _lock:
        known = _hrefs.get(key)
    if known is None:
        known = search(model, ref, h)
        with _lock:
            _hrefs[key] = known
    if var not in known:
        known.update(search(model, ref, h, var))
    if var not in known:
        raise RuntimeError('champ %s absent (%s, calcul %s, +%d h)' % (var, model, iso(ref), h))
    return known[var]


def download(url, dest, last=None):
    """telecharge un fichier ; last = nombre de messages a garder en fin de fichier (niveaux du bas)"""
    start = 0
    if last:
        head, hd = http(url, headers={'Range': 'bytes=0-15'})
        total = int(hd.get('Content-Range', '/0').split('/')[-1] or 0)
        size = struct.unpack('>Q', head[8:16])[0] if head[:4] == b'GRIB' and len(head) == 16 else 0
        if size and total and total % size == 0 and total // size > last:
            start = total - last * size
    for i in range(4):
        try:
            n = 0
            req = urllib.request.Request(url, headers={'Range': 'bytes=%d-' % start} if start else {})
            with urllib.request.urlopen(req, timeout=180) as r, open(dest, 'wb') as f:
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    f.write(b)
                    n += len(b)
            with _lock:
                STAT['octets'] += n
                STAT['fichiers'] += 1
            return dest
        except Exception:
            if i == 3:
                raise
            time.sleep(3 + 4 * i)


def messages(fn):
    import eccodes as ec
    with open(fn, 'rb') as f:
        while True:
            g = ec.codes_grib_new_from_file(f)
            if g is None:
                return
            try:
                yield g
            finally:
                ec.codes_release(g)


def read2d(fn, geom):
    import eccodes as ec
    for g in messages(fn):
        v = ec.codes_get_values(g)
        if len(v) != geom.npts:
            raise RuntimeError('grille inattendue dans %s' % os.path.basename(fn))
        return v[geom.sel].astype(np.float32)
    raise RuntimeError('fichier vide : %s' % fn)


def read3d(fn, geom):
    """niveaux du fichier, ranges du sol vers le haut"""
    import eccodes as ec
    out = {}
    for g in messages(fn):
        v = ec.codes_get_values(g)
        if len(v) != geom.npts:
            raise RuntimeError('grille inattendue dans %s' % os.path.basename(fn))
        out[ec.codes_get(g, 'level')] = v[geom.sel].astype(np.float32)
    ks = sorted(out, reverse=True)
    return ks, np.stack([out[k] for k in ks])


def latest(model, now):
    """dernier calcul entierement publie"""
    t = now.replace(minute=0, second=0, microsecond=0)
    t -= dt.timedelta(hours=t.hour % EVERY[model])
    for _ in range(10):
        try:
            if search(model, t, SPAN[model], 't_2m'):
                return t
        except Exception as e:
            log('  recherche du calcul %s %s : %s' % (model, iso(t), e))
        t -= dt.timedelta(hours=EVERY[model])
    return None


class Geom:
    """mailles du modele autour des zones : position, altitude, hauteur des niveaux"""

    def __init__(self, model, work, box):
        import eccodes as ec
        raw, _ = http('%s/collections/%s/assets' % (API, COLL[model]))
        assets = {a['id']: a['href'] for a in json.loads(raw)['assets']}
        hfn = download(assets['horizontal_constants_icon-%s-eps.grib2' % model], os.path.join(work, 'h_%s.grib2' % model))
        d = {}
        for g in messages(hfn):
            d[ec.codes_get(g, 'shortName')] = ec.codes_get_values(g)
        os.remove(hfn)
        e, n = lv03(d['tlat'], d['tlon'])
        self.npts = len(e)
        self.press = {a: int(np.argmin((d['tlat'] - la) ** 2 + ((d['tlon'] - lo) * math.cos(math.radians(la))) ** 2)) for a, _, la, lo in PRESS}
        self.sel = np.where((e > box[0]) & (e < box[1]) & (n > box[2]) & (n < box[3]))[0]
        self.e, self.n = e[self.sel], n[self.sel]
        self.hs = d['h'][self.sel].astype(np.float32)
        self.land = d['lsm'][self.sel].astype(np.float32)
        vfn = download(assets['vertical_constants_icon-%s-eps.grib2' % model], os.path.join(work, 'v_%s.grib2' % model))
        ks, hhl = read3d(vfn, self)                    # demi-niveaux, du sol vers le haut
        ks, hhl = ks[:NLEV + 1], hhl[:NLEV + 1]
        os.remove(vfn)
        if len(ks) != NLEV + 1 or float(np.abs(hhl[0] - self.hs).max()) > 1:
            raise RuntimeError('niveaux verticaux inattendus (%s)' % model)
        self.top_level = ks[0] - 1                     # numero du niveau plein le plus bas
        self.hhl = hhl
        self.zf = (hhl[:-1] + hhl[1:]) / 2             # niveaux pleins, du sol vers le haut
        zb = zone_box()
        self.near = np.where((self.e > zb[0]) & (self.e < zb[1]) & (self.n > zb[2]) & (self.n < zb[3]))[0]
        log('  %s : %d mailles sur %d, %d niveaux' % (model, len(self.sel), self.npts, len(self.zf)))


class Interp:
    """interpolation lineaire (triangulation) des mailles du modele vers des points"""

    def __init__(self, geom, E, N):
        from scipy.spatial import Delaunay
        tri = Delaunay(np.c_[geom.e, geom.n].astype(np.float64))
        EE, NN = np.meshgrid(E, N)
        pts = np.c_[EE.ravel(), NN.ravel()]
        sx = tri.find_simplex(pts)
        if (sx < 0).any():
            raise RuntimeError('zone hors du domaine du modele')
        X = tri.transform[sx, :2]
        Y = pts - tri.transform[sx, 2]
        b = np.einsum('ijk,ik->ij', X, Y)
        self.w = np.c_[b, 1 - b.sum(1)].astype(np.float32).reshape(EE.shape + (3,))
        self.v = tri.simplices[sx].reshape(EE.shape + (3,))

    def __call__(self, a):
        return (a[self.v] * self.w).sum(-1)

    def sub(self, rows, cols):
        o = object.__new__(Interp)
        o.w, o.v = self.w[rows][:, cols], self.v[rows][:, cols]
        return o


# ---------------------------------------------------------------- relief
class Terrain:
    def __init__(self, zone, dem, geom):
        self.zone = zone
        self.nx = int(round((zone['e1'] - zone['e0']) / CS))
        self.ny = int(round((zone['n1'] - zone['n0']) / CS))
        self.E = zone['e0'] + np.arange(self.nx) * CS            # centres des mailles
        self.N = zone['n1'] - np.arange(self.ny) * CS
        m = int(MARGIN / CS)
        H, W = dem['z'].shape
        c0 = int(round((self.E[0] - CS / 2 - MARGIN - float(dem['x0'])) / CS))
        r0 = int(round((float(dem['ytop']) - (self.N[0] + CS / 2 + MARGIN)) / CS))
        ny, nx = self.ny + 2 * m, self.nx + 2 * m
        z = np.zeros((ny, nx), np.float32)
        ra, rb, ca, cb = max(r0, 0), min(r0 + ny, H), max(c0, 0), min(c0 + nx, W)
        z[ra - r0:rb - r0, ca - c0:cb - c0] = dem['z'][ra:rb, ca:cb]
        real = z > 0
        # hors du modele de terrain suisse : relief du modele meteo (1 km), suffisant pour les ombres lointaines
        WE = self.E[0] + (np.arange(nx) - m) * CS
        WN = self.N[0] - (np.arange(ny) - m) * CS
        z = np.where(real, z, Interp(geom, WE, WN)(geom.hs)).astype(np.float32)
        gy, gx = np.gradient(z, CS)
        slope = np.arctan(np.hypot(gx, gy))
        aspect = np.arctan2(-gx, gy)                 # azimut de la pente descendante (0 = nord, vers l'est)
        core = (slice(m, m + self.ny), slice(m, m + self.nx))
        # horizons (ombres portees jusqu'a MARGIN) sur une grille HK fois plus lache : meme cout qu'a 200 m
        k = HK
        zk = z[:ny // k * k, :nx // k * k].reshape(ny // k, k, nx // k, k).mean((1, 3))
        nyk, nxk, mk = zk.shape[0], zk.shape[1], m // k
        hor = np.zeros((NA, self.ny // k, self.nx // k), np.float32)
        corek = (slice(mk, mk + self.ny // k), slice(mk, mk + self.nx // k))
        for a in range(NA):
            az = 2 * math.pi * a / NA
            dx, dy = math.sin(az), math.cos(az)
            best = np.zeros((nyk, nxk), np.float32)
            for s in range(1, mk + 1):
                sx, sy = int(round(dx * s)), int(round(-dy * s))
                if sx == 0 and sy == 0:
                    continue
                sh = np.zeros_like(zk)
                ys0, ys1, xs0, xs1 = max(0, -sy), min(nyk, nyk - sy), max(0, -sx), min(nxk, nxk - sx)
                sh[ys0:ys1, xs0:xs1] = zk[ys0 + sy:ys1 + sy, xs0 + sx:xs1 + sx]
                np.maximum(best, (sh - zk) / (math.hypot(sx, sy) * CS * k), out=best)
            hor[a] = np.arctan(best[corek])
        self.hor = hor                               # grille lache ; self.fine() la ramene a la grille fine
        self.z, self.slope, self.aspect = z[core], slope[core], aspect[core]
        r = real.copy()                              # donnees reelles, et pas au bord du relief de repli
        r[1:-1, 1:-1] &= real[:-2, 1:-1] & real[2:, 1:-1] & real[1:-1, :-2] & real[1:-1, 2:]
        self.inside = r[core]
        self.svf = self.fine((np.cos(hor) ** 2).mean(0)) * (1 + np.cos(self.slope)) / 2
        self.lat, self.lon = wgs(float(self.E.mean()), float(self.N.mean()))
        self.interp = {}
        ex = 1.5                                     # ombrage du relief pour le fond de carte
        s2 = np.arctan(ex * np.tan(self.slope))
        self.shade = np.cos(s2) * math.sin(math.radians(45)) + np.sin(s2) * math.cos(math.radians(45)) * np.cos(math.radians(315) - self.aspect)

    def fine(self, a):
        """champ de la grille des horizons ramene a la grille fine"""
        a = np.repeat(np.repeat(a, HK, 0), HK, 1)
        return a[:self.ny, :self.nx]

    def beam(self, el, az):
        if el <= 0:
            return np.zeros_like(self.z), np.zeros(self.z.shape, bool)
        a = az / (2 * math.pi) * NA
        i0 = int(a) % NA
        i1 = (i0 + 1) % NA
        f = a - int(a)
        lit = el > self.fine(self.hor[i0] * (1 - f) + self.hor[i1] * f)
        cosi = np.cos(self.slope) * math.sin(el) + np.sin(self.slope) * math.cos(el) * np.cos(az - self.aspect)
        return np.clip(cosi, 0, 1), lit

    def images(self, folder):
        from PIL import Image
        s = np.clip((self.shade - 0.25) / 0.75, 0, 1.25)
        flat = (math.sin(math.radians(45)) - 0.25) / 0.75
        s = np.where(self.inside, s, flat + (s - flat) * 0.35)
        for name, lo, mid, hi in (('relief-clair.webp', 118, 226, 252), ('relief-sombre.webp', 10, 40, 104)):
            v = np.where(s < flat, lo + (mid - lo) * s / flat, mid + (hi - mid) * (s - flat) / (1.25 - flat))
            Image.fromarray(np.clip(v, 0, 255).astype(np.uint8), 'L').save(os.path.join(folder, name), 'WEBP', quality=84, method=6)
        # altitude du sol, au pas de 20 m, pour le detail d'un point
        open(os.path.join(folder, 'sol.txt'), 'wb').write(pack(np.clip(np.round(self.z / 20), 0, 255).astype(np.uint8).tobytes()))


# ---------------------------------------------------------------- atmosphere
def zone_box():
    return (min(z['e0'] for z in ZONES) - MARGIN - 8000, max(z['e1'] for z in ZONES) + MARGIN + 8000,
            min(z['n0'] for z in ZONES) - MARGIN - 8000, max(z['n1'] for z in ZONES) + MARGIN + 8000)


def columns(theta, zf, extra=(), kskip=2, only=None):
    """profils par maille du modele sur les altitudes ZL. Sous le relief du modele, la temperature potentielle
       est prolongee avec le gradient des 300 premiers metres (borne entre neutre et 8 K/km)."""
    n = theta.shape[1]
    out = np.zeros((len(ZL), n), np.float32)
    ex = [np.zeros((len(ZL), n), np.float32) for _ in extra]
    for i in (range(n) if only is None else only):
        z = zf[kskip:, i]
        t = theta[kskip:, i]
        o = np.interp(ZL, z, t)
        g = min(max((t[5] - t[0]) / (z[5] - z[0]), 0.0), 0.008)
        lo = ZL < z[0]
        o[lo] = t[0] - g * (z[0] - ZL[lo])
        out[:, i] = o
        for j, x in enumerate(extra):
            ex[j][:, i] = np.interp(ZL, zf[:, i], x[:, i])
    return out, ex


def at_height(stack, z):
    f = np.clip((z - ZL[0]) / (ZL[1] - ZL[0]), 0, len(ZL) - 1.001)
    k = f.astype(np.int32)
    f = f - k
    a = np.take_along_axis(stack, k[None], 0)[0]
    b = np.take_along_axis(stack, (k + 1)[None], 0)[0]
    return a * (1 - f) + b * f


def by_altitude(I, field, hs, zfine, lo, hi, sub=None):
    """descente d'echelle par l'altitude : courbe mediane champ(altitude) des mailles du modele + ecart local"""
    bands = np.arange(200, 4700, 150.0)
    med = np.full(len(bands), np.nan)
    hz, fz = (hs, field) if sub is None else (hs[sub], field[sub])   # statistiques sur les mailles proches de la zone
    for i, b in enumerate(bands):
        m = (hz >= b - 150) & (hz < b + 150)
        if m.sum() >= 15:
            med[i] = np.median(fz[m])
    ok = ~np.isnan(med)
    if ok.sum() < 2:
        return np.clip(I(field), lo, hi)
    return np.clip(I(field - np.interp(hs, bands[ok], med[ok])) + np.interp(zfine, bands[ok], med[ok]), lo, hi)


class Hour:
    """champs d'une heure de prevision, sur les mailles du modele"""

    def __init__(self, model, ref, h, geom, work, cache):
        self.model, self.h = model, h
        jobs = [(v, h, NLEV) for v in ('t', 'u', 'v')]
        jobs += [(v, h, None) for v in ('ps', 'alb_rad', 'h_snow', 't_2m', 'td_2m', 'clct', 'clch', 'clc', 'u_10m', 'v_10m', 'vmax_10m')]
        avg = ('ashfl_s', 'aswdir_s', 'aswdifd_s', 'asob_s')
        jobs += [(v, h, None) for v in avg]
        if h > 1:
            jobs += [(v, h - 1, None) for v in avg if (v, h - 1) not in cache]

        def get(job):
            v, hh, last = job
            fn = os.path.join(work, '%s_%s_%03d.grib2' % (model, v, hh))
            return job, download(href(model, ref, hh, v), fn, last=last)
        files = {}
        with cf.ThreadPoolExecutor(6) as ex:
            for job, fn in ex.map(get, jobs):
                files[job[:2]] = fn
        try:
            ks, T = read3d(files[('t', h)], geom)
            if ks[0] != geom.top_level or len(ks) < NLEV:
                raise RuntimeError('niveaux inattendus dans le champ T')
            T = T[:NLEV]
            U = read3d(files[('u', h)], geom)[1][:NLEV]
            V = read3d(files[('v', h)], geom)[1][:NLEV]
            CC = read3d(files[('clc', h)], geom)[1][:NLEV]   # fichier entier : ses messages n'ont pas tous la meme taille
            two = {k: read2d(fn, geom) for k, fn in files.items() if k[0] not in ('t', 'u', 'v', 'clc')}
        finally:
            for fn in files.values():
                if os.path.exists(fn):
                    os.remove(fn)
        for v in avg:
            cache[(v, h)] = two[(v, h)]
            if h > 1 and (v, h - 1) in two:
                cache[(v, h - 1)] = two[(v, h - 1)]
        for k in [k for k in cache if k[1] < h - 1]:
            del cache[k]

        def hourly(v):                               # moyenne depuis le debut du calcul -> moyenne de la derniere heure
            return h * cache[(v, h)] - (h - 1) * cache[(v, h - 1)] if h > 1 else cache[(v, h)]
        self.qh = -hourly('ashfl_s')                 # positif vers le haut
        self.sdir = np.clip(hourly('aswdir_s'), 0, None)
        self.sdif = np.clip(hourly('aswdifd_s'), 0, None)
        self.sob = hourly('asob_s')
        self.alb = two[('alb_rad', h)] / 100.0
        self.snow = two[('h_snow', h)]
        self.t2, self.td, self.clct, self.clch = two[('t_2m', h)], two[('td_2m', h)], two[('clct', h)], two[('clch', h)]
        # vent pres du sol : 10 m et rafales (fichiers du modele), 250 m au-dessus du sol (niveaux du modele)
        self.u10, self.v10, self.gust = two[('u_10m', h)], two[('v_10m', h)], two[('vmax_10m', h)]
        self.u250, self.v250 = at_agl((U, V), geom.zf - geom.hs[None, :], 250.0)
        # pression par equilibre hydrostatique depuis le sol (ecart mesure : moins de 0,1 K sur la temperature potentielle)
        zf = geom.zf
        p = np.empty_like(T)
        p[0] = two[('ps', h)] * np.exp(-G * (zf[0] - geom.hs) / (RD * T[0]))
        for k in range(1, len(T)):
            p[k] = p[k - 1] * np.exp(-G * (zf[k] - zf[k - 1]) / (RD * 0.5 * (T[k] + T[k - 1])))
        self.thc, (self.uc, self.vc) = columns(T * (1e5 / p) ** 0.2857, zf, extra=(U, V), only=geom.near)
        self.cloud = cloud_columns(CC, zf, only=geom.near)
        self.fogtop, self.fogclear = fog_cells(CC, geom.hhl, geom.hs, self.clch)


def at_agl(fields, hag, h):
    """valeurs des champs (niveaux x mailles) a h metres au-dessus du sol du modele, par interpolation lineaire"""
    out = [np.full(hag.shape[1], np.nan, np.float32) for _ in fields]
    for k in range(hag.shape[0] - 1):
        a, b = hag[k], hag[k + 1]
        m = ((a - h) * (b - h) <= 0) & (a != b) & np.isnan(out[0])
        if m.any():
            t = (h - a[m]) / (b[m] - a[m])
            for o, F in zip(out, fields):
                o[m] = F[k][m] + t * (F[k + 1][m] - F[k][m])
    return [np.nan_to_num(o) for o in out]


def fog_cells(C, hhl, hs, clch):
    """mer de brouillard dans chaque maille du modele : couche basse (base a moins de FOG_BASE_AGL du sol, sommet sous
       FOG_TOP_MAX) ; renvoie l'altitude de son sommet (0 sinon) et si le ciel est degage au-dessus"""
    on = C >= CLOUD_MIN
    nl, n = on.shape
    k = np.arange(nl)[:, None]
    has = on.any(0)
    k0 = np.argmax(on, 0)
    after = (~on) & (k > k0[None])
    ends = after.any(0)
    k1 = np.where(ends, np.argmax(after, 0), nl)
    idx = np.arange(n)
    base, top = hhl[k0, idx], hhl[np.minimum(k1, nl), idx]
    above = (on & (k > k1[None])).any(0)
    sea = has & ends & (base - hs <= FOG_BASE_AGL) & (top <= FOG_TOP_MAX) & (top - hs >= 100)
    return np.where(sea, top, 0).astype(np.float32), sea & ~above & (clch < 30)


def cloud_columns(C, zf, only=None):
    """nebulosite (%) de chaque maille du modele aux altitudes ZC ; sous le relief du modele, la valeur du niveau
       le plus bas (un brouillard de vallee remplit la vallee reelle, plus profonde que celle du modele)"""
    out = np.zeros((len(ZC), C.shape[1]), np.float32)
    for i in (range(C.shape[1]) if only is None else only):
        out[:, i] = np.interp(ZC, zf[:, i], C[:, i], right=0.0)
    return out


def cloud_layers(CL, zg, n=2):
    """les n couches de nuages les plus basses de chaque maille : base, sommet (m), nebulosite maximale (%),
       et si la base touche le sol. Un trou de 100 m dans une couche ne la coupe pas en deux."""
    nz = len(ZC)
    k = np.arange(nz)[:, None, None]
    on = (CL >= CLOUD_MIN) & (ZC[:, None, None] >= zg[None] - 50)
    gap = np.zeros_like(on)
    gap[1:-1] = on[:-2] & on[2:]
    on = on | (gap & (ZC[:, None, None] >= zg[None] - 50))
    start = np.zeros(zg.shape, int)
    out = []
    for _ in range(n):
        cand = on & (k >= start[None])
        has = cand.any(0)
        k0 = np.argmax(cand, 0)
        after = (~on) & (k > k0[None])
        ends = after.any(0)
        k1 = np.where(ends, np.argmax(after, 0), nz)          # premier niveau clair au-dessus de la couche
        inside = (k >= k0[None]) & (k < k1[None])
        cov = np.where(has, np.where(inside, CL, 0).max(0), 0)
        ground = has & (ZC[k0] - 50 <= zg + 50)
        base = np.where(ground, zg, ZC[k0] - 50)
        top = np.where(ends, ZC[np.minimum(k1, nz - 1)] - 50, ZC[-1] + 100)   # ZC[-1] + 100 : au-dela de la grille
        out.append({'has': has, 'base': base, 'top': top, 'cov': cov, 'ground': ground})
        start = np.where(has, k1, nz)
    return out


def thermals(ter, I, near, geom, hr, when):
    """thermiques d'une zone pour l'heure se terminant a `when` (UTC) ; near : mailles du modele autour de la zone"""
    el, az = sun(when - dt.timedelta(minutes=30), ter.lat, ter.lon)
    cosi, lit = ter.beam(el, az)
    TH = np.stack([I(hr.thc[k]) for k in range(len(ZL))])
    dni = np.clip(I(hr.sdir) / max(math.sin(el), 0.07), 0, 1100.0) if el > 0 else np.zeros_like(ter.z)
    dif = I(hr.sdif)
    ghi = I(hr.sdir + hr.sdif)
    alb = by_altitude(I, hr.alb, geom.hs, ter.z, 0.07, 0.85, near)
    snow = by_altitude(I, hr.snow, geom.hs, ter.z, 0.0, 10.0, near)
    swnet = (1 - alb) * (dni * cosi * lit + dif * ter.svf + alb * ghi * (1 - ter.svf))
    # chaleur sensible : flux du modele, corrige de l'ecart d'ensoleillement entre la pente reelle et la maille du modele
    fs = np.clip(snow / 0.10, 0, 1)
    qh = I(hr.qh) + (BETA_BARE * (1 - fs) + BETA_SNOW * fs) * (swnet - I(hr.sob))
    from scipy.ndimage import gaussian_filter
    qhs = gaussian_filter(np.clip(qh, 0, None), 300.0 / CS)   # un thermique se nourrit d'un voisinage d'environ 300 m
    th0 = at_height(TH, ter.z)
    thp = th0 + np.minimum(EXCESS * qhs / 100.0, EXCESS_MAX)
    top = np.full(ter.z.shape, ZL[-1], np.float32)
    done = np.zeros(ter.z.shape, bool)
    for k in range(1, len(ZL)):
        hit = (~done) & (ZL[k] > ter.z) & (TH[k] >= thp)
        if hit.any():
            f = np.clip((thp - TH[k - 1]) / np.maximum(TH[k] - TH[k - 1], 1e-3), 0, 1)
            top[hit] = np.maximum(ZL[k - 1] + f * (ZL[k] - ZL[k - 1]), ter.z)[hit]
            done |= hit
    depth = np.clip(top - ter.z, 0, None)
    rho = 1.225 * np.exp(-ter.z / 8500.0)
    active = (qhs >= FLUX_MIN) & ter.inside & (I(geom.land) >= 0.5)
    w = np.where(active, (G / th0 * qhs / (rho * CP) * depth) ** (1 / 3), 0)
    base = I(geom.hs + 125.0 * np.clip(hr.t2 - hr.td, 0, None))   # base des cumulus : condensation de l'air de surface
    # vent aux altitudes de vol, sur une grille de 4 km
    rows, cols = np.arange(WIND_OFF, ter.ny, WIND_STEP), np.arange(WIND_OFF, ter.nx, WIND_STEP)
    Iw = I.sub(rows, cols)
    zc = ter.z[rows][:, cols]
    wind = np.full((len(WIND_LEVELS), 2, len(rows), len(cols)), -128, np.int8)
    for i, lev in enumerate(WIND_LEVELS):
        k = int(round((lev - ZL[0]) / (ZL[1] - ZL[0])))
        ok = lev >= zc + 100
        for j, c in enumerate((hr.uc, hr.vc)):
            wind[i, j] = np.where(ok, np.clip(np.round(Iw(c[k]) * 3.6), -127, 127), -128).astype(np.int8)
    # pres du sol : 10 m, 250 m au-dessus du sol, rafales (direction du vent a 10 m, longueur selon la rafale)
    sp10 = np.hypot(hr.u10, hr.v10)
    k10 = np.where(sp10 > 0.3, hr.gust / np.maximum(sp10, 0.3), 0.0)
    wind2 = np.zeros((len(WIND_SOL), 2, len(rows), len(cols)), np.int8)
    for i, (uu, vv) in enumerate(((hr.u10, hr.v10), (hr.u250, hr.v250), (hr.u10 * k10, hr.v10 * k10))):
        for j, c in enumerate((uu, vv)):
            wind2[i, j] = np.clip(np.round(Iw(c) * 3.6), -127, 127).astype(np.int8)
    # gradient vertical de temperature (centiemes de degre par 100 m) : negatif = l'air se refroidit en montant ;
    # vers -1 instable (adiabatique seche), au-dessus de 0 inversion. Sous le relief reel ou celui du modele : -128.
    zm = Iw(geom.hs)
    grad = np.full((len(GRAD_LEVELS), len(rows), len(cols)), -128, np.int8)
    for i, lev in enumerate(GRAD_LEVELS):
        k = int(round((lev - ZL[0]) / (ZL[1] - ZL[0])))
        dth = (Iw(hr.thc[k + 1]) - Iw(hr.thc[k - 1])) / (ZL[k + 1] - ZL[k - 1])
        f = (1 - 2.25577e-5 * lev) ** (5.25588 * 0.2857)             # T / theta en atmosphere standard
        g = 100 * (f * dth - G / CP) * 100
        grad[i] = np.where(lev >= np.maximum(zc, zm) + 50, np.clip(np.round(g), -127, 127), -128).astype(np.int8)
    # couches de nuages sur la grille de 1 km
    crow, ccol = np.arange(COARSE_OFF, ter.ny, COARSE_STEP), np.arange(COARSE_OFF, ter.nx, COARSE_STEP)
    Ic = I.sub(crow, ccol)
    CL = np.stack([Ic(hr.cloud[k]) for k in range(len(ZC))])
    layers = cloud_layers(CL, ter.z[crow][:, ccol])
    return {'w': w, 'top': np.where(w >= 0.3, top, 0), 'base': base, 'clct': I(hr.clct), 'wind': wind, 'wind2': wind2, 'grad': grad,
            'el': math.degrees(el), 'inside': ter.inside, 'layers': layers, 'clch': Ic(hr.clch)}


COARSE_STEP = int(round(1000 / CS))      # nuages : grille de 1 km
COARSE_OFF = COARSE_STEP // 2


def pack(raw):
    """octets compresses (zlib) puis ecrits en base 64 : un fichier texte, que tout hebergeur sert et compresse"""
    return base64.b64encode(zlib.compress(raw, 9))


def encode(r):
    """une heure d'une zone : force (pas de 0,1 m/s, a partir de 0,5), sommet (pas de 50 m depuis 300 m),
       puis base des nuages (pas de 100 m) et nebulosite (pas de 5 %) sur une grille de 1 km, puis le vent"""
    w = np.where(r['w'] >= 0.5, np.clip(np.round(r['w'] / 0.1), 0, 255), 0).astype(np.uint8)
    top = np.where(w > 0, np.clip(np.round((r['top'] - 300) / 50), 1, 255), 0).astype(np.uint8)
    c = (slice(COARSE_OFF, None, COARSE_STEP), slice(COARSE_OFF, None, COARSE_STEP))
    base = np.clip(np.round(r['base'][c] / 100), 0, 254).astype(np.uint8)
    cl = np.clip(np.round(r['clct'][c] / 5), 0, 20).astype(np.uint8)
    # puis, pour les deux couches les plus basses : base (pas de 50 m ; 1 = au sol ; 0 = pas de couche),
    # sommet (pas de 50 m) et nebulosite (pas de 5 %) ; enfin la nebulosite des nuages hauts
    clouds = b''
    for L in r['layers']:
        b = np.where(L['has'], np.where(L['ground'], 1, np.clip(np.round(L['base'] / 50), 2, 255)), 0).astype(np.uint8)
        t = np.where(L['has'], np.clip(np.round(L['top'] / 50), 2, 255), 0).astype(np.uint8)
        v = np.where(L['has'], np.clip(np.round(L['cov'] / 5), 1, 20), 0).astype(np.uint8)
        clouds += b.tobytes() + t.tobytes() + v.tobytes()
    clouds += np.clip(np.round(r['clch'] / 5), 0, 20).astype(np.uint8).tobytes()
    return pack(w.tobytes() + top.tobytes() + base.tobytes() + cl.tobytes() + r['wind'].tobytes() + clouds + r['wind2'].tobytes() + r['grad'].tobytes())


def stats(r):
    ins = r['inside']
    w = r['w'][ins]
    return {'a8': round(100 * float((w >= 0.8).mean()), 1), 'a12': round(100 * float((w >= 1.2).mean()), 1),
            'a16': round(100 * float((w >= 1.6).mean()), 1), 'mx': round(float(np.percentile(w, 99.9)), 2),
            'cc': int(round(float(r['clct'][ins].mean())))}


# ---------------------------------------------------------------- pression et balises
def pressure(refs, geoms, work):
    """pression reduite au niveau de la mer (PMSL) prevue a Kloten, Lugano et Geneve : toutes les heures avec le
       modele de 1 km, puis toutes les 3 heures avec celui de 2 km, jusqu'a 5 jours"""
    import eccodes as ec
    jobs, last = [], None
    if 'ch1' in geoms and refs.get('ch1'):
        for h in range(1, SPAN['ch1'] + 1):
            jobs.append(('ch1', h, refs['ch1'] + dt.timedelta(hours=h)))
        last = jobs[-1][2]
    if 'ch2' in geoms and refs.get('ch2'):
        for h in range(3, SPAN['ch2'] + 1, 3):
            t = refs['ch2'] + dt.timedelta(hours=h)
            if last is None or t > last:
                jobs.append(('ch2', h, t))

    def one(job):
        model, h, t = job
        fn = download(href(model, refs[model], h, 'pmsl'), os.path.join(work, 'pmsl_%s_%03d.grib2' % (model, h)))
        try:
            with open(fn, 'rb') as f:
                g = ec.codes_grib_new_from_file(f)
                v = ec.codes_get_values(g)
                ec.codes_release(g)
            return job, {a: round(float(v[geoms[model].press[a]]) / 100, 1) for a, _, _, _ in PRESS}
        finally:
            os.remove(fn)
    out = []
    with cf.ThreadPoolExecutor(6) as ex:
        for job, vals in ex.map(lambda j: _try(one, j), jobs):
            if vals:
                out.append((job, vals))
    out.sort(key=lambda x: x[0][2])
    if len(out) < 10:
        raise RuntimeError('prevision de pression incomplete (%d echeances)' % len(out))
    return {'st': [[a, nm] for a, nm, _, _ in PRESS], 't': [iso(j[2]) for j, _ in out], 'src': [j[0] for j, _ in out],
            'runs': {m: iso(r) for m, r in refs.items() if r}, 'v': {a: [v[a] for _, v in out] for a, _, _, _ in PRESS}}


def _try(f, x):
    try:
        return f(x)
    except Exception as e:
        log('  pression : echeance %s ignoree (%s)' % (x[:2], e))
        return x, None


def balises(zones):
    """stations automatiques de MeteoSuisse (SwissMetNet) qui mesurent le vent, dans les zones"""
    import csv
    import io
    raw, _ = http('%s/collections/%s/assets' % (API, SMN))
    assets = {a['id']: a['href'] for a in json.loads(raw)['assets']}
    inv = http(assets['ogd-smn_meta_datainventory.csv'])[0].decode('cp1252', 'replace')   # fichiers en Windows-1252
    wind = {r['station_abbr'] for r in csv.DictReader(io.StringIO(inv), delimiter=';') if r.get('parameter_shortname') == 'fu3010z0'}
    meta = http(assets['ogd-smn_meta_stations.csv'])[0].decode('cp1252', 'replace')
    out = []
    for r in csv.DictReader(io.StringIO(meta), delimiter=';'):
        a = r['station_abbr']
        if a not in wind:
            continue
        e, n = float(r['station_coordinates_lv95_east']) - 2e6, float(r['station_coordinates_lv95_north']) - 1e6
        if any(z['e0'] - BAL_MARGIN <= e <= z['e1'] + BAL_MARGIN and z['n0'] - BAL_MARGIN <= n <= z['n1'] + BAL_MARGIN for z in zones):
            out.append([a, r['station_name'], int(round(float(r['station_height_masl']))), int(round(e)), int(round(n))])
    out.sort(key=lambda x: x[0])
    return out


# ---------------------------------------------------------------- deroulement
def plan(now, refs, days):
    """heures a calculer : [(fin de l'heure UTC, modele, echeance)] et heures hors de portee"""
    from zoneinfo import ZoneInfo
    tz = ZoneInfo('Europe/Zurich')
    today = now.astimezone(tz).date()
    todo, missing = [], []
    for d in range(days):
        day = today + dt.timedelta(days=d)
        for lh in LOCAL_HOURS:
            valid = dt.datetime(day.year, day.month, day.day, lh, tzinfo=tz).astimezone(dt.timezone.utc)
            el, _ = sun(valid - dt.timedelta(minutes=30), 46.8, 8.2)
            if math.degrees(el) < SUN_MIN:
                continue
            for model in ('ch1', 'ch2'):
                ref = refs.get(model)
                if ref is None:
                    continue
                h = int(round((valid - ref).total_seconds() / 3600))
                if 1 <= h <= SPAN[model]:
                    todo.append((valid, model, h))
                    break
            else:
                missing.append(valid)
    return todo, missing


def run(out, prev=None, days=5, limit=None, work=None):
    t0 = time.time()
    now = dt.datetime.now(dt.timezone.utc)
    here = os.path.dirname(os.path.abspath(__file__))
    work = work or os.path.join(out, '_travail')
    dst = os.path.join(out, 'para')
    if os.path.exists(dst):
        shutil.rmtree(dst)
    os.makedirs(dst)
    os.makedirs(work, exist_ok=True)
    refs = {m: latest(m, now) for m in COLL}
    log('calculs MeteoSuisse : ' + ', '.join('%s %s' % (m, iso(r) if r else 'introuvable') for m, r in refs.items()))
    todo, missing = plan(now, refs, days)
    old = {}
    if prev:
        try:
            pj = json.load(open(os.path.join(prev, 'index.json'), encoding='utf-8'))
            for e in (pj.get('heures', []) if pj.get('cs') == CS else []):   # autre maille : rien a reprendre
                if set(e['z']) == {z['id'] for z in ZONES} and all(os.path.exists(os.path.join(prev, *z['f'].split('/'))) for z in e['z'].values()):
                    old[e['t']] = e
        except Exception as e:
            log('  publication precedente illisible (%s)' % e)
    past = [x for x in todo if x[0] <= now and iso(x[0]) in old]     # deja calculees avec une prevision plus fraiche
    todo = [x for x in todo if x not in past]
    missing += [x[0] for x in past]
    if limit:
        todo = todo[:limit]
    if not todo:
        log('ECHEC para : aucune heure a calculer')
        return 1
    dem = np.load(os.path.join(here, 'para_relief.npz'))
    zb = zone_box()
    box = (min(zb[0], FOG_E0 - 8000), max(zb[1], FOG_E0 + FOG_NX * FOG_STEP + 8000),
           min(zb[2], FOG_N1 - FOG_NY * FOG_STEP - 8000), max(zb[3], FOG_N1 + 8000))
    models = sorted({m for _, m, _ in todo})
    geoms = {m: Geom(m, work, box) for m in models}
    terr = []
    for z in ZONES:
        t = Terrain(z, dem, geoms[models[0]])
        t.interp = {m: Interp(geoms[m], t.E, t.N) for m in models}
        t.near = {m: np.where((geoms[m].e > z['e0'] - NEAR) & (geoms[m].e < z['e1'] + NEAR)
                              & (geoms[m].n > z['n0'] - NEAR) & (geoms[m].n < z['n1'] + NEAR))[0] for m in models}
        os.makedirs(os.path.join(dst, z['id']))
        t.images(os.path.join(dst, z['id']))
        terr.append(t)
    log('relief pret (%d zone%s) en %.0f s' % (len(terr), 's' if len(terr) > 1 else '', time.time() - t0))
    hours, fails = [], 0
    from scipy.spatial import cKDTree
    GE, GN = np.meshgrid(FOG_E0 + (np.arange(FOG_NX) + 0.5) * FOG_STEP, FOG_N1 - (np.arange(FOG_NY) + 0.5) * FOG_STEP)
    natidx = {}
    for m in models:
        d, i = cKDTree(np.c_[geoms[m].e, geoms[m].n]).query(np.c_[GE.ravel(), GN.ravel()])
        natidx[m] = (i, d < 2500)
    fogacc = {}
    for model in models:
        cache = {}
        for valid, _, h in sorted((x for x in todo if x[1] == model), key=lambda x: x[2]):
            t1 = time.time()
            try:
                hr = Hour(model, refs[model], h, geoms[model], work, cache)
                entry = {'t': iso(valid), 'src': model, 'run': iso(refs[model]), 'z': {}}
                for t in terr:
                    r = thermals(t, t.interp[model], t.near[model], geoms[model], hr, valid)
                    name = '%s/%s.txt' % (t.zone['id'], valid.strftime('%Y%m%d%H'))
                    open(os.path.join(dst, *name.split('/')), 'wb').write(encode(r))
                    entry['z'][t.zone['id']] = dict(stats(r), f=name)
                hours.append(entry)
                ix, ok = natidx[model]
                day = (valid - dt.timedelta(minutes=30)).astimezone(TZ).date().isoformat()
                fogacc.setdefault(day, []).append((np.where(ok, hr.fogtop[ix], 0), ok & hr.fogclear[ix]))
                s = entry['z'][ZONES[0]['id']]
                top = max(entry['z'], key=lambda k: entry['z'][k]['mx'])
                log('  %s  %s +%3d h  %s : w* >= 0,8 sur %4.1f %%, >= 1,2 sur %4.1f %%, max %.1f m/s ; max des zones %.1f m/s (%s)  (%.0f s)'
                    % (iso(valid)[:16], model, h, ZONES[0]['nom'], s['a8'], s['a12'], s['mx'], entry['z'][top]['mx'], top, time.time() - t1))
            except Exception as e:
                fails += 1
                cache.clear()
                log('  %s  %s +%d h : ECHEC %s: %s' % (iso(valid)[:16], model, h, type(e).__name__, str(e)[:200]))
    # heures deja passees ou hors de portee des calculs : reprises de la publication precedente
    kept = 0
    for v in missing:
        e = old.get(iso(v))
        if e:
            for z in e['z'].values():
                shutil.copy(os.path.join(prev, *z['f'].split('/')), os.path.join(dst, *z['f'].split('/')))
            hours.append(e)
            kept += 1
    extra = {}
    try:
        days = sorted(fogacc)
        grids = b''
        for day in days:
            tops = np.stack([a for a, _ in fogacc[day]])
            clear = np.stack([b for _, b in fogacc[day]])
            isfog = (tops > 0).mean(0) >= 0.5
            mt = np.where(tops > 0, tops, np.nan)
            with np.errstate(all='ignore'), warnings.catch_warnings():
                warnings.simplefilter('ignore', RuntimeWarning)       # mailles sans brouillard : mediane vide
                top = np.nanmedian(mt, 0)
                cl = np.where(tops > 0, clear, False).sum(0) / np.maximum((tops > 0).sum(0), 1) >= 0.5
            v = np.where(isfog, np.clip(np.round(np.nan_to_num(top) / 50), 1, 63) + 64 * cl, 0).astype(np.uint8)
            grids += v.tobytes()
        if days:
            open(os.path.join(dst, 'brouillard.txt'), 'wb').write(pack(grids))
            extra['brouillard'] = {'e0': FOG_E0, 'n1': FOG_N1, 'pas': FOG_STEP, 'nx': FOG_NX, 'ny': FOG_NY, 'jours': days,
                                   'base_sol': FOG_BASE_AGL, 'sommet_max': FOG_TOP_MAX}
            log('  mers de brouillard : %s' % ', '.join('%s %d km2' % (d[5:], 4 * int((np.frombuffer(grids, np.uint8)[i * FOG_NX * FOG_NY:(i + 1) * FOG_NX * FOG_NY] > 0).sum())) for i, d in enumerate(days)))
    except Exception as e:
        log('  mers de brouillard indisponibles : %s' % e)
    try:
        t2 = time.time()
        extra['pression'] = pressure(refs, geoms, work)
        log('  pression prevue : %d echeances en %.0f s' % (len(extra['pression']['t']), time.time() - t2))
    except Exception as e:
        log('  pression prevue indisponible : %s' % e)
    try:
        extra['balises'] = balises(ZONES)
        log('  balises : %d stations SwissMetNet' % len(extra['balises']))
    except Exception as e:
        log('  balises indisponibles : %s' % e)
    shutil.rmtree(work, ignore_errors=True)
    if not hours:
        log('ECHEC para : aucune heure calculee')
        return 1
    hours.sort(key=lambda e: e['t'])
    zones = []
    for t in terr:
        z = t.zone
        zones.append({'id': z['id'], 'nom': z['nom'], 'e0': float(t.E[0]), 'n0': float(t.N[0]), 'nx': t.nx, 'ny': t.ny,
                      'lieux': [[n] + [int(round(c)) for c in lv03(la, lo)] for n, la, lo in z['lieux']],
                      'couches': {'nx': len(range(COARSE_OFF, t.nx, COARSE_STEP)), 'ny': len(range(COARSE_OFF, t.ny, COARSE_STEP))},
                      'vent': {'nx': len(range(WIND_OFF, t.nx, WIND_STEP)), 'ny': len(range(WIND_OFF, t.ny, WIND_STEP))}})
    # 'couches' et 'vent' : reglages communs ; nx et ny propres a chaque zone (ceux de la premiere zone repetes ici)
    index = {'v': 1, 'gen': iso(now), 'cs': CS, 'zones': zones, 'heures': hours, **extra,
             'nuages3d': {'couches': 2, 'pas': 50, 'seuil': CLOUD_MIN, 'haut': float(ZC[-1])},
             'couches': {'w': 0.1, 'top': [300, 50], 'base': 100, 'nuages': 5, 'pas': COARSE_STEP, 'debut': COARSE_OFF,
                         'ny': len(range(COARSE_OFF, terr[0].ny, COARSE_STEP)), 'nx': len(range(COARSE_OFF, terr[0].nx, COARSE_STEP))},
             'gradient': {'niveaux': GRAD_LEVELS, 'echelle': 0.01, 'unite': 'degre par 100 m'},
             'vent': {'niveaux': WIND_LEVELS, 'sol': WIND_SOL, 'pas': WIND_STEP, 'debut': WIND_OFF,
                      'ny': len(range(WIND_OFF, terr[0].ny, WIND_STEP)), 'nx': len(range(WIND_OFF, terr[0].nx, WIND_STEP))}}
    json.dump(index, open(os.path.join(dst, 'index.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    size = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(dst) for f in fs)
    log('OK para : %d heures calculees (%s), %d reprises, %d echecs ; %.1f Go telecharges en %d fichiers ; %.1f Mo publies ; %.0f min'
        % (len(hours) - kept, ', '.join('%s %d' % (m, sum(1 for e in hours if e['src'] == m)) for m in models), kept, fails,
           STAT['octets'] / 1e9, STAT['fichiers'], size / 1e6, (time.time() - t0) / 60))
    return 0 if fails <= len(hours) else 1


def relief(src, dst):
    with open(src) as f:
        hd = {}
        for _ in range(6):
            k, v = f.readline().split()
            hd[k.upper()] = float(v)
        z = np.array(f.read().split(), dtype=np.float32)
    ncol, nrow = int(hd['NCOLS']), int(hd['NROWS'])
    z = z.reshape(nrow, ncol)
    z[z < -9000] = 0
    np.savez_compressed(dst, z=np.round(z).astype(np.int16), x0=hd['XLLCORNER'], ytop=hd['YLLCORNER'] + nrow * hd['CELLSIZE'], cs=hd['CELLSIZE'])
    log('relief : %d x %d mailles, %.1f Mo' % (ncol, nrow, os.path.getsize(dst) / 1e6))
    return 0


def relief_regio(dst, e0=470000, e1=855000, n0=55000, n1=310000):
    """relief swissALTIRegio de swisstopo (open data), lu a distance (rasterio) dans sa version a 40 m, puis moyenne
    exacte sur les mailles de CS (en passant par une grille de 10 m, alignee sur les bords des mailles)"""
    import rasterio
    from rasterio.windows import Window
    url = '/vsicurl/https://data.geo.admin.ch/ch.swisstopo.swissaltiregio/swissaltiregio/swissaltiregio_2056_5728.tif'
    x0, ytop = e0 - CS / 2, n1 + CS / 2                 # bords des mailles : centres sur les multiples de CS
    nx, ny = int(round((e1 - e0) / CS)) + 1, int(round((n1 - n0) / CS)) + 1
    f = int(round(CS / 10))
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR', CPL_VSIL_CURL_ALLOWED_EXTENSIONS='.tif'):
        with rasterio.open(url, overview_level=0) as d:      # 40 m
            px = d.transform.a
            cx = (x0 + 2e6 - d.transform.c) / px              # position du bord gauche en pixels de 40 m
            ry = (d.transform.f - (ytop + 1e6)) / px
            c0, r0 = int(math.floor(cx)), int(math.floor(ry))
            w = Window(c0, r0, int(math.ceil(nx * CS / px)) + 2, int(math.ceil(ny * CS / px)) + 2)
            a = d.read(1, window=w, boundless=True, fill_value=0).astype(np.float32)
    a[~np.isfinite(a) | (a > 9000) | (a < -100)] = 0
    k = int(round(px / 10))                                    # 40 m -> 10 m : 4 sous-mailles par pixel
    ox, oy = int(round((cx - c0) * k)), int(round((ry - r0) * k))
    def axis(m, n, off, ax):                                   # sous-mailles de 10 m puis moyenne par maille de CS
        m = np.repeat(m, k, axis=ax)
        m = m[:, off:off + n * f] if ax == 1 else m[off:off + n * f]
        return m.reshape(m.shape[0], n, f).mean(2) if ax == 1 else m.reshape(n, f, m.shape[1]).mean(1)
    z = np.concatenate([axis(a[i:i + 256], nx, ox, 1) for i in range(0, a.shape[0], 256)], 0)
    z = axis(z, ny, oy, 0)
    np.savez_compressed(dst, z=np.round(z).astype(np.int16), x0=x0, ytop=ytop, cs=CS)
    log('relief swissALTIRegio : %d x %d mailles de %d m, %.1f Mo' % (nx, ny, CS, os.path.getsize(dst) / 1e6))
    return 0


def main(a):
    if len(a) == 3 and a[0] == 'relief':
        return relief(a[1], a[2])
    if len(a) == 2 and a[0] == 'relief-regio':
        return relief_regio(a[1])
    if len(a) >= 2 and a[0] == 'run':
        opt = {'prev': None, 'jours': '5', 'max': None, 'travail': None}
        i = 2
        while i < len(a):
            k = a[i].lstrip('-')
            if k not in opt or i + 1 >= len(a):
                print(__doc__)
                return 2
            opt[k] = a[i + 1]
            i += 2
        return run(a[1], prev=opt['prev'], days=int(opt['jours']), limit=int(opt['max']) if opt['max'] else None, work=opt['travail'])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
