"""Étape 2 : courbe surface-volume, ou comment passer d'une surface à des m³.

Modèle de cuvette commun à toutes les méthodes (Hayashi & van der Kamp, 2000) :
la surface croît comme A = c * (z - z_fond) ** m. Alors
    V(z) = A(z) * (z - z_fond) / (m + 1)   et   V / V_plein = (A / A_plein) ** k,
avec k = 1 + 1/m. Un cône donne m = 2 (k = 1,5), un paraboloïde m = 1 (k = 2) :
c'est la fourchette de l'étape 1.

Quatre façons d'obtenir la capacité (volume plein bord), de la plus précise à la
moins précise :
  - 'lidar_sec'     : courbe complète du MNT LiDAR, mare à sec le jour du vol ;
  - 'declaration'   : volume connu ou profondeur maximale déclarée par l'agriculteur ;
  - 'berges'        : berges LiDAR au-dessus de l'eau, prolongées sous l'eau ;
  - 'loi_generique' : V = a * A ** b, quand on n'a rien d'autre.
"""
import math
from dataclasses import dataclass
from typing import Optional, Sequence

from . import config
from .remplissage import taux_remplissage


@dataclass(frozen=True)
class Capacite:
    """Volume plein bord d'une réserve et d'où il vient."""
    volume_m3: float
    incertitude: float           # écart relatif (0,30 = ±30 %)
    source: str                  # clé de config.INCERTITUDE
    k: Optional[float] = None    # exposant propre à la réserve, si la méthode le donne


def _k_depuis_m(m: float) -> float:
    return 1 + 1 / m


def _m_depuis_k(k: float) -> float:
    return 1 / (k - 1)


# --- Les quatre méthodes ----------------------------------------------------

def capacite_lidar_sec(altitudes: Sequence[float], surfaces: Sequence[float]) -> Capacite:
    """Capacité depuis la courbe surface-altitude complète d'une mare vue à sec.

    `altitudes` croissantes, du fond au plein bord ; `surfaces` en m² à chaque altitude.
    Intégration par trapèzes : V = somme de A * dz.
    """
    if len(altitudes) != len(surfaces) or len(altitudes) < 2:
        raise ValueError('il faut au moins deux couples (altitude, surface)')
    if any(b <= a for a, b in zip(altitudes, altitudes[1:])):
        raise ValueError('altitudes non strictement croissantes')
    if any(s < 0 for s in surfaces):
        raise ValueError('surface négative')
    v = sum((surfaces[i] + surfaces[i + 1]) / 2 * (altitudes[i + 1] - altitudes[i])
            for i in range(len(altitudes) - 1))
    return Capacite(v, config.INCERTITUDE['lidar_sec'], 'lidar_sec')


def capacite_declaration(surface_pleine: float, volume_m3: Optional[float] = None,
                         profondeur_max_m: Optional[float] = None,
                         k: float = config.K_DEFAUT) -> Capacite:
    """Capacité déclarée par l'agriculteur : volume connu, sinon profondeur maximale.

    Avec la profondeur h seule : V = A * h / (m + 1) = A * h * (k - 1) / k
    (un tiers de A·h pour un cône, la moitié pour un paraboloïde).
    """
    if volume_m3 is not None:
        if volume_m3 <= 0:
            raise ValueError('volume déclaré nul ou négatif')
        return Capacite(volume_m3, config.INCERTITUDE['declaration'], 'declaration')
    if profondeur_max_m is None or profondeur_max_m <= 0:
        raise ValueError('il faut un volume ou une profondeur maximale positive')
    if surface_pleine <= 0:
        raise ValueError('surface plein bord nulle ou négative')
    v = surface_pleine * profondeur_max_m * (k - 1) / k
    return Capacite(v, config.INCERTITUDE['declaration'], 'declaration')


@dataclass(frozen=True)
class AjustementBerges:
    c: float
    z_fond: float
    m: float
    erreur_rel: float  # écart quadratique moyen relatif sur les surfaces

    def surface(self, z: float) -> float:
        return self.c * max(z - self.z_fond, 0.0) ** self.m

    def volume(self, z: float) -> float:
        return self.surface(z) * max(z - self.z_fond, 0.0) / (self.m + 1)


def ajuster_berges(altitudes: Sequence[float], surfaces: Sequence[float]) -> AjustementBerges:
    """Ajuste A = c * (z - z_fond) ** m sur les berges émergées.

    Pour chaque fond candidat (sous la plus basse altitude), régression linéaire de
    ln A sur ln(z - z_fond), avec m borné entre BERGES_M_MIN et BERGES_M_MAX ;
    on garde le fond qui colle le mieux aux surfaces.
    """
    if len(altitudes) != len(surfaces) or len(altitudes) < config.BERGES_POINTS_MIN:
        raise ValueError(f'il faut au moins {config.BERGES_POINTS_MIN} couples (altitude, surface)')
    if any(s <= 0 for s in surfaces):
        raise ValueError('surfaces strictement positives attendues')
    z_bas = min(altitudes)
    lnA = [math.log(s) for s in surfaces]
    meilleur = None
    n_pas = int(config.BERGES_FOND_MAX_M / config.BERGES_PAS_M)
    for i in range(1, n_pas + 1):
        z0 = z_bas - i * config.BERGES_PAS_M
        x = [math.log(z - z0) for z in altitudes]
        mx, my = sum(x) / len(x), sum(lnA) / len(lnA)
        sxx = sum((xi - mx) ** 2 for xi in x)
        if sxx == 0:
            continue
        m = sum((xi - mx) * (yi - my) for xi, yi in zip(x, lnA)) / sxx
        m = min(max(m, config.BERGES_M_MIN), config.BERGES_M_MAX)
        c = math.exp(my - m * mx)
        err = math.sqrt(sum((c * (z - z0) ** m / s - 1) ** 2
                            for z, s in zip(altitudes, surfaces)) / len(surfaces))
        if meilleur is None or err < meilleur.erreur_rel:
            meilleur = AjustementBerges(c, z0, m, err)
    if meilleur is None:
        raise ValueError("impossible d'ajuster une cuvette sur ces berges")
    return meilleur


def capacite_berges(altitudes: Sequence[float], surfaces: Sequence[float],
                    z_plein: float) -> Capacite:
    """Capacité en prolongeant sous l'eau la forme des berges LiDAR."""
    a = ajuster_berges(altitudes, surfaces)
    return Capacite(a.volume(z_plein), config.INCERTITUDE['berges'], 'berges', k=_k_depuis_m(a.m))


def capacite_loi_generique(surface_pleine: float) -> Capacite:
    """Capacité par la loi générique V = a * A ** b (voir config : coefficients provisoires)."""
    if surface_pleine <= 0:
        raise ValueError('surface plein bord nulle ou négative')
    v = config.LOI_A * surface_pleine ** config.LOI_B
    return Capacite(v, config.INCERTITUDE['loi_generique'], 'loi_generique')


def capacite_inpe(volume_m3: float) -> Capacite:
    """Volume donné par l'Inventaire national des plans d'eau (champ vol_ou_cla)."""
    if volume_m3 is None or volume_m3 <= 0:
        raise ValueError('volume INPE absent ou nul')
    return Capacite(float(volume_m3), config.INCERTITUDE['inpe'], 'inpe')


# --- Choix et volume du jour -------------------------------------------------

def meilleure_capacite(capacites: Sequence[Capacite]) -> Capacite:
    """La capacité la plus précise (incertitude la plus faible)."""
    if not capacites:
        raise ValueError('aucune capacité disponible')
    return min(capacites, key=lambda c: c.incertitude)


@dataclass(frozen=True)
class VolumeJour:
    volume_m3: float
    bas_m3: float
    haut_m3: float
    taux: float
    incertitude: float  # écart relatif combiné (capacité et forme de la cuvette)
    source: str


def volume_du_jour(capacite: Capacite, surface_jour: Optional[float],
                   surface_pleine: float) -> Optional[VolumeJour]:
    """Volume restant à partir de la surface en eau du jour.

    L'incertitude combine celle de la capacité et celle de l'exposant k
    (k propre à la réserve s'il est connu, sinon fourchette 1,5 à 2).
    """
    if surface_jour is None:
        return None
    if capacite.k is not None:
        k = capacite.k
        taux = bas_t = haut_t = taux_remplissage(surface_jour, surface_pleine, k)
    else:
        taux = taux_remplissage(surface_jour, surface_pleine, config.K_DEFAUT)
        bas_t = taux_remplissage(surface_jour, surface_pleine, config.K_MAX)
        haut_t = taux_remplissage(surface_jour, surface_pleine, config.K_MIN)
    inc_forme = (haut_t - bas_t) / 2 / taux if taux > 0 else 0.0
    inc = math.hypot(capacite.incertitude, inc_forme)
    v = capacite.volume_m3 * taux
    return VolumeJour(v, v * max(0.0, 1 - inc), v * (1 + inc), taux, inc, capacite.source)
