"""Département entier : contour, répartition entre dalles Sentinel-2, lecture par blocs."""
from souleau.analyse.inpe import centre, dans_contour, anneaux
from souleau.analyse.sentinel2 import par_blocs
from souleau.analyse.surfaces import repartir


def carre(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]


def test_dans_contour_avec_trou():
    rings = anneaux({'type': 'Polygon', 'coordinates': [carre(0, 0, 10, 10), carre(4, 4, 6, 6)]})
    assert dans_contour(1, 1, rings)
    assert not dans_contour(5, 5, rings)   # dans le trou
    assert not dans_contour(11, 5, rings)


def test_dans_contour_multipolygone():
    rings = anneaux({'type': 'MultiPolygon', 'coordinates': [[carre(0, 0, 1, 1)], [carre(5, 5, 6, 6)]]})
    assert dans_contour(5.5, 5.5, rings) and not dans_contour(3, 3, rings)


def test_centre():
    f = {'geometry': {'type': 'Polygon', 'coordinates': [carre(0, 0, 2, 2)[:-1]]}}
    assert centre(f) == (1, 1)


def test_repartir_premiere_dalle():
    plans = [{'id': 'a', 'x': 1}, {'id': 'b', 'x': 5}, {'id': 'c', 'x': 9}]
    emprises = [lambda f: f['x'] < 6, lambda f: f['x'] > 4]
    out = repartir(plans, emprises)
    assert [f['id'] for f in out[0]] == ['a', 'b']   # b est dans les deux : la première l'emporte
    assert [f['id'] for f in out[1]] == ['c']


def test_par_blocs():
    g = [('a', None, (100, 100, 200, 200)), ('b', None, (9000, 100, 9500, 300)),
         ('c', None, (15000, 100, 15200, 300))]
    blocs = par_blocs(g, 10_000)
    assert sorted(len(b) for b in blocs) == [1, 2]
