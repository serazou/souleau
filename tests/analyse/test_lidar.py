"""Étape 5 : cuvette LiDAR sur un MNT synthétique (paraboloïde, eau plane, sol rugueux)."""
import math

import numpy as np
import pytest
from rasterio.transform import from_origin

from souleau.analyse import config, lidar

R, H, Z_FOND = 30.0, 3.0, 100.0   # rayon plein bord, profondeur, altitude du fond
TAILLE = 100.0                    # fenêtre de 100 m, centre (50, 50)


def mnt_paraboloide(z_eau, pente_dehors=0.05, vallee=None, graine=0):
    """Paraboloïde z = fond + H (r/R)², sol au-delà en pente douce, eau plane à z_eau."""
    n = int(TAILLE / lidar.RES)
    c = (np.arange(n) + 0.5) * lidar.RES
    x, y = np.meshgrid(c, TAILLE - c)
    r = np.hypot(x - 50, y - 50)
    sol = np.where(r <= R, Z_FOND + H * (r / R) ** 2, Z_FOND + H + pente_dehors * (r - R))
    if vallee is not None:  # fond de vallée plat, `vallee` m sous le plein bord, au pied de la digue sud
        sol = np.where((y < 50 - R - 3) & (abs(x - 50) < 25), Z_FOND + H - vallee, sol)
    sol = sol + np.random.default_rng(graine).normal(0, 0.01, sol.shape)
    mnt = np.where((sol < z_eau) & (r <= R), z_eau, sol)  # eau plane, comme la triangulation IGN
    return mnt, from_origin(0, TAILLE, lidar.RES, lidar.RES)


def cercle(rayon=R, n=180):
    pts = [(50 + rayon * math.cos(2 * math.pi * i / n), 50 + rayon * math.sin(2 * math.pi * i / n))
           for i in range(n)]
    return {'type': 'Polygon', 'coordinates': [pts + [pts[0]]]}


SP = math.pi * R * R


def test_niveau_et_surface_eau():
    z_eau = Z_FOND + 0.5 * H
    mnt, tr = mnt_paraboloide(z_eau)
    c = lidar.analyser('t', mnt, tr, cercle())
    assert c.z_eau == pytest.approx(z_eau, abs=0.01)
    # surface d'un paraboloïde à mi-hauteur : la moitié du plein bord
    assert c.surface_eau / SP == pytest.approx(0.5 + config.LIDAR_PALIER_M / H, abs=0.05)
    assert c.courbe[-1][1] > SP  # la courbe dépasse le plein bord avant de déborder


def test_capacite_partielle_proche_du_vrai_volume():
    vrai = SP * H / 2  # paraboloïde : V = A h / 2
    mnt, tr = mnt_paraboloide(Z_FOND + 0.2 * H)
    cap = lidar.capacite_lidar(lidar.analyser('t', mnt, tr, cercle()), SP)
    assert cap.source == 'lidar_partiel'
    assert cap.volume_m3 == pytest.approx(vrai, rel=0.10)
    assert cap.k == pytest.approx(2.0, abs=0.15)  # m = 1 : paraboloïde


def test_mare_a_sec():
    mnt, tr = mnt_paraboloide(Z_FOND - 1)  # pas d'eau
    cap = lidar.capacite_lidar(lidar.analyser('t', mnt, tr, cercle()), SP)
    assert cap.source == 'lidar_sec'
    assert cap.volume_m3 == pytest.approx(SP * H / 2, rel=0.10)


def test_digue_quand_pleine():
    mnt, tr = mnt_paraboloide(Z_FOND + H - 0.02, vallee=3.0)
    c = lidar.analyser('t', mnt, tr, cercle(R - 1))
    assert c.surface_eau >= config.LIDAR_PART_PLEIN * SP
    assert c.hauteur_digue == pytest.approx(3.0, abs=0.3)
    cap = lidar.capacite_lidar(c, SP)
    assert cap.source == 'lidar_digue'
    assert cap.volume_m3 == pytest.approx(config.LIDAR_DIGUE_COEF * SP * c.hauteur_digue, rel=1e-6)


def test_pleine_sans_digue_rien():
    mnt, tr = mnt_paraboloide(Z_FOND + H - 0.02)  # plan d'eau creusé, sol plat autour
    assert lidar.capacite_lidar(lidar.analyser('t', mnt, tr, cercle(R - 1)), SP) is None


def test_nom_dalle():
    # dalle IGN nommée par son coin nord-ouest en km
    assert lidar.nom_dalle(520709.3, 6596442.9) == '0520-6597'
