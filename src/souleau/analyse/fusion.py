"""Étape 3 : fusion pondérée des observations datées d'une réserve.

Toutes les observations sont ramenées à un taux de remplissage (0 à 1) avec un
écart type. La fusion :
  1. écarte les observations de plus de 30 jours ;
  2. donne la priorité au terrain : un relevé pompier de moins de 48 h, sinon un
     SMS de moins de 15 jours, l'emporte sur le satellite (le plus récent gagne) ;
  3. sinon, fait la moyenne des taux pondérée par 1 / écart type², l'écart type
     grandissant avec l'âge de l'observation ;
  4. convertit en m³ avec la capacité de l'étape 2 et donne la couleur de l'étape 1.
"""
import math
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional, Sequence

from . import config
from .remplissage import couleur, statut_appli, taux_remplissage
from .volume import Capacite


@dataclass(frozen=True)
class Observation:
    date: datetime
    taux: float      # 0 à 1
    sigma: float     # écart type sur le taux, le jour de l'observation
    source: str      # 'satellite', 'sms', 'pompier'
    part_couverte: float = 0.0  # satellite : part de l'eau vue seulement par le critère « eau couverte »


# --- Fabriquer les observations ----------------------------------------------

def obs_satellite(date: datetime, surface_jour: float, surface_pleine: float,
                  k: Optional[float] = None, part_couverte: float = 0.0) -> Observation:
    """Taux déduit de la surface en eau Sentinel-2.

    Écart type : forme de la cuvette (k entre 1,5 et 2, sauf si k est connu),
    erreur sur la surface mesurée (un écart relatif ε sur la surface donne
    environ k·ε sur le taux) et, si une partie de l'eau n'est vue que sous la
    végétation (`part_couverte`, de 0 à 1), incertitude du critère « eau couverte ».
    """
    if not 0 <= part_couverte <= 1:
        raise ValueError('part couverte hors de 0 à 1')
    k_c = k if k is not None else config.K_DEFAUT
    taux = taux_remplissage(surface_jour, surface_pleine, k_c)
    if k is None:
        forme = (taux_remplissage(surface_jour, surface_pleine, config.K_MIN)
                 - taux_remplissage(surface_jour, surface_pleine, config.K_MAX)) / 2
    else:
        forme = 0.0
    mesure = taux * k_c * config.SURFACE_INCERTITUDE
    couverte = config.SIGMA_EAU_COUVERTE * part_couverte
    sigma = max(math.hypot(forme, mesure, couverte), config.SIGMA_TAUX_MIN)
    return Observation(date, taux, sigma, 'satellite', part_couverte)


def obs_sms(date: datetime, reponse: int) -> Observation:
    """Réponse de l'agriculteur : 1 = pleine, 2 = à moitié, 3 = presque vide."""
    if reponse not in config.REPONSES_SMS:
        raise ValueError(f'réponse SMS inattendue : {reponse!r}')
    return Observation(date, config.REPONSES_SMS[reponse], config.SIGMA_TAUX['sms'], 'sms')


def obs_pompier(date: datetime, taux: float) -> Observation:
    """Relevé sur place par un pompier (0 = vide, 1 = pleine)."""
    if not 0 <= taux <= 1:
        raise ValueError('taux hors de 0 à 1')
    return Observation(date, taux, config.SIGMA_TAUX['pompier'], 'pompier')


# --- Fusion -------------------------------------------------------------------

def _age_jours(obs: Observation, maintenant: datetime) -> float:
    return (maintenant - obs.date).total_seconds() / 86400


def sigma_vieilli(obs: Observation, maintenant: datetime) -> float:
    """Écart type de l'observation aujourd'hui : il grandit avec son âge."""
    return math.hypot(obs.sigma, config.VIEILLISSEMENT_PAR_JOUR * _age_jours(obs, maintenant))


@dataclass(frozen=True)
class Etat:
    """Ce que l'appli affiche pour une réserve."""
    taux: Optional[float]
    taux_bas: Optional[float]
    taux_haut: Optional[float]
    sigma: Optional[float]
    confiance: str                     # 'haute', 'moyenne', 'faible', 'inconnue'
    couleur: str                       # 'vert', 'orange', 'rouge', 'gris'
    statut: str                        # 'full', 'low', 'dry', 'unk' (index.html)
    date_ref: Optional[datetime]       # observation la plus récente retenue
    age_jours: Optional[float]
    mode: str                          # 'pompier', 'sms', 'ponderee', 'aucune'
    sources: List[str] = field(default_factory=list)
    volume_m3: Optional[float] = None
    volume_bas_m3: Optional[float] = None
    volume_haut_m3: Optional[float] = None
    capacite_source: Optional[str] = None
    eau_couverte: bool = False         # la dernière mesure satellite retenue est surtout de l'eau couverte :
                                       # l'eau restante est peut-être surestimée


def _confiance(sigma: float) -> str:
    if sigma <= config.CONFIANCE_HAUTE:
        return 'haute'
    if sigma <= config.CONFIANCE_MOYENNE:
        return 'moyenne'
    return 'faible'


def _plus_recente(obs: Sequence[Observation], source: str, age_max_jours: float,
                  maintenant: datetime) -> Optional[Observation]:
    cands = [o for o in obs if o.source == source and _age_jours(o, maintenant) <= age_max_jours]
    return max(cands, key=lambda o: o.date) if cands else None


def fusionner(observations: Sequence[Observation], maintenant: datetime,
              capacite: Optional[Capacite] = None) -> Etat:
    """Taux, volume, confiance et couleur d'une réserve à la date `maintenant`."""
    if any(_age_jours(o, maintenant) < 0 for o in observations):
        raise ValueError('observation datée dans le futur')
    valides = [o for o in observations if _age_jours(o, maintenant) <= config.AGE_MAX_JOURS]
    if not valides:
        return Etat(None, None, None, None, 'inconnue', 'gris', statut_appli('gris'),
                    None, None, 'aucune', capacite_source=capacite.source if capacite else None)

    pompier = _plus_recente(valides, 'pompier', config.RELEVE_POMPIER_PRIORITAIRE_HEURES / 24, maintenant)
    sms = _plus_recente(valides, 'sms', config.SMS_PRIORITAIRE_JOURS, maintenant)
    prioritaire = pompier or sms
    if prioritaire:
        retenues, mode = [prioritaire], prioritaire.source
        taux, sigma = prioritaire.taux, sigma_vieilli(prioritaire, maintenant)
    else:
        retenues, mode = valides, 'ponderee'
        poids = [1 / sigma_vieilli(o, maintenant) ** 2 for o in valides]
        taux = sum(w * o.taux for w, o in zip(poids, valides)) / sum(poids)
        sigma = 1 / math.sqrt(sum(poids))

    bas, haut = max(0.0, taux - sigma), min(1.0, taux + sigma)
    recente = max(retenues, key=lambda o: o.date)
    age = _age_jours(recente, maintenant)
    c = couleur(taux, age)
    etat = dict(taux=taux, taux_bas=bas, taux_haut=haut, sigma=sigma, confiance=_confiance(sigma),
                couleur=c, statut=statut_appli(c), date_ref=recente.date, age_jours=age, mode=mode,
                sources=sorted({o.source for o in retenues}))
    sat = [o for o in retenues if o.source == 'satellite']
    if sat:
        etat['eau_couverte'] = max(sat, key=lambda o: o.date).part_couverte >= config.ALERTE_EAU_COUVERTE
    if capacite:
        etat.update(volume_m3=capacite.volume_m3 * taux,
                    volume_bas_m3=capacite.volume_m3 * (1 - capacite.incertitude) * bas,
                    volume_haut_m3=capacite.volume_m3 * (1 + capacite.incertitude) * haut,
                    capacite_source=capacite.source)
    return Etat(**etat)
