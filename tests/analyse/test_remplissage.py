import pytest

from souleau.analyse import config
from souleau.analyse.remplissage import couleur, fourchette_taux, statut_appli, taux_remplissage


def test_pleine_et_vide():
    assert taux_remplissage(1000, 1000) == 1.0
    assert taux_remplissage(0, 1000) == 0.0


def test_moitie_de_surface_donne_25_a_35_pourcent():
    # Règle du projet : 50 % de surface ≈ 25-35 % du volume.
    f = fourchette_taux(500, 1000)
    assert f.bas == pytest.approx(0.25)          # k = 2
    assert f.haut == pytest.approx(0.3536, abs=1e-3)  # k = 1,5
    assert f.bas < f.taux < f.haut


def test_debordement_plafonne_a_100():
    assert taux_remplissage(1200, 1000) == 1.0


def test_surface_inconnue():
    assert taux_remplissage(None, 1000) is None
    assert fourchette_taux(None, 1000) is None


@pytest.mark.parametrize('jour, pleine, k', [(10, 0, 1.75), (10, -5, 1.75), (-1, 1000, 1.75), (10, 1000, 0)])
def test_entrees_invalides(jour, pleine, k):
    with pytest.raises(ValueError):
        taux_remplissage(jour, pleine, k)


@pytest.mark.parametrize('taux, attendu', [
    (1.0, 'vert'), (0.60, 'vert'), (0.5999, 'orange'), (0.25, 'orange'),
    (0.2499, 'rouge'), (0.0, 'rouge'),
])
def test_seuils_de_couleur(taux, attendu):
    assert couleur(taux, age_jours=3) == attendu


def test_gris_si_inconnu_ou_trop_vieux():
    assert couleur(None, 3) == 'gris'
    assert couleur(0.8, None) == 'gris'
    assert couleur(0.8, config.AGE_MAX_JOURS) == 'vert'
    assert couleur(0.8, config.AGE_MAX_JOURS + 1) == 'gris'


def test_age_negatif_refuse():
    with pytest.raises(ValueError):
        couleur(0.5, -1)


def test_statut_appli():
    assert [statut_appli(c) for c in ('vert', 'orange', 'rouge', 'gris')] == ['full', 'low', 'dry', 'unk']
