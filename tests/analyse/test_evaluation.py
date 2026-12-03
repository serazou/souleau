"""Étape 7 : outils d'évaluation."""
import numpy as np
import pytest

from souleau.analyse.evaluation import digues, paires, sigma_robuste, terrain


def test_sigma_robuste_retrouve_le_bruit():
    rng = np.random.default_rng(1)
    # deux mesures bruitées à 0,05 du même niveau : l'écart a un écart type de 0,05·√2
    ecarts = rng.normal(0, 0.05, 20000) - rng.normal(0, 0.05, 20000)
    assert sigma_robuste(ecarts) == pytest.approx(0.05, rel=0.05)


def ligne(d, s, ab='0'):
    return {'date': d, 'surface_eau_m2': str(s), 'aberrante': ab, 'pixels_eau': '100', 'pixels_eau_couverte': '0'}


def test_paires_rapprochees_seulement():
    ls = [ligne('2026-06-01', 9000), ligne('2026-06-02', 8000), ligne('2026-06-10', 7000)]
    ps = paires(ls, 10000, 1.75)
    assert len(ps) == 1  # 2 jours au plus
    assert ps[0]['ecart'] == pytest.approx(0.8 ** 1.75 - 0.9 ** 1.75)
    assert ps[0]['propre']


def test_digues():
    lidar = {'a': {'hauteur_digue_m': '3.0'}, 'b': {'hauteur_digue_m': '4.0'}, 'c': {'hauteur_digue_m': '5.5'}}
    inpe = {'a': {'h_digba': 4.0}, 'b': {'h_digba': 5.0}, 'c': {'h_digba': 6.0}, 'd': {'h_digba': 3.0}}
    r = digues(lidar, inpe)
    assert r['n'] == 3 and r['ecart_median_m'] == -1.0


def test_terrain_faux_verts():
    rel = [{'pct_appli': 80, 'pct_terrain': 75},   # vert / vert
           {'pct_appli': 70, 'pct_terrain': 10},   # vert / rouge : faux vert
           {'pct_appli': 40, 'pct_terrain': 30},   # orange / orange
           {'pct_appli': 10, 'pct_terrain': 40}]   # rouge / orange
    r = terrain(rel)
    assert r['n'] == 4
    assert r['bonnes_couleurs'] == 0.5
    assert r['faux_verts'] == 0.5
    assert r['confusion_appli_terrain']['vert']['rouge'] == 1
