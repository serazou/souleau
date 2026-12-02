"""Surface plein bord de chaque plan d'eau, à partir des surfaces observées.

Plein bord = centile haut (95e) des surfaces en eau propres (utilisables, non
aberrantes) sur toutes les saisons disponibles, plafonné à la surface INPE.
Avec trop peu de mesures : surface en eau INPE `surf_20`, sinon surface INPE,
marquée comme moins fiable.
"""
from dataclasses import dataclass
from typing import Dict, Optional, Sequence

from . import config


@dataclass(frozen=True)
class PleinBord:
    plan_id: str
    surface_m2: Optional[float]
    source: str          # 'observee', 'inpe_surf_20', 'inpe_contour', 'jamais_vue'
    mesures: int         # nombre de mesures propres utilisées
    superficie_inpe_m2: float


def centile(valeurs: Sequence[float], q: float) -> float:
    """Centile par interpolation linéaire (q de 0 à 100)."""
    v = sorted(valeurs)
    if not v:
        raise ValueError('aucune valeur')
    pos = (len(v) - 1) * q / 100
    i = int(pos)
    if i + 1 >= len(v):
        return v[-1]
    return v[i] + (v[i + 1] - v[i]) * (pos - i)


def plein_bord(plan_id: str, proprietes: Dict, surfaces_propres: Sequence[float]) -> PleinBord:
    sup = float(proprietes['superficie'])
    n = len(surfaces_propres)
    if n >= config.PLEIN_BORD_MESURES_MIN:
        s = min(centile(surfaces_propres, config.PLEIN_BORD_CENTILE), sup)
        if s <= 0:
            return PleinBord(plan_id, None, 'jamais_vue', n, sup)
        return PleinBord(plan_id, s, 'observee', n, sup)
    s20 = proprietes.get('surf_20') or 0
    if s20 > 0:
        return PleinBord(plan_id, float(min(s20, sup)), 'inpe_surf_20', n, sup)
    return PleinBord(plan_id, sup, 'inpe_contour', n, sup)
