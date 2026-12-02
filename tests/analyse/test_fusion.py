from datetime import datetime, timedelta

import pytest

from souleau.analyse import config
from souleau.analyse.fusion import fusionner, obs_pompier, obs_satellite, obs_sms, sigma_vieilli
from souleau.analyse.volume import Capacite

T = datetime(2026, 8, 15, 12, 0)


def jours(n):
    return T - timedelta(days=n)


def test_aucune_observation_donne_gris():
    e = fusionner([], T)
    assert (e.couleur, e.statut, e.mode, e.taux) == ('gris', 'unk', 'aucune', None)


def test_observations_trop_vieilles_ignorees():
    e = fusionner([obs_satellite(jours(31), 1000, 1000)], T)
    assert e.couleur == 'gris'


def test_observation_future_refusee():
    with pytest.raises(ValueError):
        fusionner([obs_sms(T + timedelta(days=1), 1)], T)


def test_satellite_seul():
    e = fusionner([obs_satellite(jours(2), 1000, 1000)], T)
    assert e.mode == 'ponderee' and e.taux == pytest.approx(1.0)
    assert e.couleur == 'vert' and e.sources == ['satellite']


def test_satellite_moitie_surface():
    o = obs_satellite(jours(0), 500, 1000)
    assert o.taux == pytest.approx(0.5 ** 1.75)
    assert o.sigma > config.SIGMA_TAUX_MIN


def test_satellite_k_connu_plus_precis():
    assert obs_satellite(T, 500, 1000, k=2.0).sigma < obs_satellite(T, 500, 1000).sigma


def test_sms_recent_l_emporte_sur_satellite():
    obs = [obs_satellite(jours(1), 1000, 1000), obs_sms(jours(10), 3)]
    e = fusionner(obs, T)
    assert e.mode == 'sms' and e.taux == pytest.approx(0.10) and e.couleur == 'rouge'


def test_sms_ancien_ne_l_emporte_plus():
    obs = [obs_satellite(jours(1), 1000, 1000), obs_sms(jours(20), 3)]
    e = fusionner(obs, T)
    assert e.mode == 'ponderee'
    assert 0.10 < e.taux < 1.0
    # Satellite : écart type 0,18 ; SMS vieilli de 20 j : 0,32 -> poids environ 3 contre 1.
    assert e.taux == pytest.approx(0.79, abs=0.02)


def test_pompier_recent_l_emporte_sur_sms():
    obs = [obs_sms(jours(1), 1), obs_pompier(T - timedelta(hours=20), 0.0)]
    e = fusionner(obs, T)
    assert e.mode == 'pompier' and e.taux == 0.0 and e.couleur == 'rouge'


def test_pompier_de_plus_de_48h_ne_l_emporte_plus():
    obs = [obs_sms(jours(1), 1), obs_pompier(T - timedelta(hours=50), 0.0)]
    assert fusionner(obs, T).mode == 'sms'


def test_le_plus_recent_des_sms_gagne():
    obs = [obs_sms(jours(10), 3), obs_sms(jours(2), 1)]
    assert fusionner(obs, T).taux == pytest.approx(1.0)


def test_vieillissement():
    o = obs_sms(T, 2)
    assert sigma_vieilli(o, T) == pytest.approx(o.sigma)
    assert sigma_vieilli(o, T + timedelta(days=20)) > o.sigma


def test_moyenne_ponderee_favorise_le_recent():
    # Deux mesures également précises : la plus récente pèse plus.
    vieux, recent = obs_pompier(jours(25), 0.9), obs_pompier(jours(5), 0.3)
    e = fusionner([vieux, recent], T)
    assert e.mode == 'ponderee'
    assert 0.3 < e.taux < 0.6


def test_volume_et_fourchette():
    cap = Capacite(2000, 0.20, 'declaration')
    e = fusionner([obs_sms(jours(3), 2)], T, capacite=cap)
    assert e.volume_m3 == pytest.approx(1000)
    assert e.volume_bas_m3 < e.volume_m3 < e.volume_haut_m3
    assert e.capacite_source == 'declaration'


def test_confiance():
    assert fusionner([obs_pompier(T, 0.5)], T).confiance == 'haute'
    assert fusionner([obs_sms(T, 2)], T).confiance == 'faible'


@pytest.mark.parametrize('rep', [0, 4, '1'])
def test_reponse_sms_invalide(rep):
    with pytest.raises(ValueError):
        obs_sms(T, rep)


def test_eau_couverte_moins_fiable():
    libre = obs_satellite(jours(1), 600, 1000)
    couverte = obs_satellite(jours(1), 600, 1000, part_couverte=1.0)
    assert couverte.taux == libre.taux
    assert couverte.sigma > libre.sigma
    assert couverte.sigma >= config.SIGMA_EAU_COUVERTE


def test_eau_couverte_baisse_la_confiance_et_alerte():
    e_libre = fusionner([obs_satellite(jours(1), 700, 1000, k=2.0)], T)
    e_couv = fusionner([obs_satellite(jours(1), 700, 1000, k=2.0, part_couverte=0.8)], T)
    assert e_libre.confiance == 'moyenne' and not e_libre.eau_couverte
    assert e_couv.confiance == 'faible' and e_couv.eau_couverte


def test_alerte_suit_la_derniere_mesure_satellite():
    obs = [obs_satellite(jours(10), 1000, 1000, part_couverte=0.9), obs_satellite(jours(1), 1000, 1000)]
    assert not fusionner(obs, T).eau_couverte


def test_pas_d_alerte_quand_le_terrain_l_emporte():
    obs = [obs_satellite(jours(1), 1000, 1000, part_couverte=0.9), obs_sms(jours(2), 2)]
    e = fusionner(obs, T)
    assert e.mode == 'sms' and not e.eau_couverte


def test_part_couverte_invalide():
    with pytest.raises(ValueError):
        obs_satellite(T, 500, 1000, part_couverte=1.5)
