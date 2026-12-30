#!/usr/bin/env python3
"""Radar neige - fond « satellite hiver » (une seule fois, branche satellite-donnees).

  satellite.py SORTIE [i0 i1 j0 j1]
Mosaique swissEO S2-SR (swisstopo, donnees Copernicus Sentinel-2, 10 m) des 4 et 6 mars 2025, deux jours clairs et enneiges.
Ecrit SORTIE/s/0.webp (160 m), s/1/i_j.webp (25,6 km a 40 m), s/2/i_j.webp (6,4 km a 10 m), meme decoupage que la carte de risque.
"""
import os, sys, time
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
E0, N1, TX, TY, N = 2480000, 1302400, 57, 36, 640
IDS = ['2025-03-06t101931', '2025-03-04t102819']
U = '/vsicurl/https://data.geo.admin.ch/ch.swisstopo.swisseo_s2-sr_v100/%s/ch.swisstopo.swisseo_s2-sr_v100_mosaic_%s_bands-10m.tif'
os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR', GDAL_HTTP_MULTIRANGE='YES', GDAL_HTTP_MAX_RETRY='6', GDAL_HTTP_RETRY_DELAY='3')


def tone(v):
    """reflectance -> 8 bits : foret lisible, neige non brulee"""
    return 255 * (1 - np.exp(-2.6 * np.clip(v, 0, None) / 1e4)) ** .8


def main(out, box=None):
    import rasterio
    from rasterio.windows import Window
    from scipy.ndimage import distance_transform_edt
    t = time.time(); i0, i1, j0, j1 = box or (0, TX, 0, TY)
    # raccord progressif sur 5 km au bord du passage satellite, calcule a 160 m
    W = []
    for k in IDS:
        with rasterio.open(U % (k, k)) as s:
            f = 16; h, w = TY * N // f, TX * N // f; r0, c0 = (s.bounds.top - N1) / 10, (E0 - s.bounds.left) / 10
            a = s.read(1, window=Window(c0, r0, TX * N, TY * N), out_shape=(h, w), boundless=True, fill_value=9999)
            W.append(np.clip(distance_transform_edt(np.pad((a != 9999) & (a > 0), 1))[1:-1, 1:-1] * .16 / 5, 0, 1))
    W[1] = np.maximum(W[1], .001) * (1 - W[0] * .999)      # le 6 mars prime, le 4 complete
    small = np.zeros((TY * 160, TX * 160, 4), 'u1')

    def save(a, f, q=78):
        os.makedirs(os.path.dirname(f), exist_ok=True); Image.fromarray(a).save(f, 'WEBP', quality=q, method=5)

    def tile(k):
        j, i = k; acc = np.zeros((N, N, 3), 'f4'); ws = np.zeros((N, N), 'f4')
        for d, q in enumerate(IDS):
            w = W[d][j * 40:j * 40 + 40, i * 40:i * 40 + 40]
            if w.max() <= 0:
                continue
            with rasterio.open(U % (q, q)) as s:
                a = s.read((1, 2, 3), window=Window((E0 - s.bounds.left) / 10 + i * N, (s.bounds.top - N1) / 10 + j * N, N, N), boundless=True, fill_value=9999)
            m = (a != 9999).all(0) & (a > 0).any(0); w = np.repeat(np.repeat(w, 16, 0), 16, 1) * m + 1e-6 * m
            acc += np.moveaxis(tone(a), 0, 2) * w[..., None]; ws += w
        if ws.max() <= 0:
            return 0
        o = np.dstack([np.clip(acc / np.maximum(ws, 1e-12)[..., None], 0, 255), (ws > 0) * 255]).astype('u1')
        save(o, '%s/s/2/%d_%d.webp' % (out, i, j)); small[j * 160:j * 160 + 160, i * 160:i * 160 + 160] = o.reshape(160, 4, 160, 4, 4).mean((1, 3))
        return 1
    with ThreadPoolExecutor(8) as ex:
        n = sum(ex.map(tile, [(j, i) for j in range(j0, j1) for i in range(i0, i1)]))
    assert box or n > 900
    h, w = small.shape[:2]; save(small.reshape(h // 4, 4, w // 4, 4, 4).mean((1, 3)).astype('u1'), out + '/s/0.webp')
    p = np.pad(small, ((0, -h % 640), (0, -w % 640), (0, 0)))
    for j in range(p.shape[0] // 640):
        for i in range(p.shape[1] // 640):
            q = p[j * 640:j * 640 + 640, i * 640:i * 640 + 640]
            if q[..., 3].any():
                save(q, '%s/s/1/%d_%d.webp' % (out, i, j))
    print('%d tuiles satellite en %.0f s' % (n, time.time() - t))


if __name__ == '__main__':
    main(sys.argv[1], tuple(map(int, sys.argv[2:6])) or None)
