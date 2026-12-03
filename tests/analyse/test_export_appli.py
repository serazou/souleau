import pytest

from souleau.analyse.export_appli import capacite, id_appli, nom_inpe, plus_grand_anneau, simplifier


def test_id_appli():
    assert id_appli('PLANINPE0000002329544412') == 'I2329544412'


def test_nom_inpe():
    assert nom_inpe({'id': 'PLANINPE01', 'nature': 'Retenue', 'nom_p_eau': '{"toponyme": "Étang de Villedon"}'}) == 'Étang de Villedon'
    assert nom_inpe({'id': 'PLANINPE0000002329544412', 'nature': 'Mare', 'nom_p_eau': None}) == 'Mare 44412'


def test_capacite_inpe_prioritaire():
    c = capacite({'superficie': 30000, 'vol_ou_cla': 60000}, 28000)
    assert c.source == 'inpe' and c.volume_m3 == 60000
    assert capacite({'superficie': 30000, 'vol_ou_cla': None}, 28000).source == 'loi_generique'


def test_simplifier_garde_la_forme():
    # Carré de 100 m avec des points intermédiaires alignés : ils disparaissent.
    d = 100 / 111320 / 0.69
    carre = [[0, 0], [d / 2, 0], [d, 0], [d, d], [0, d], [0, 0]]
    s = simplifier(carre, 4.0)
    assert len(s) < len(carre) and s[0] == [0, 0] and [d, d] in s


def test_plus_grand_anneau():
    petit = [[0, 0], [1, 0], [1, 1], [0, 0]]
    grand = [[0, 0], [5, 0], [5, 5], [0, 0]]
    g = {'type': 'MultiPolygon', 'coordinates': [[petit], [grand]]}
    assert plus_grand_anneau(g) == grand
