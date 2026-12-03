"""Étape 7 : évaluation sans vérité terrain (répétabilité, cohérence avec des sources indépendantes).

    uv run souleau-evaluation 86

Écrit data/analyse/evaluation_<code>.json. Quatre contrôles :
  1. répétabilité : deux mesures à 2 jours au plus d'écart (le niveau bouge peu) ;
  2. INPE surf_20 / surf_80 (surfaces en eau 20 % / 80 % du temps, 2017-2022) contre nos
     centiles 80 / 20 de 2025-2026 ;
  3. hauteur de digue LiDAR (étape 5) contre la hauteur de digue INPE (h_digba) ;
  4. sécheresse : part de ruisseaux à sec du réseau ONDE (Hub'Eau) contre le niveau
     médian des plans d'eau à chaque campagne.
Plus `terrain(releves)` pour noter l'appli quand les relevés de la tournée seront saisis.
"""
import argparse
import calendar
import csv
import glob
import gzip
import json
import math
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import numpy as np

from . import config
from .fusion import obs_satellite
from .remplissage import couleur, taux_remplissage
from .reseau import json_distant

RACINE = Path(__file__).resolve().parents[3]
ANALYSE = RACINE / 'data' / 'analyse'
CACHE = RACINE / 'data' / 'cache'
HUBEAU_ONDE = 'https://hubeau.eaufrance.fr/api/v1/ecoulement/observations'
TAILLES = [(3000, 5000), (5000, 10000), (10000, 20000), (20000, 50000), (50000, math.inf)]
COUVERTES = [(0, 0.2), (0.2, 0.5), (0.5, 1.01)]


def sigma_robuste(ecarts: Sequence[float]) -> float:
    """Écart type d'UNE mesure d'après les écarts entre paires (MAD, divisé par racine de 2)."""
    d = np.asarray(ecarts, float)
    return float(1.4826 * np.median(np.abs(d - np.median(d))) / math.sqrt(2))


# --- 1. Répétabilité ------------------------------------------------------------

def paires(lignes: List[Dict], plein: float, k: float, jours_max: int = 2) -> List[Dict]:
    """Paires de mesures consécutives à `jours_max` jours au plus, avec l'écart de taux."""
    out = []
    lignes = sorted((r for r in lignes if r['surface_eau_m2']), key=lambda r: r['date'])
    t = datetime(2025, 6, 1, tzinfo=timezone.utc)

    def couv(r):
        return int(r.get('pixels_eau_couverte') or 0) / max(int(r['pixels_eau']), 1)

    for a, b in zip(lignes, lignes[1:]):
        if (date.fromisoformat(b['date']) - date.fromisoformat(a['date'])).days > jours_max:
            continue
        sa, sb = float(a['surface_eau_m2']), float(b['surface_eau_m2'])
        out.append({'ecart': taux_remplissage(sb, plein, k) - taux_remplissage(sa, plein, k),
                    'propre': a['aberrante'] == '0' and b['aberrante'] == '0',
                    'couverte': (couv(a) + couv(b)) / 2, 'plein': plein,
                    'sigma_suppose': (obs_satellite(t, sa, plein, k=k, part_couverte=couv(a)).sigma
                                      + obs_satellite(t, sb, plein, k=k, part_couverte=couv(b)).sigma) / 2})
    return out


def repetabilite(ps: List[Dict]) -> Dict:
    propres = [p for p in ps if p['propre']]

    def bloc(sel):
        e = [p['ecart'] for p in sel]
        return {'n': len(sel), 'sigma': round(sigma_robuste(e), 3),
                'p90_ecart': round(float(np.percentile(np.abs(e), 90)), 3),
                'part_ecart_20pts': round(float(np.mean(np.abs(e) > 0.2)), 3),
                'sigma_suppose_median': round(float(np.median([p['sigma_suppose'] for p in sel])), 3)}
    return {
        'toutes': bloc(ps), 'propres': bloc(propres),
        'par_taille': {f'{lo}-{hi if hi < math.inf else "plus"}': bloc([p for p in propres if lo <= p['plein'] < hi])
                       for lo, hi in TAILLES},
        'par_eau_couverte': {f'{lo}-{min(hi, 1)}': bloc([p for p in propres if lo <= p['couverte'] < hi])
                             for lo, hi in COUVERTES},
    }


# --- 2. INPE surf_20 / surf_80 ----------------------------------------------------

def coherence_inpe(surfaces: Dict[str, List[float]], inpe: Dict[str, Dict],
                   libres: Dict[str, List[float]] = None, n_min: int = 20) -> Dict:
    """Écart (en part du contour) entre nos centiles et les surfaces en eau INPE 2017-2022.

    `libres` : surfaces en eau libre seule (sans l'eau couverte de végétation)."""
    e20, e80, e80l = [], [], []
    for pid, v in surfaces.items():
        p = inpe.get(pid)
        if not p or len(v) < n_min or not p.get('superficie'):
            continue
        a = p['superficie']
        e20.append((np.percentile(v, 80) - p['surf_20']) / a)   # en eau 20 % du temps
        e80.append((np.percentile(v, 20) - p['surf_80']) / a)   # en eau 80 % du temps
        if libres and libres.get(pid):
            e80l.append((np.percentile(libres[pid], 20) - p['surf_80']) / a)

    def bloc(e):
        e = np.array(e)
        return {'n': len(e), 'ecart_median': round(float(np.median(e)), 3),
                'p10': round(float(np.percentile(e, 10)), 3), 'p90': round(float(np.percentile(e, 90)), 3),
                'part_ecart_30pts': round(float(np.mean(np.abs(e) > 0.3)), 3)}
    out = {'surf_20_contre_notre_P80': bloc(e20), 'surf_80_contre_notre_P20': bloc(e80)}
    if e80l:
        out['surf_80_contre_notre_P20_eau_libre'] = bloc(e80l)
    return out


# --- 3. Hauteur de digue ---------------------------------------------------------------

def digues(lidar: Dict[str, Dict], inpe: Dict[str, Dict]) -> Dict:
    couples = [(p['h_digba'], float(lidar[pid]['hauteur_digue_m']))
               for pid, p in inpe.items()
               if p.get('h_digba') is not None and lidar.get(pid, {}).get('hauteur_digue_m')]
    if len(couples) < 3:
        return {'n': len(couples)}
    a = np.array(couples)
    d = a[:, 1] - a[:, 0]
    return {'n': len(a), 'ecart_median_m': round(float(np.median(d)), 2),
            'ecart_moyen_abs_m': round(float(np.mean(np.abs(d))), 2),
            'correlation': round(float(np.corrcoef(a.T)[0, 1]), 2)}


# --- 4. Sécheresse : réseau ONDE ---------------------------------------------------------

def telecharger_onde(code: str, annees=(2025, 2026), mois=range(4, 11)) -> List[Dict]:
    f = CACHE / f'onde_{code}.json'
    if f.exists():
        return json.loads(f.read_text())
    obs = []
    for an in annees:
        for mo in mois:
            u = (f'{HUBEAU_ONDE}?code_departement={code}&date_observation_min={an}-{mo:02d}-01'
                 f'&date_observation_max={an}-{mo:02d}-{calendar.monthrange(an, mo)[1]}&size=1000'
                 f'&fields=code_station,date_observation,code_ecoulement,longitude,latitude')
            obs += json_distant(u, timeout=90)['data']
    f.write_text(json.dumps(obs))
    return obs


def niveau_proche(serie, d: date, avant: int = 7, apres: int = 3) -> Optional[float]:
    v = [p for t, p in serie if -avant <= (t - d).days <= apres]
    return v[-1] if v else None


def secheresse(obs: List[Dict], series: Dict[str, list], bbox, n_min: int = 100) -> Dict:
    """Par campagne ONDE : part de ruisseaux à sec (écoulement non visible ou assec) et
    niveau médian / part en rouge des plans d'eau mesurés dans les 7 jours."""
    s, w, n, e = bbox
    camp = defaultdict(list)
    for o in obs:
        if o.get('latitude') and s <= o['latitude'] <= n and w <= o['longitude'] <= e:
            camp[o['date_observation']].append(o)
    lignes = []
    for d in sorted(camp):
        dd = date.fromisoformat(d)
        niv = [x for x in (niveau_proche(sr, dd) for sr in series.values()) if x is not None]
        if len(niv) < n_min:
            continue
        lignes.append({'date': d, 'stations': len(camp[d]),
                       'part_ruisseaux_a_sec': round(float(np.mean([o['code_ecoulement'][0] in '23' for o in camp[d]])), 2),
                       'plans_mesures': len(niv), 'niveau_median': float(np.median(niv)),
                       'part_rouge': round(float(np.mean(np.array(niv) < 100 * config.SEUIL_ORANGE)), 2)})
    x = np.array([[l['part_ruisseaux_a_sec'], l['niveau_median'], l['part_rouge']] for l in lignes])
    return {'campagnes': lignes,
            'correlation_sec_niveau': round(float(np.corrcoef(x[:, 0], x[:, 1])[0, 1]), 2),
            'correlation_sec_rouge': round(float(np.corrcoef(x[:, 0], x[:, 2])[0, 1]), 2)}


# --- Relevés terrain (tournée de vérification) -----------------------------------------

def terrain(releves: List[Dict]) -> Dict:
    """Note l'appli sur des relevés : chaque relevé porte 'pct_appli' et 'pct_terrain' (0-100).

    Renvoie la matrice de confusion des couleurs, l'erreur sur le taux et le taux de
    « faux verts » (vert dans l'appli, rouge sur place : l'erreur dangereuse).
    """
    coul = ['vert', 'orange', 'rouge']
    m = {a: {b: 0 for b in coul} for a in coul}
    err = []
    for r in releves:
        a = couleur(r['pct_appli'] / 100, 0)
        t = couleur(r['pct_terrain'] / 100, 0)
        m[a][t] += 1
        err.append(r['pct_appli'] - r['pct_terrain'])
    n = len(releves)
    verts = sum(m['vert'].values())
    return {'n': n, 'confusion_appli_terrain': m,
            'bonnes_couleurs': round(sum(m[c][c] for c in coul) / n, 2) if n else None,
            'erreur_moyenne_pts': round(float(np.mean(err)), 1) if n else None,
            'erreur_absolue_moyenne_pts': round(float(np.mean(np.abs(err))), 1) if n else None,
            'faux_verts': round(m['vert']['rouge'] / verts, 2) if verts else None}


# --- Programme ------------------------------------------------------------------------

def charger_inpe_extra(code: str) -> Dict[str, Dict]:
    """Champs INPE non gardés à l'étape 4 (h_digba, surf_20, surf_80), mis en cache."""
    f = CACHE / f'inpe_extra_{code}.json'
    if f.exists():
        return json.loads(f.read_text())
    s, w, n, e = config.ZONES[code][1]
    champs = 'id,h_digba,surf_20,surf_80,superficie'
    out, dep = {}, 0
    while True:
        u = (f'{config.WFS_GEOPF}?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES={config.COUCHE_INPE}'
             f'&OUTPUTFORMAT=application/json&COUNT=1000&STARTINDEX={dep}&PROPERTYNAME={champs}'
             f'&BBOX={s},{w},{n},{e},urn:ogc:def:crs:EPSG::4326')
        page = json_distant(u)['features']
        out.update({x['properties']['id']: x['properties'] for x in page})
        if len(page) < 1000:
            break
        dep += 1000
    f.write_text(json.dumps(out))
    return out


def evaluer(code: str) -> Dict:
    pb = {r['plan_id']: float(r['surface_plein_bord_m2'])
          for r in csv.DictReader((ANALYSE / f'plein_bord_tous_{code}.csv').open()) if r['surface_plein_bord_m2']}
    lidar = {r['plan_id']: r for r in csv.DictReader((ANALYSE / f'lidar_tous_{code}.csv').open())}
    lignes = defaultdict(list)
    with gzip.open(ANALYSE / f'surfaces_tous_{code}.csv.gz', 'rt') as f:
        for r in csv.DictReader(f):
            lignes[r['plan_id']].append(r)
    ps, propres, libres = [], {}, {}
    for pid, rs in lignes.items():
        if pid not in pb:
            continue
        k = float(lidar[pid]['k']) if lidar.get(pid, {}).get('k') else config.K_DEFAUT
        ps += paires(rs, pb[pid], k)
        ok = [r for r in rs if r['surface_eau_m2'] and r['aberrante'] == '0']
        propres[pid] = [float(r['surface_eau_m2']) for r in ok]
        libres[pid] = [float(r['surface_eau_m2']) * (1 - int(r.get('pixels_eau_couverte') or 0) / max(int(r['pixels_eau']), 1))
                       for r in ok]
    inpe = charger_inpe_extra(code)
    series = {}
    for f in glob.glob(str(ANALYSE / f'fiches_{code}' / '*.json')):
        d = json.loads(Path(f).read_text())
        c = d['colonnes']
        i, j = c.index('date'), c.index('pct')
        series[d['id']] = [(date.fromisoformat(r[i]), r[j]) for r in d['series']]
    return {'code': code, 'genere': date.today().isoformat(),
            'repetabilite': repetabilite(ps),
            'inpe_surfaces': coherence_inpe(propres, inpe, libres),
            'digues': digues(lidar, inpe),
            'secheresse_onde': secheresse(telecharger_onde(code), series, config.ZONES[code][1])}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('code', help='code du SDIS (ex. 86)')
    a = ap.parse_args(argv)
    r = evaluer(a.code)
    sortie = ANALYSE / f'evaluation_{a.code}.json'
    sortie.write_text(json.dumps(r, ensure_ascii=False, indent=1))
    rp = r['repetabilite']['propres']
    print(f"Répétabilité : sigma {rp['sigma']} ({rp['n']} paires propres), "
          f"{100 * rp['part_ecart_20pts']:.0f} % d'écarts > 20 points")
    print(f"INPE : {r['inpe_surfaces']}")
    print(f"Digues : {r['digues']}")
    s = r['secheresse_onde']
    print(f"ONDE : corrélation ruisseaux à sec / niveau médian {s['correlation_sec_niveau']}, "
          f"/ part en rouge {s['correlation_sec_rouge']} ({len(s['campagnes'])} campagnes)")
    print(f'-> {sortie.relative_to(RACINE)}')


if __name__ == '__main__':
    main()
