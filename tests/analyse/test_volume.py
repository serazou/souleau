import pytest

from souleau.analyse import config
from souleau.analyse.volume import (Capacite, ajuster_berges, capacite_berges, capacite_declaration,
                            capacite_lidar_sec, capacite_loi_generique, meilleure_capacite,
                            volume_du_jour)


def cone(z, z0=100.0, c=3000.0, m=2.0):
    return c * (z - z0) ** m


def test_lidar_sec_cone():
    # Cône de 2 m de profondeur : V = A * h / 3.
    zs = [100 + i * 0.01 for i in range(201)]
    cap = capacite_lidar_sec(zs, [cone(z) for z in zs])
    assert cap.volume_m3 == pytest.approx(cone(102) * 2 / 3, rel=1e-3)
    assert cap.source == 'lidar_sec' and cap.incertitude == config.INCERTITUDE['lidar_sec']


def test_lidar_sec_entrees_invalides():
    with pytest.raises(ValueError):
        capacite_lidar_sec([1, 1], [0, 5])
    with pytest.raises(ValueError):
        capacite_lidar_sec([1], [5])


def test_declaration_volume_connu():
    assert capacite_declaration(1000, volume_m3=1500).volume_m3 == 1500


@pytest.mark.parametrize('k, part', [(1.5, 1 / 3), (2.0, 1 / 2)])
def test_declaration_profondeur_cone_et_paraboloide(k, part):
    assert capacite_declaration(1000, profondeur_max_m=3, k=k).volume_m3 == pytest.approx(3000 * part)


def test_declaration_vide_refusee():
    with pytest.raises(ValueError):
        capacite_declaration(1000)


@pytest.mark.parametrize('m', [1.0, 1.5, 2.0])
def test_berges_retrouvent_le_fond(m):
    # On ne voit que le haut des berges (z de 101,5 à 102), le fond est à 100.
    zs = [101.5 + i * 0.1 for i in range(6)]
    a = ajuster_berges(zs, [cone(z, m=m) for z in zs])
    assert a.z_fond == pytest.approx(100.0, abs=0.05)
    assert a.m == pytest.approx(m, rel=0.05)
    cap = capacite_berges(zs, [cone(z, m=m) for z in zs], z_plein=102)
    assert cap.volume_m3 == pytest.approx(cone(102, m=m) * 2 / (m + 1), rel=0.05)
    assert cap.k == pytest.approx(1 + 1 / m, rel=0.05)


def test_berges_trop_peu_de_points():
    with pytest.raises(ValueError):
        ajuster_berges([1, 2, 3], [1, 2, 3])


def test_loi_generique_profondeur_moyenne_plausible():
    for surface, h_attendue in [(1000, 1.0), (50000, 2.5)]:
        v = capacite_loi_generique(surface).volume_m3
        assert v / surface == pytest.approx(h_attendue, rel=0.02)


def test_meilleure_capacite():
    caps = [capacite_loi_generique(1000), capacite_declaration(1000, volume_m3=900)]
    assert meilleure_capacite(caps).source == 'declaration'


def test_volume_du_jour_k_generique():
    cap = Capacite(1000, 0.20, 'declaration')
    v = volume_du_jour(cap, 500, 1000)
    assert v.taux == pytest.approx(0.5 ** 1.75)
    assert v.volume_m3 == pytest.approx(1000 * 0.5 ** 1.75)
    assert v.bas_m3 < v.volume_m3 < v.haut_m3
    assert v.incertitude > 0.20  # la forme de la cuvette ajoute de l'incertitude


def test_volume_du_jour_k_propre_a_la_reserve():
    cap = Capacite(1000, 0.30, 'berges', k=2.0)
    v = volume_du_jour(cap, 500, 1000)
    assert v.volume_m3 == pytest.approx(250)
    assert v.incertitude == pytest.approx(0.30)


def test_volume_du_jour_inconnu():
    assert volume_du_jour(Capacite(1000, 0.2, 'declaration'), None, 1000) is None


def test_berges_robustes_au_bruit():
    # 3 % de bruit sur les surfaces LiDAR : erreur médiane sur le volume < 15 %.
    import random
    rnd = random.Random(1)
    zs = [101.5 + i * 0.1 for i in range(6)]
    erreurs = []
    for _ in range(100):
        surf = [cone(z, m=1.5) * (1 + rnd.gauss(0, 0.03)) for z in zs]
        v = capacite_berges(zs, surf, z_plein=102).volume_m3
        erreurs.append(abs(v / (cone(102, m=1.5) * 2 / 2.5) - 1))
    erreurs.sort()
    assert erreurs[50] < 0.15
