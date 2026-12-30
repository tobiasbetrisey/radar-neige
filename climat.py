#!/usr/bin/env python3
"""Radar neige - ecart aux normales. Python standard uniquement.

  python3 -I climat.py SORTIE/climat.json [PRECEDENT/climat.json]
      Mesures mensuelles des stations automatiques de MeteoSuisse (donnees ouvertes, ogd-smn) : 24 derniers mois
      complets et moyenne 1991-2020 par mois, pour la temperature (C), les precipitations (mm) et le soleil (h).
      La moyenne est calculee ici a partir des memes mesures (25 annees au moins par mois) ; elle s'ecarte de moins
      de 0,2 C et d'environ 3 % des series homogenes de MeteoSuisse aux stations comparees. Seules les stations
      qui ont les trois grandeurs sont gardees. Le fichier precedent est repris s'il a moins de 20 heures.
"""
import csv
import datetime
import io
import json
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = 'https://data.geo.admin.ch/ch.meteoschweiz.ogd-smn/'
PARAMS = [('t', 'tre200m0', 1.0, 1), ('r', 'rre150m0', 1.0, 0), ('s', 'sre000m0', 1 / 60.0, 0)]


def table(url):
    for k in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return list(csv.DictReader(io.StringIO(r.read().decode('latin-1')), delimiter=';'))
        except Exception:
            if k == 2:
                raise


def months(now):
    y, m, out = now.year, now.month, []
    for _ in range(24):
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
        out.append((y, m))
    return out[::-1]


def station(meta, last):
    a = meta['station_abbr'].lower()
    try:
        rows = table('%s%s/ogd-smn_%s_m.csv' % (BASE, a, a))
    except Exception:
        return None
    out = {'id': meta['station_abbr'], 'n': meta['station_name'], 'e': round(float(meta['station_height_masl'])),
           'll': [round(float(meta['station_coordinates_wgs84_lat']), 4), round(float(meta['station_coordinates_wgs84_lon']), 4)]}
    for key, par, k, dec in PARAMS:
        v = {}
        for r in rows:
            if r.get(par):
                d = r['reference_timestamp']
                v[(int(d[6:10]), int(d[3:5]))] = float(r[par]) * k
        norm = []
        for m in range(1, 13):
            x = [v[(y, m)] for y in range(1991, 2021) if (y, m) in v]
            if len(x) < 25:
                return None
            norm.append(round(sum(x) / len(x), dec))
        now = [round(v[q], dec) if q in v else None for q in last]
        if sum(x is not None for x in now) < 12:
            return None
        out[key] = [norm, now]
    return out


def main(a):
    if not a:
        print(__doc__)
        return 2
    now = datetime.datetime.now(datetime.timezone.utc)
    if len(a) > 1 and os.path.exists(a[1]):
        try:
            old = json.load(open(a[1], encoding='utf-8'))
            if (now - datetime.datetime.fromisoformat(old['gen'])).total_seconds() < 20 * 3600:
                print('climat : fichier precedent repris')
                return 0
        except Exception:
            pass
    last = months(now)
    with ThreadPoolExecutor(8) as ex:
        st = [s for s in ex.map(lambda m: station(m, last), table(BASE + 'ogd-smn_meta_stations.csv')) if s]
    if len(st) < 40:
        print('ECHEC climat : %d stations seulement' % len(st))
        return 1
    while last and all(s[k][1][-1] is None for s in st for k in 'trs'):  # dernier mois pas encore publie
        last.pop()
        for s in st:
            for k in 'trs':
                s[k][1].pop()
    os.makedirs(os.path.dirname(a[0]) or '.', exist_ok=True)
    json.dump({'gen': now.isoformat(timespec='seconds'), 'm': ['%d-%02d' % q for q in last], 'st': st},
              open(a[0], 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('OK climat : %d stations, %s a %s' % (len(st), '%d-%02d' % last[0], '%d-%02d' % last[-1]))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
