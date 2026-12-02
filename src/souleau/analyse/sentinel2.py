"""Étape 4 : surface en eau de chaque plan d'eau, image Sentinel-2 par image.

Pour chaque image (produit L2A) :
  1. lit, autour de chaque contour, les bandes vert (B03, 10 m), proche infrarouge
     (B08, 10 m), moyen infrarouge (B11, 20 m) et la classification de scène (SCL, 20 m) ;
  2. corrige les valeurs brutes en réflectance (échelle et décalage de la fiche) ;
  3. masque nuages, ombres et absences de données (SCL) ;
  4. compte les pixels d'eau (NDWI et MNDWI au-dessus des seuils) dans le contour.
"""
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, Iterable, List, Optional, Sequence

import numpy as np

from . import config
from .reseau import json_distant, telecharger

BANDES = {'vert': 'green', 'pir': 'nir', 'mir': 'swir16', 'scl': 'scl'}
PIXEL_M2 = 100.0


# --- Trouver les images -----------------------------------------------------------

def _prefixe(tuile: str, annee: int, mois: int) -> str:
    z, b, c = tuile[:2], tuile[2], tuile[3:]
    return f'{config.S2_PREFIXE}/{int(z)}/{b}/{c}/{annee}/{mois}/'


def lire_listing(xml: str) -> List[str]:
    """Dossiers de produits d'un listing S3 (réponse ListObjectsV2 avec délimiteur)."""
    return re.findall(r'<Prefix>([^<]*_L2A/)</Prefix>', xml)


def lister_produits(tuile: str, annee: int, mois: int) -> List[str]:
    url = f'{config.S2_BUCKET}/?list-type=2&delimiter=/&prefix={_prefixe(tuile, annee, mois)}'
    return lire_listing(telecharger(url).decode())


@dataclass(frozen=True)
class Produit:
    nom: str
    date: datetime
    nuages: float                # % sur la dalle
    epsg: int
    urls: Dict[str, str]         # clé de BANDES -> URL du COG
    echelle: Dict[str, float]
    decalage: Dict[str, float]


def lire_fiche(dossier: str) -> Produit:
    nom = dossier.rstrip('/').split('/')[-1]
    item = json_distant(f'{config.S2_BUCKET}/{dossier}{nom}.json')
    return produit_depuis_item(item)


def produit_depuis_item(item: Dict) -> Produit:
    p = item['properties']
    urls, ech, dec = {}, {}, {}
    for cle, asset in BANDES.items():
        a = item['assets'][asset]
        urls[cle] = a['href']
        rb = (a.get('raster:bands') or [{}])[0]
        ech[cle] = rb.get('scale', 1.0)
        dec[cle] = rb.get('offset', 0.0) if config.S2_APPLIQUER_DECALAGE else 0.0
    date = datetime.fromisoformat(p['datetime'].replace('Z', '+00:00'))
    return Produit(item['id'], date, p.get('eo:cloud_cover', 100.0), p['proj:epsg'], urls, ech, dec)


def produits_saison(tuile: str, annee: int, mois: Iterable[int], fils: int = 4) -> List[Produit]:
    """Fiches des images d'une saison, sans les dalles trop nuageuses.

    Un dossier sans fiche (image incomplète sur AWS) est ignoré.
    """
    from concurrent.futures import ThreadPoolExecutor
    import urllib.error

    dossiers = [d for m in mois for d in lister_produits(tuile, annee, m)]

    def fiche(d):
        try:
            return lire_fiche(d)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise

    with ThreadPoolExecutor(fils) as ex:
        out = [p for p in ex.map(fiche, dossiers) if p and p.nuages <= config.S2_NUAGES_MAX]
    return sorted(out, key=lambda p: p.date)


# --- Mesurer l'eau ------------------------------------------------------------------

def reflectance(brut: np.ndarray, echelle: float, decalage: float) -> np.ndarray:
    r = brut.astype('float32') * echelle + decalage
    r[brut == 0] = np.nan  # 0 = pas de donnée
    return r


def indice(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    with np.errstate(divide='ignore', invalid='ignore'):
        return (a - b) / (a + b)


def masque_eau(vert, pir, mir) -> np.ndarray:
    ndwi, mndwi = indice(vert, pir), indice(vert, mir)
    return (ndwi > config.SEUIL_NDWI) & (mndwi > config.SEUIL_MNDWI)


@dataclass(frozen=True)
class Mesure:
    plan_id: str
    date: datetime
    produit: str
    pixels_contour: int
    pixels_masques: int
    pixels_eau: int

    @property
    def part_masquee(self) -> float:
        return self.pixels_masques / self.pixels_contour if self.pixels_contour else 1.0

    @property
    def utilisable(self) -> bool:
        return self.pixels_contour > 0 and self.part_masquee <= config.PART_MASQUEE_MAX

    @property
    def surface_eau_m2(self) -> Optional[float]:
        """Surface en eau, corrigée de la part masquée (supposée en eau dans la même proportion)."""
        if not self.utilisable:
            return None
        visibles = self.pixels_contour - self.pixels_masques
        return self.pixels_eau / visibles * self.pixels_contour * PIXEL_M2


def compter(contour: np.ndarray, eau: np.ndarray, masque: np.ndarray):
    """Pixels du contour, pixels masqués et pixels d'eau visibles dans le contour."""
    c = contour.astype(bool)
    m = masque & c
    return int(c.sum()), int(m.sum()), int((eau & c & ~masque).sum())


def mesurer(produit: Produit, plans: Sequence[Dict]) -> List[Mesure]:
    """Surface en eau de chaque plan d'eau sur une image."""
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.features import rasterize
    from rasterio.warp import transform_geom
    from rasterio.windows import Window, from_bounds, transform as win_transform

    env = dict(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR', CPL_VSIL_CURL_ALLOWED_EXTENSIONS='.tif',
               GDAL_HTTP_MULTIRANGE='YES', GDAL_HTTP_MERGE_CONSECUTIVE_RANGES='YES',
               GDAL_HTTP_MAX_RETRY='4', GDAL_HTTP_RETRY_DELAY='2', AWS_NO_SIGN_REQUEST='YES')
    crs = f'EPSG:{produit.epsg}'
    out = []
    with rasterio.Env(**env):
        ds = {k: rasterio.open(u) for k, u in produit.urls.items()}
        try:
            ref = ds['vert']
            for f in plans:
                g = transform_geom('EPSG:4326', crs, f['geometry'])
                xs, ys = _xy(g['coordinates'])
                b = (min(xs) - config.MARGE_M, min(ys) - config.MARGE_M,
                     max(xs) + config.MARGE_M, max(ys) + config.MARGE_M)
                w = from_bounds(*b, ref.transform).round_offsets().round_lengths()
                w = w.intersection(Window(0, 0, ref.width, ref.height)) if _chevauche(w, ref) else None
                if w is None or w.width == 0 or w.height == 0:
                    continue
                forme = (int(w.height), int(w.width))
                tr = win_transform(w, ref.transform)
                contour = rasterize([g], out_shape=forme, transform=tr, fill=0, default_value=1, dtype='uint8')

                def lire(cle, rs):
                    d = ds[cle]
                    wb = from_bounds(*rasterio.windows.bounds(w, ref.transform), d.transform)
                    return d.read(1, window=wb, out_shape=forme, resampling=rs, boundless=True, fill_value=0)

                brut = {'vert': lire('vert', Resampling.nearest), 'pir': lire('pir', Resampling.nearest),
                        'mir': lire('mir', Resampling.bilinear), 'scl': lire('scl', Resampling.nearest)}
                v, p, m = (reflectance(brut[k], produit.echelle[k], produit.decalage[k]) for k in ('vert', 'pir', 'mir'))
                masque = np.isin(brut['scl'], config.SCL_MASQUE) | np.isnan(v) | np.isnan(p) | np.isnan(m)
                n, nm, ne = compter(contour, masque_eau(v, p, m), masque)
                out.append(Mesure(f['id'], produit.date, produit.nom, n, nm, ne))
        finally:
            for d in ds.values():
                d.close()
    return out


def _xy(coords):
    xs, ys = [], []

    def walk(c):
        if c and isinstance(c[0], (int, float)):
            xs.append(c[0]); ys.append(c[1])
        else:
            for x in c:
                walk(x)
    walk(coords)
    return xs, ys


def _chevauche(w, ds) -> bool:
    return w.col_off < ds.width and w.row_off < ds.height and w.col_off + w.width > 0 and w.row_off + w.height > 0


def meilleure_par_jour(mesures: Iterable[Mesure]) -> List[Mesure]:
    """Une mesure par plan d'eau et par jour : la moins masquée (images en double, dalles voisines)."""
    best = {}
    for m in mesures:
        cle = (m.plan_id, m.date.date())
        if cle not in best or m.part_masquee < best[cle].part_masquee:
            best[cle] = m
    return sorted(best.values(), key=lambda m: (m.plan_id, m.date))


def aberrantes(series: Sequence[Optional[float]], reference: float) -> List[bool]:
    """Marque les mesures qui s'écartent trop de leurs voisines (filtre de Hampel simplifié).

    `series` : surfaces dans l'ordre des dates (None = inutilisable, ignorée) ;
    `reference` : surface servant d'échelle (surface INPE). Le niveau d'un plan d'eau
    bouge lentement : un creux de 30 points qui disparaît deux jours plus tard est
    une ombre ou un voile, pas une vidange.
    """
    idx = [i for i, v in enumerate(series) if v is not None]
    vals = [series[i] / reference for i in idx]
    out = [False] * len(series)
    k = config.FILTRE_VOISINES
    for j, i in enumerate(idx):
        voisines = vals[max(0, j - k):j] + vals[j + 1:j + 1 + k]
        if len(voisines) < 2:
            continue
        med = sorted(voisines)[len(voisines) // 2] if len(voisines) % 2 else \
            sum(sorted(voisines)[len(voisines) // 2 - 1:len(voisines) // 2 + 1]) / 2
        if abs(vals[j] - med) > config.FILTRE_ECART_MAX:
            out[i] = True
    return out
