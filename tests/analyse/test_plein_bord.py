import pytest

from souleau.analyse.plein_bord import centile, plein_bord


def test_centile():
    assert centile([1, 2, 3, 4, 5], 50) == 3
    assert centile([0, 10], 95) == pytest.approx(9.5)
    assert centile([7], 95) == 7


def test_plein_bord_observe_ignore_un_pic():
    # 19 mesures autour de 30 000 m², un pic à 60 000 (erreur) : le 95e centile reste proche de 30 000.
    surfaces = [30000 - 500 * i for i in range(19)] + [60000]
    pb = plein_bord('P', {'superficie': 70000, 'surf_20': 40000}, surfaces)
    assert pb.source == 'observee' and pb.surface_m2 < 32000 and pb.mesures == 20


def test_plein_bord_plafonne_a_inpe():
    pb = plein_bord('P', {'superficie': 1000}, [1200] * 12)
    assert pb.surface_m2 == 1000


def test_plein_bord_jamais_vue():
    pb = plein_bord('P', {'superficie': 1000}, [0] * 12)
    assert pb.source == 'jamais_vue' and pb.surface_m2 is None


def test_repli_sur_inpe():
    assert plein_bord('P', {'superficie': 1000, 'surf_20': 800}, [500]).source == 'inpe_surf_20'
    pb = plein_bord('P', {'superficie': 1000, 'surf_20': 0}, [])
    assert pb.source == 'inpe_contour' and pb.surface_m2 == 1000
