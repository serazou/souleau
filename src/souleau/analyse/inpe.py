"""Contours des plans d'eau de l'Inventaire national des plans d'eau (INPE, IGN).

Service WFS de la Géoplateforme, couche INPE:inpe (Licence Ouverte).
"""
import json
import urllib.parse
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

from . import config
from .reseau import json_distant

CHAMPS = ('id', 'nom_p_eau', 'nature', 'origine', 'superficie', 'surf_20', 'surf_80',
          'stock_inpe', 'vol_ou_cla', 'insee_com')
PAGE = 1000


def _sans_altitude(coords):
    if coords and isinstance(coords[0], (int, float)):
        return list(coords[:2])
    return [_sans_altitude(c) for c in coords]


def _plan(feature: Dict) -> Dict:
    p = feature['properties']
    g = feature['geometry']
    com = p.get('insee_com')
    try:
        com = json.loads(com)[0]['nom'] if com else None
    except (ValueError, KeyError, IndexError, TypeError):
        pass
    plan = {k: p.get(k) for k in CHAMPS}
    plan['commune'] = com
    plan.pop('insee_com')
    return {'type': 'Feature', 'id': p['id'], 'properties': plan,
            'geometry': {'type': g['type'], 'coordinates': _sans_altitude(g['coordinates'])}}


def url_page(bbox: Tuple[float, float, float, float], depart: int) -> str:
    lat0, lon0, lat1, lon1 = bbox
    q = {
        'SERVICE': 'WFS', 'VERSION': '2.0.0', 'REQUEST': 'GetFeature',
        'TYPENAMES': config.COUCHE_INPE, 'OUTPUTFORMAT': 'application/json',
        'COUNT': PAGE, 'STARTINDEX': depart, 'SORTBY': 'id',
        'BBOX': f'{lat0},{lon0},{lat1},{lon1},urn:ogc:def:crs:EPSG::4326',
    }
    return config.WFS_GEOPF + '?' + urllib.parse.urlencode(q)


def telecharger_inpe(bbox: Tuple[float, float, float, float]) -> List[Dict]:
    """Tous les plans d'eau INPE qui touchent la zone, page par page."""
    plans, depart = [], 0
    while True:
        d = json_distant(url_page(bbox, depart))
        plans += [_plan(f) for f in d['features']]
        if len(d['features']) < PAGE:
            return plans
        depart += PAGE


def charger_zone(code: str, cache: Path) -> List[Dict]:
    """Plans d'eau INPE de la zone d'étude d'un SDIS, avec un cache local."""
    fichier = cache / f'inpe_{code}.geojson'
    if fichier.exists():
        return json.loads(fichier.read_text())['features']
    plans = telecharger_inpe(config.ZONES[code][1])
    cache.mkdir(parents=True, exist_ok=True)
    fichier.write_text(json.dumps({'type': 'FeatureCollection', 'features': plans}))
    return plans


# Classes de taille des plans d'eau tests : (min, max) en m².
CLASSES_TESTS = [(1_000, 3_000), (3_000, 10_000), (10_000, 20_000), (20_000, 50_000), (50_000, 300_000)]


def visible_par_satellite(f: Dict, part_min: float = 0.5) -> bool:
    """Le satellite a vu de l'eau sur au moins la moitié du plan d'eau, 20 % du temps.

    `surf_20` (INPE) semble être la surface en eau au moins 20 % du temps sur 2017-2022 :
    0 pour une mare sous les arbres ou presque toujours à sec.
    """
    p = f['properties']
    return bool(p.get('superficie')) and (p.get('surf_20') or 0) >= part_min * p['superficie']


def choisir_plans_tests(plans: Sequence[Dict], dans_bbox=None) -> List[Dict]:
    """Un plan d'eau par classe de taille : retenue ou mare, visible par le satellite.

    Choix reproductible : dans chaque classe, la plus grande surface, puis l'identifiant.
    `dans_bbox(feature)` permet d'exiger que le plan d'eau soit couvert par une dalle Sentinel-2.
    """
    tests = []
    for lo, hi in CLASSES_TESTS:
        cands = [f for f in plans
                 if lo <= (f['properties']['superficie'] or 0) < hi
                 and f['properties']['nature'] in ('Retenue', 'Mare')
                 and visible_par_satellite(f)
                 and (dans_bbox is None or dans_bbox(f))]
        if cands:
            cands.sort(key=lambda f: (-f['properties']['superficie'], f['id']))
            tests.append(cands[len(cands) // 2])  # taille médiane de la classe, pas l'extrême
    return tests
