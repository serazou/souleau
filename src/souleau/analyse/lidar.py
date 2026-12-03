"""Étape 5 : forme des cuvettes à partir du MNT LiDAR HD de l'IGN (0,5 m).

Le LiDAR ne traverse pas l'eau : sous un plan d'eau, le MNT est une surface plate
interpolée à l'altitude de l'eau le jour du vol. On en tire, pour chaque plan d'eau :
  - le niveau et la surface de l'eau le jour du vol (pixels plats dans le contour) ;
  - la courbe surface-altitude des berges émergées, par paliers de 10 cm, jusqu'au
    débordement (le niveau d'eau qui sortirait de la fenêtre) ;
  - le point bas autour du contour (pied de digue pour une retenue en barrage).

Services de la Géoplateforme :
  - WFS IGNF_LIDAR-HD_METADONNEE:metadata : dalles de 1 km et dates de vol ;
  - WMS-R IGNF_LIDAR-HD_MNT_ELEVATION.ELEVATIONGRIDCOVERAGE.LAMB93 : MNT en GeoTIFF
    (altitudes IGN69, float32, sans donnée = -9999).
"""
import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

from . import config
from .reseau import json_distant, telecharger

RES = 0.5  # m, pas du MNT LiDAR HD


# --- Dalles et dates de vol --------------------------------------------------

def url_dalles(bbox: Tuple[float, float, float, float], depart: int) -> str:
    s, w, n, e = bbox
    return (f'{config.WFS_GEOPF}?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature'
            f'&TYPENAMES={config.COUCHE_LIDAR_META}&OUTPUTFORMAT=application/json'
            f'&COUNT=1000&STARTINDEX={depart}&PROPERTYNAME=coordonnees_nw,date_debut_acquisition,'
            f'date_fin_acquisition,code_mission'
            f'&BBOX={s},{w},{n},{e},urn:ogc:def:crs:EPSG::4326')


def telecharger_dalles(bbox) -> Dict[str, Dict]:
    """Dalles LiDAR HD de l'emprise : {'0520-6597': {debut, fin, mission}}."""
    dalles, depart = {}, 0
    while True:
        page = json_distant(url_dalles(bbox, depart))['features']
        for f in page:
            p = f['properties']
            dalles[p['coordonnees_nw']] = {'debut': p['date_debut_acquisition'][:10],
                                           'fin': p['date_fin_acquisition'][:10],
                                           'mission': p['code_mission']}
        if len(page) < 1000:
            return dalles
        depart += 1000


def charger_dalles(code: str, cache: Path) -> Dict[str, Dict]:
    f = cache / f'lidar_dalles_{code}.json'
    if f.exists():
        return json.loads(f.read_text())
    s, w, n, e = config.ZONES[code][1]
    m = 0.05  # marge : les dalles Lambert-93 débordent de l'emprise en degrés
    dalles = telecharger_dalles((s - m, w - m, n + m, e + m))
    cache.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(dalles))
    return dalles


def nom_dalle(x: float, y: float) -> str:
    """Nom IGN de la dalle de 1 km qui contient le point (Lambert-93) : coin nord-ouest en km."""
    return f'{int(x // 1000):04d}-{int(y // 1000) + 1:04d}'


# --- MNT d'un plan d'eau -----------------------------------------------------

def emprise_l93(geom_l93: Dict, marge: float) -> Tuple[float, float, float, float]:
    xs, ys = [], []

    def parcourir(c):
        if isinstance(c[0], (int, float)):
            xs.append(c[0]); ys.append(c[1])
        else:
            for d in c:
                parcourir(d)
    parcourir(geom_l93['coordinates'])
    x0 = math.floor((min(xs) - marge) / RES) * RES
    y0 = math.floor((min(ys) - marge) / RES) * RES
    x1 = math.ceil((max(xs) + marge) / RES) * RES
    y1 = math.ceil((max(ys) + marge) / RES) * RES
    return x0, y0, x1, y1


def url_mnt(emprise) -> str:
    x0, y0, x1, y1 = emprise
    w, h = round((x1 - x0) / RES), round((y1 - y0) / RES)
    return (f'{config.WMS_R_GEOPF}?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap'
            f'&LAYERS={config.COUCHE_LIDAR_MNT}&STYLES=normal&CRS=EPSG:2154'
            f'&BBOX={x0},{y0},{x1},{y1}&WIDTH={w}&HEIGHT={h}&FORMAT=image/geotiff')


def lire_mnt(plan_id: str, geom_l93: Dict, cache: Path):
    """MNT (tableau, transformation) autour du contour, mis en cache en GeoTIFF."""
    import rasterio
    f = cache / f'{plan_id}.tif'
    if not f.exists():
        cache.mkdir(parents=True, exist_ok=True)
        data = telecharger(url_mnt(emprise_l93(geom_l93, config.LIDAR_MARGE_M)))
        if not data.startswith((b'II*', b'MM\0*')):
            raise RuntimeError(f'MNT non reçu pour {plan_id} : {data[:200]!r}')
        f.write_bytes(data)
    with rasterio.open(f) as ds:
        a = ds.read(1).astype('float64')
        a[a <= -9000] = np.nan
        return a, ds.transform


def geom_l93(geom_wgs84: Dict) -> Dict:
    from rasterio.warp import transform_geom
    return transform_geom('EPSG:4326', 'EPSG:2154', geom_wgs84)


# --- Analyse de la cuvette ---------------------------------------------------

@dataclass
class Cuvette:
    plan_id: str
    z_eau: Optional[float]          # niveau de l'eau le jour du vol (m IGN69, médiane de la surface interpolée)
    surface_plate: float            # m², facettes planes (eau interpolée) dans le contour
    courbe: List[Tuple[float, float]] = field(default_factory=list)  # (z, surface) du niveau de l'eau au débordement
    z_debord: Optional[float] = None  # premier palier où l'eau sortirait de la fenêtre
    z_bas_autour: Optional[float] = None  # point bas (MNT lissé) dans l'anneau autour du contour
    part_valide: float = 1.0        # part de pixels avec une altitude dans la fenêtre

    @property
    def hauteur_digue(self) -> Optional[float]:
        """Dénivelé entre l'eau et le point bas autour : profondeur au barrage d'une retenue."""
        if self.z_eau is None or self.z_bas_autour is None:
            return None
        return round(self.z_eau - self.z_bas_autour, 3)

    @property
    def surface_eau(self) -> float:
        """Surface en eau le jour du vol : premier palier (les rives interpolées varient de ±10 cm)."""
        return self.courbe[1][1] if len(self.courbe) > 1 else (self.courbe[0][1] if self.courbe else 0.0)


def facettes_planes(mnt: np.ndarray, dans: np.ndarray) -> np.ndarray:
    """Pixels d'eau : sous l'eau, le MNT est une triangulation des points de rive, donc
    plan par morceaux (laplacien nul), alors qu'un vrai sol est rugueux à 0,5 m."""
    from scipy import ndimage
    lap = np.abs(ndimage.laplace(np.nan_to_num(mnt)))
    plan = ndimage.maximum_filter(lap, 3) < config.LIDAR_LAPLACIEN_MAX
    plan = ndimage.binary_opening(plan & dans)
    etiq, n = ndimage.label(plan)
    if n == 0:
        return plan
    tailles = np.bincount(etiq.ravel())
    tailles[0] = 0
    garder = np.nonzero(tailles >= 0.05 * tailles.max())[0]
    return np.isin(etiq, garder)


def analyser(plan_id: str, mnt: np.ndarray, transform, geom: Dict) -> Cuvette:
    """Niveau d'eau, courbe surface-altitude et point bas autour, à partir du MNT et du contour (L93)."""
    from rasterio.features import rasterize
    from scipy import ndimage

    valide = np.isfinite(mnt)
    contour = rasterize([geom], out_shape=mnt.shape, transform=transform).astype(bool)
    px = RES * RES
    part_valide = float(valide.mean())
    dedans = contour & valide
    if dedans.sum() < 10:
        return Cuvette(plan_id, None, 0.0, part_valide=part_valide)

    eau = facettes_planes(mnt, dedans)
    if eau.sum() >= 20:
        z_eau = float(np.median(mnt[eau]))
    else:  # pas d'eau vue : mare à sec le jour du vol, on part du point le plus bas
        z_eau = float(np.percentile(mnt[dedans], 1))
        eau = dedans & (mnt <= z_eau)

    # Point bas de 2 m à LIDAR_ANNEAU_M autour du contour (pied de digue d'une retenue) :
    # minimum du MNT lissé (médiane 2,5 m) pour écarter les pixels isolés.
    dist = ndimage.distance_transform_edt(~contour) * RES
    anneau = (dist > 2) & (dist <= config.LIDAR_ANNEAU_M) & valide
    lisse = ndimage.median_filter(np.where(valide, mnt, np.nanmax(mnt)), 5)
    z_bas = float(lisse[anneau].min()) if anneau.sum() > 20 else None

    # Courbe : on monte l'eau par paliers et on suit la zone inondée reliée à l'eau
    # du jour du vol, jusqu'à ce qu'elle touche le bord de la fenêtre (débordement).
    bord = np.zeros_like(valide)
    bord[0, :] = bord[-1, :] = bord[:, 0] = bord[:, -1] = True
    bord |= ndimage.binary_dilation(~valide)
    mnt0 = np.where(valide, mnt, np.inf)
    courbe, z_debord = [], None
    for i in range(int(round(config.LIDAR_HAUTEUR_MAX_M / config.LIDAR_PALIER_M)) + 1):
        niveau = z_eau + i * config.LIDAR_PALIER_M
        etiq, _ = ndimage.label((mnt0 <= niveau) | eau)
        ids = np.unique(etiq[eau])
        zone = np.isin(etiq, ids[ids > 0])
        if (zone & bord).any():
            z_debord = round(niveau, 3)
            if not courbe:  # plein jusqu'au déversoir : l'exutoire touche déjà le bord
                courbe.append((round(niveau, 3), float((zone & (dist <= 2)).sum() * px)))
            break
        courbe.append((round(niveau, 3), float(zone.sum() * px)))
    return Cuvette(plan_id, round(z_eau, 3), float(eau.sum() * px), courbe, z_debord,
                   None if z_bas is None else round(z_bas, 3), part_valide)


# --- Capacité tirée du LiDAR ---------------------------------------------------

def capacite_lidar(c: Cuvette, surface_pleine: float):
    """Capacité (volume plein bord) d'après la cuvette LiDAR, ou None si le LiDAR ne dit rien.

    - Plan d'eau en partie vide le jour du vol (eau < LIDAR_PART_PLEIN du plein bord) :
      le fond découvert est mesuré, on intègre la courbe jusqu'au plein bord et on
      prolonge sous l'eau la forme ajustée ('lidar_sec' s'il n'y avait presque plus
      d'eau, sinon 'lidar_partiel').
    - Plan d'eau plein : profondeur au barrage = niveau de l'eau - pied de digue,
      V = LIDAR_DIGUE_COEF * A * h ('lidar_digue'). Rien si h < LIDAR_DIGUE_H_MIN
      (plan d'eau creusé, sans digue).
    """
    from .volume import Capacite, ajuster_berges, _k_depuis_m
    if c.z_eau is None or surface_pleine <= 0 or not c.courbe:
        return None
    part_eau = c.surface_eau / surface_pleine
    if part_eau < config.LIDAR_PART_PLEIN:
        zs = np.array([z for z, _ in c.courbe])
        aa = np.array([a for _, a in c.courbe])
        if aa[-1] < config.LIDAR_COURBE_MIN * surface_pleine:
            return None  # déborde avant d'atteindre le plein bord : courbe inutilisable
        z_p = float(np.interp(surface_pleine, aa, zs)) if aa[-1] >= surface_pleine else float(zs[-1])
        garde = zs <= z_p + 1e-9
        zs_m = np.append(zs[garde], z_p) if z_p > zs[garde][-1] else zs[garde]
        aa_m = np.minimum(np.interp(zs_m, zs, aa), surface_pleine)
        v_mesure = float(np.sum((aa_m[1:] + aa_m[:-1]) / 2 * np.diff(zs_m)))
        # Sous l'eau du jour du vol : forme ajustée sur le fond découvert.
        a0, z0 = c.surface_eau, c.courbe[min(1, len(c.courbe) - 1)][0]
        haut = zs_m > z0 - 1e-9
        try:
            f = ajuster_berges(list(zs_m[haut]), list(aa_m[haut]))
            m, h_sous = f.m, z0 - f.z_fond
        except ValueError:
            m, h_sous = 1 / (config.K_DEFAUT - 1), 0.0
        v_sous = a0 * h_sous / (m + 1) if part_eau > 0.01 else 0.0
        source = 'lidar_sec' if part_eau <= config.LIDAR_PART_SEC else 'lidar_partiel'
        return Capacite(v_mesure + v_sous, config.INCERTITUDE[source], source, k=_k_depuis_m(m))
    h = c.hauteur_digue
    if h is None or h < config.LIDAR_DIGUE_H_MIN:
        return None
    h = min(h, config.LIDAR_DIGUE_H_MAX)
    return Capacite(config.LIDAR_DIGUE_COEF * surface_pleine * h,
                    config.INCERTITUDE['lidar_digue'], 'lidar_digue')
