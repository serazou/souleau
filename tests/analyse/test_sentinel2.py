from datetime import datetime, timedelta

import numpy as np
import pytest

from souleau.analyse import config
from souleau.analyse import sentinel2 as s2
from souleau.analyse.inpe import _plan, choisir_plans_tests, visible_par_satellite

T = datetime(2026, 7, 1)


def test_lire_listing():
    xml = ('<ListBucketResult><Prefix>sentinel-s2-l2a-cogs/31/T/CM/2026/8/</Prefix>'
           '<CommonPrefixes><Prefix>sentinel-s2-l2a-cogs/31/T/CM/2026/8/S2A_31TCM_20260802_1_L2A/</Prefix></CommonPrefixes>'
           '<CommonPrefixes><Prefix>sentinel-s2-l2a-cogs/31/T/CM/2026/8/S2B_31TCM_20260807_0_L2A/</Prefix></CommonPrefixes>'
           '</ListBucketResult>')
    assert [p.split('/')[-2] for p in s2.lire_listing(xml)] == ['S2A_31TCM_20260802_1_L2A', 'S2B_31TCM_20260807_0_L2A']


def test_prefixe_tuile():
    assert s2._prefixe('31TCM', 2026, 4) == 'sentinel-s2-l2a-cogs/31/T/CM/2026/4/'


def _item(offset=-0.1):
    a = lambda b: {'href': f'https://x/{b}.tif', 'raster:bands': [{'scale': 0.0001, 'offset': offset}]}
    return {'id': 'S2A_31TCM_20260802_1_L2A',
            'properties': {'datetime': '2026-08-02T10:58:42.655000Z', 'eo:cloud_cover': 12.5, 'proj:epsg': 32631},
            'assets': {'green': a('B03'), 'nir': a('B08'), 'swir16': a('B11'),
                       'scl': {'href': 'https://x/SCL.tif', 'raster:bands': [{}]}}}


def test_decalage_de_la_fiche_ignore_par_defaut():
    # Les COG ont déjà retiré le décalage : l'appliquer rendrait l'eau négative.
    p = s2.produit_depuis_item(_item())
    assert p.decalage['vert'] == 0.0 and p.echelle['vert'] == 0.0001
    assert p.date.date().isoformat() == '2026-08-02' and p.nuages == 12.5 and p.epsg == 32631


def test_decalage_applique_si_demande(monkeypatch):
    monkeypatch.setattr(config, 'S2_APPLIQUER_DECALAGE', True)
    assert s2.produit_depuis_item(_item()).decalage['vert'] == -0.1


def test_reflectance_et_pas_de_donnee():
    r = s2.reflectance(np.array([0, 1000, 2500], dtype='uint16'), 0.0001, 0.0)
    assert np.isnan(r[0]) and r[1] == pytest.approx(0.1) and r[2] == pytest.approx(0.25)


def test_masque_eau():
    # Eau : vert 0,06, PIR 0,02, MIR 0,01. Herbe : vert 0,08, PIR 0,35, MIR 0,20.
    vert, pir, mir = (np.array(x, dtype='float32') for x in ([0.06, 0.08], [0.02, 0.35], [0.01, 0.20]))
    assert s2.masque_eau(vert, pir, mir).tolist() == [True, False]


def test_compter_et_surface():
    contour = np.array([[1, 1, 1, 1], [1, 1, 1, 1], [0, 0, 0, 0]], dtype='uint8')
    eau = np.array([[1, 1, 0, 0], [1, 1, 0, 0], [1, 1, 1, 1]], dtype=bool)
    masque = np.array([[0, 0, 0, 1], [0, 0, 0, 0], [0, 0, 0, 0]], dtype=bool)
    n, nm, ne = s2.compter(contour, eau, masque)
    assert (n, nm, ne) == (8, 1, 4)
    m = s2.Mesure('P', T, 'x', n, nm, ne)
    assert m.utilisable
    # 4 pixels d'eau sur 7 visibles, rapportés aux 8 pixels du contour.
    assert m.surface_eau_m2 == pytest.approx(4 / 7 * 8 * 100)


def test_mesure_trop_masquee_inutilisable():
    m = s2.Mesure('P', T, 'x', 10, 3, 5)
    assert not m.utilisable and m.surface_eau_m2 is None


def test_meilleure_par_jour():
    a = s2.Mesure('P', T, 'a', 10, 2, 5)
    b = s2.Mesure('P', T + timedelta(hours=1), 'b', 10, 0, 6)
    c = s2.Mesure('P', T + timedelta(days=3), 'c', 10, 0, 6)
    assert [m.produit for m in s2.meilleure_par_jour([a, b, c])] == ['b', 'c']


def test_aberrantes_creux_isole():
    serie = [900, 880, 870, 0, 860, 850, None, 840]
    assert s2.aberrantes(serie, 1000) == [False, False, False, True, False, False, False, False]


def test_aberrantes_baisse_reguliere_conservee():
    serie = [1000 - 40 * i for i in range(15)]  # 4 points de moins à chaque passage
    assert not any(s2.aberrantes(serie, 1000))


def _f(i, sup, surf20, nature='Retenue'):
    return {'id': f'P{i}', 'properties': {'superficie': sup, 'surf_20': surf20, 'nature': nature}}


def test_visible_par_satellite():
    assert visible_par_satellite(_f(1, 10000, 6000))
    assert not visible_par_satellite(_f(1, 10000, 0))


def test_choisir_plans_tests_un_par_classe():
    plans = [_f(1, 2000, 1500), _f(2, 2500, 0), _f(3, 8000, 7000), _f(4, 8000, 7000, 'Réservoir-bassin'),
             _f(5, 60000, 50000), _f(6, 400, 400)]
    ids = [f['id'] for f in choisir_plans_tests(plans)]
    assert ids == ['P1', 'P3', 'P5']


def test_plan_inpe_sans_altitude():
    f = {'geometry': {'type': 'MultiPolygon', 'coordinates': [[[[0.6, 46.1, 167], [0.7, 46.1, 167], [0.6, 46.2, 167]]]]},
         'properties': {'id': 'PLANINPE1', 'superficie': 1000, 'nature': 'Mare',
                        'insee_com': '[{"insee": "86289", "nom": "Le Vigeant"}]'}}
    p = _plan(f)
    assert p['geometry']['coordinates'][0][0][0] == [0.6, 46.1]
    assert p['properties']['commune'] == 'Le Vigeant' and p['id'] == 'PLANINPE1'


def test_eau_couverte():
    # Eau libre ; eau sous végétation flottante (PIR haut, MIR bas) ; prairie ; vase sèche.
    vert = np.array([0.06, 0.05, 0.08, 0.10], dtype='float32')
    pir = np.array([0.02, 0.20, 0.35, 0.18], dtype='float32')
    mir = np.array([0.01, 0.07, 0.20, 0.16], dtype='float32')
    assert s2.masque_eau(vert, pir, mir).tolist() == [True, False, False, False]
    assert s2.masque_eau_couverte(vert, pir, mir).tolist() == [False, True, False, False]


def test_part_couverte():
    m = s2.Mesure('P', T, 'x', 10, 0, 8, 6)
    assert m.part_couverte == pytest.approx(0.75)
    assert s2.Mesure('P', T, 'x', 10, 0, 0).part_couverte == 0.0
