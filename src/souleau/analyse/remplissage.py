"""Étape 1 : taux de remplissage et couleur d'une réserve.

Le taux se déduit de la surface en eau du jour, sans mesurer la profondeur :
taux ≈ (surface du jour / surface plein bord) ** k, avec k entre 1,5 et 2.
"""
from dataclasses import dataclass
from typing import Optional

from . import config


def taux_remplissage(surface_jour: Optional[float], surface_pleine: float,
                     k: float = config.K_DEFAUT) -> Optional[float]:
    """Part de volume restante (0 à 1), ou None si la surface du jour est inconnue.

    Une surface du jour supérieure à la surface plein bord (débordement,
    contour imprécis) compte comme une réserve pleine.
    """
    if surface_pleine is None or surface_pleine <= 0:
        raise ValueError('surface plein bord manquante ou nulle')
    if k <= 0:
        raise ValueError('exposant k doit être positif')
    if surface_jour is None:
        return None
    if surface_jour < 0:
        raise ValueError('surface du jour négative')
    ratio = min(surface_jour / surface_pleine, 1.0)
    return ratio ** k


@dataclass(frozen=True)
class Fourchette:
    """Taux central et bornes selon l'exposant k (k grand -> taux bas)."""
    taux: float
    bas: float
    haut: float


def fourchette_taux(surface_jour: Optional[float], surface_pleine: float) -> Optional[Fourchette]:
    """Taux central (k par défaut) et fourchette pour k entre K_MIN et K_MAX."""
    taux = taux_remplissage(surface_jour, surface_pleine, config.K_DEFAUT)
    if taux is None:
        return None
    return Fourchette(
        taux=taux,
        bas=taux_remplissage(surface_jour, surface_pleine, config.K_MAX),
        haut=taux_remplissage(surface_jour, surface_pleine, config.K_MIN),
    )


def couleur(taux: Optional[float], age_jours: Optional[float]) -> str:
    """'vert', 'orange', 'rouge' ou 'gris' (inconnu, ou donnée de plus de 30 jours)."""
    if taux is None or age_jours is None or age_jours > config.AGE_MAX_JOURS:
        return 'gris'
    if age_jours < 0:
        raise ValueError('âge négatif : date de mesure dans le futur')
    if taux >= config.SEUIL_VERT:
        return 'vert'
    if taux >= config.SEUIL_ORANGE:
        return 'orange'
    return 'rouge'


def statut_appli(c: str) -> str:
    """Traduit une couleur en statut de l'appli web (full / low / dry / unk)."""
    return config.STATUT[c]
