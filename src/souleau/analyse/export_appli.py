"""Étape 6 : fichiers lus par l'appli web (index.html), en deux niveaux.

    uv run souleau-export 86

  data/analyse/appli_86.json          résumé chargé au démarrage : pour chaque plan d'eau,
                                      position, contour simplifié, capacité et passages
                                      satellite de la période de démo (taux, eau couverte,
                                      confiance) ;
  data/analyse/fiches_86/<id>.json    détail chargé à l'ouverture d'une fiche : contour
                                      complet, INPE, série 2025-2026 complète.

Les taux viennent de la fusion (étape 3) appliquée à chaque mesure satellite propre,
avec la surface plein bord observée (étape 4). Capacité : la plus précise entre le LiDAR
(étape 5, data/analyse/lidar_tous_<code>.csv), le volume INPE et la loi générique.
"""
import argparse
import csv
import gzip
import json
import math
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Dict, List, Sequence

from .fusion import fusionner, obs_satellite
from .volume import Capacite, capacite_inpe, capacite_loi_generique, meilleure_capacite

RACINE = Path(__file__).resolve().parents[3]
ANALYSE = RACINE / 'data' / 'analyse'
# Jour 0 de la frise de l'appli (Engine.DAY0 dans index.html) : 1er juin 2026.
JOUR0 = date(2026, 6, 1)
# Passages gardés dans le résumé : de 60 jours avant le jour 0 (données de plus de 30 jours
# = gris) jusqu'à la dernière mesure.
JOUR_MIN = -60
TOLERANCE_M = 4.0  # simplification des contours du résumé
CONFIANCE = {'faible': 0, 'moyenne': 1, 'haute': 2}


def id_appli(plan_id: str) -> str:
    """PLANINPE0000002329544412 -> I2329544412."""
    return 'I' + plan_id.replace('PLANINPE', '').lstrip('0')


def anneaux(geom: Dict) -> List[List[List[float]]]:
    if geom['type'] == 'Polygon':
        return [geom['coordinates'][0]]
    return [poly[0] for poly in geom['coordinates']]


def plus_grand_anneau(geom: Dict) -> List[List[float]]:
    def aire(r):
        return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(r, r[1:] + r[:1]))) / 2
    return max(anneaux(geom), key=aire)


def simplifier(anneau: Sequence[Sequence[float]], tol_m: float) -> List[List[float]]:
    """Douglas-Peucker sur des [lon, lat], tolérance en mètres."""
    if len(anneau) < 5:
        return [list(p) for p in anneau]
    lat0 = math.radians(sum(p[1] for p in anneau) / len(anneau))
    kx, ky = 111320 * math.cos(lat0), 110540
    pts = [(p[0] * kx, p[1] * ky) for p in anneau]

    def dist(p, a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        if dx == dy == 0:
            return math.hypot(p[0] - a[0], p[1] - a[1])
        t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
        return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)

    garde = [False] * len(pts)
    garde[0] = garde[-1] = True
    pile = [(0, len(pts) - 1)]
    while pile:
        i, j = pile.pop()
        if j <= i + 1:
            continue
        k, dmax = max(((k, dist(pts[k], pts[i], pts[j])) for k in range(i + 1, j)), key=lambda x: x[1])
        if dmax > tol_m:
            garde[k] = True
            pile += [(i, k), (k, j)]
    out = [list(anneau[i]) for i in range(len(pts)) if garde[i]]
    return out if len(out) >= 4 else [list(p) for p in anneau]


def latlon(anneau, decimales=5):
    return [[round(p[1], decimales), round(p[0], decimales)] for p in anneau]


def nom_inpe(p: Dict) -> str:
    """Nom lisible : le toponyme INPE (stocké en JSON), sinon la nature et la fin de l'identifiant."""
    brut = p.get('nom_p_eau')
    if brut:
        try:
            t = json.loads(brut)
            t = t.get('toponyme') if isinstance(t, dict) else (t[0].get('toponyme') if t else None)
            if t:
                return t
        except (ValueError, AttributeError, TypeError, IndexError):
            return str(brut)
    return f"{p['nature']} {p['id'][-5:]}"


def capacite(p: Dict, plein, lid: Dict = None):
    caps = [capacite_loi_generique(plein or float(p['superficie']))]
    cl = capacite_lidar_csv(lid)
    if cl:
        caps.append(cl)
    if isinstance(p.get('vol_ou_cla'), (int, float)) and p['vol_ou_cla'] > 0:
        caps.append(capacite_inpe(p['vol_ou_cla']))
    return meilleure_capacite(caps)


def centre(anneau):
    return (round(sum(p[1] for p in anneau) / len(anneau), 5), round(sum(p[0] for p in anneau) / len(anneau), 5))


def charger(code: str, sel: str = 'tous'):
    plans = json.loads((ANALYSE / f'plans_{sel}_{code}.geojson').read_text())['features']
    pb = {r['plan_id']: r for r in csv.DictReader((ANALYSE / f'plein_bord_{sel}_{code}.csv').open())}
    fichier = ANALYSE / f'surfaces_{sel}_{code}.csv'
    fh = gzip.open(fichier.with_suffix('.csv.gz'), 'rt') if not fichier.exists() else fichier.open()
    mesures: Dict[str, List[Dict]] = {}
    with fh:
        for r in csv.DictReader(fh):
            mesures.setdefault(r['plan_id'], []).append(r)
    return plans, pb, mesures


def charger_lidar(code: str, sel: str = 'tous') -> Dict[str, Dict]:
    f = ANALYSE / f'lidar_{sel}_{code}.csv'
    if not f.exists():
        return {}
    with f.open() as fh:
        return {r['plan_id']: r for r in csv.DictReader(fh)}


def charger_proprietaires(code: str, sel: str = 'tous') -> Dict[str, Dict]:
    f = ANALYSE / f'proprietaires_{sel}_{code}.csv'
    if not f.exists():
        return {}
    with f.open() as fh:
        return {r['plan_id']: r for r in csv.DictReader(fh)}


def foncier(r: Dict):
    """Statut foncier pour l'appli : public / prive_pm / particulier, propriétaire si personne morale."""
    if not r or not r.get('statut'):
        return None
    return {'statut': r['statut'], 'proprietaire': r['proprietaire'] or None, 'forme': r['forme'] or None,
            'part': float(r['part']), 'mixte': r['mixte'] == '1',
            'parcelles': r['parcelles'].split() if r.get('parcelles') else []}


def capacite_lidar_csv(r: Dict):
    if not r or not r.get('methode'):
        return None
    return Capacite(float(r['capacite_m3']), float(r['incertitude']), r['methode'],
                    k=float(r['k']) if r.get('k') else None)


def lidar_fiche(r: Dict):
    """Résumé LiDAR pour la fiche : date du vol, niveau, digue, courbe des berges."""
    if not r or not r.get('z_eau'):
        return None
    courbe = [[int(a) for a in x.split(':')] for x in r['courbe'].split()] if r.get('courbe') else []
    return {'date_vol': r['date_vol'] or None, 'z_eau': float(r['z_eau']),
            'surface_eau_m2': int(r['surface_eau_m2']), 'part_eau': float(r['part_eau']) if r['part_eau'] else None,
            'hauteur_digue_m': float(r['hauteur_digue_m']) if r['hauteur_digue_m'] else None,
            'methode': r['methode'] or None, 'capacite_m3': int(r['capacite_m3']) if r['capacite_m3'] else None,
            'k': float(r['k']) if r['k'] else None, 'courbe_cm_m2': courbe}


def passages(lignes: List[Dict], plein: float, k=None) -> List[Dict]:
    """Une observation fusionnée par mesure propre : taux, part couverte, confiance."""
    out = []
    for r in sorted(lignes, key=lambda r: r['date']):
        if not r['surface_eau_m2'] or r['aberrante'] == '1':
            continue
        s = float(r['surface_eau_m2'])
        ne, nc = int(r['pixels_eau']), int(r.get('pixels_eau_couverte') or 0)
        couv = nc / ne if ne else 0.0
        d = date.fromisoformat(r['date'])
        t = datetime(d.year, d.month, d.day, 11, tzinfo=timezone.utc)
        e = fusionner([obs_satellite(t, s, plein, k=k, part_couverte=couv)], t)
        out.append({'date': r['date'], 'jour': (d - JOUR0).days, 'surface_m2': round(s),
                    'libre_m2': round(s * (ne - nc) / ne) if ne else 0, 'part_couverte': round(couv, 2),
                    'part_masquee': float(r['part_masquee']), 'pct': round(100 * e.taux),
                    'confiance': e.confiance, 'alerte_couverte': e.eau_couverte})
    return out


def exporter(code: str) -> Dict:
    plans, pb, mesures = charger(code)
    lids = charger_lidar(code)
    props = charger_proprietaires(code)
    dossier = ANALYSE / f'fiches_{code}'
    dossier.mkdir(parents=True, exist_ok=True)
    resume = []
    for f in plans:
        p, pid = f['properties'], f['id']
        b = pb[pid]
        plein = float(b['surface_plein_bord_m2']) if b['surface_plein_bord_m2'] else None
        cap = capacite(p, plein, lids.get(pid))
        ps = passages(mesures.get(pid, []), plein, cap.k) if plein else []
        anneau = plus_grand_anneau(f['geometry'])
        lat, lon = centre(anneau)
        nom = nom_inpe(p)
        ida = id_appli(pid)
        resume.append({
            'id': ida, 'inpe': pid, 'nom': nom, 'nature': p['nature'], 'commune': p.get('commune'),
            'lat': lat, 'lon': lon, 'poly': latlon(simplifier(anneau, TOLERANCE_M)),
            'A': round(float(p['superficie'])), 'Sp': round(plein) if plein else None, 'cap': round(cap.volume_m3),
            'capSrc': cap.source, 'capInc': cap.incertitude,
            # statut foncier : [statut, propriétaire (personne morale) ou null]
            'st': [props[pid]['statut'], props[pid]['proprietaire'] or None] if props.get(pid, {}).get('statut') else None,
            # passages : [jour, % du volume, % d'eau couverte, confiance 0/1/2]
            's': [[x['jour'], x['pct'], round(100 * x['part_couverte']), CONFIANCE[x['confiance']]]
                  for x in ps if x['jour'] >= JOUR_MIN],
        })
        cols = ['date', 'pct', 'surface_m2', 'libre_m2', 'part_couverte', 'part_masquee', 'confiance', 'alerte_couverte']
        (dossier / f'{ida}.json').write_text(json.dumps({
            'id': ida, 'inpe': {k: v for k, v in p.items() if v is not None},
            'poly': [latlon(simplifier(a, 1.0), 6) for a in anneaux(f['geometry'])],
            'plein_bord': {'surface_m2': round(plein) if plein else None, 'source': b['source'], 'mesures': int(b['mesures'])},
            'capacite': {'volume_m3': round(cap.volume_m3), 'source': cap.source, 'incertitude': cap.incertitude,
                         'k': round(cap.k, 2) if cap.k else None},
            'lidar': lidar_fiche(lids.get(pid)),
            'foncier': foncier(props.get(pid)),
            # série en colonnes (plus compact) : une ligne par mesure propre
            'colonnes': cols, 'series': [[x[c] for c in cols] for x in ps],
        }, ensure_ascii=False, separators=(',', ':')))
    meta = {'code': code, 'jour0': JOUR0.isoformat(), 'genere': date.today().isoformat(),
            'source': "INPE (IGN) ; Contains modified Copernicus Sentinel data 2025-2026 ; LiDAR HD et "
                      "Parcellaire Express (IGN) ; fichier des parcelles des personnes morales 2024 (DGFiP)",
            'capacite': 'la plus précise : LiDAR HD IGN (±10 à 30 %), volume INPE (±25 %), loi générique provisoire (±35 %)',
            'plans': len(resume)}
    gardees = {f"{r['id']}.json" for r in resume}
    for vieille in dossier.glob('*.json'):  # plans d'eau d'une zone précédente
        if vieille.name not in gardees:
            vieille.unlink()
    out = {'meta': meta, 'plans': resume}
    (ANALYSE / f'appli_{code}.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')))
    return meta


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('code', help='code du SDIS (ex. 86)')
    a = ap.parse_args(argv)
    m = exporter(a.code)
    taille = (ANALYSE / f'appli_{a.code}.json').stat().st_size
    print(f"{m['plans']} plans d'eau -> data/analyse/appli_{a.code}.json ({taille / 1e3:.0f} ko) "
          f"et data/analyse/fiches_{a.code}/")


if __name__ == '__main__':
    main()
