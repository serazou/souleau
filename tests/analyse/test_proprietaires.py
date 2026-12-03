"""Statut foncier : identifiants de parcelle, parts sous le contour, statut dominant."""
import pytest

from souleau.analyse.proprietaires import idu, parts_par_parcelle, statut


def carre(x0, y0, x1, y1):
    return {'type': 'Polygon', 'coordinates': [[(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]]}


def test_idu_comme_parcellaire_express():
    # fichier DGFiP : section « B » précédée d'un espace, préfixe vide
    assert idu('86', '001', '', ' B', '0318') == '860010000B0318'
    assert idu('86', '077', '', 'ZO', '188') == '86077000ZO0188'


def test_parts_sous_le_contour():
    plan = carre(0, 0, 100, 100)
    parcelles = [('A', carre(0, 0, 75, 100)), ('B', carre(75, 0, 200, 100))]
    parts = parts_par_parcelle(plan, parcelles)
    assert parts['A'] == pytest.approx(0.75, abs=0.02)
    assert parts['B'] == pytest.approx(0.25, abs=0.02)
    assert '' not in parts


PM = {'P1': ('4', 'COM', 'COMMUNE DE CIVAUX'), 'P2': ('0', 'GAEC', 'GAEC DES ETANGS')}


def test_statut_public():
    s = statut({'P1': 0.8, 'X': 0.2}, PM)  # X : absente du fichier, donc particulier
    assert s['statut'] == 'public' and s['proprietaire'] == 'COMMUNE DE CIVAUX'
    assert s['part'] == pytest.approx(0.8) and s['mixte']


def test_statut_particulier():
    s = statut({'X': 0.9, 'P2': 0.1}, PM)
    assert s['statut'] == 'particulier' and s['proprietaire'] == ''
    assert not s['mixte']


def test_statut_personne_morale():
    s = statut({'P2': 1.0}, PM)
    assert s['statut'] == 'prive_pm' and s['forme'] == 'GAEC'


def test_sans_cadastre():
    assert statut({'': 1.0}, PM)['statut'] == ''
