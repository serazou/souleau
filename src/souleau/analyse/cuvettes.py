"""Forme et capacité des cuvettes d'après le LiDAR HD IGN (étape 5).

    uv run souleau-lidar 86            # tous les plans d'eau de plans_tous_86.geojson

Lit data/analyse/plans_tous_<code>.geojson et plein_bord_tous_<code>.csv (étape 4),
télécharge le MNT LiDAR HD autour de chaque contour (cache data/cache/lidar_<code>/),
et écrit data/analyse/lidar_tous_<code>.csv : niveau de l'eau le jour du vol, hauteur
de digue, courbe des berges résumée et capacité LiDAR quand elle existe.
"""
import argparse
import csv
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict

from . import lidar

RACINE = Path(__file__).resolve().parents[3]
SORTIE = RACINE / 'data' / 'analyse'
CACHE = RACINE / 'data' / 'cache'

COLONNES = ['plan_id', 'dalle', 'date_vol', 'z_eau', 'surface_eau_m2', 'part_eau', 'hauteur_digue_m',
            'paliers', 'surface_max_m2', 'deborde_a_m', 'methode', 'capacite_m3', 'incertitude', 'k',
            'courbe']


def surfaces_pleines(code: str) -> Dict[str, float]:
    with open(SORTIE / f'plein_bord_tous_{code}.csv') as f:
        return {r['plan_id']: float(r['surface_plein_bord_m2'] or r['superficie_inpe_m2'])
                for r in csv.DictReader(f)}


def ligne(c: lidar.Cuvette, sp: float, dalle: str, vol: Dict) -> Dict:
    cap = lidar.capacite_lidar(c, sp)
    return {
        'plan_id': c.plan_id, 'dalle': dalle, 'date_vol': vol.get('debut', ''),
        'z_eau': c.z_eau, 'surface_eau_m2': round(c.surface_eau),
        'part_eau': round(c.surface_eau / sp, 2) if sp else '',
        'hauteur_digue_m': c.hauteur_digue, 'paliers': len(c.courbe),
        'surface_max_m2': round(c.courbe[-1][1]) if c.courbe else '',
        'deborde_a_m': round(c.z_debord - c.z_eau, 2) if c.z_debord is not None and c.z_eau is not None else '',
        'methode': cap.source if cap else '',
        'capacite_m3': round(cap.volume_m3) if cap else '',
        'incertitude': cap.incertitude if cap else '',
        'k': round(cap.k, 2) if cap and cap.k else '',
        # courbe (hauteur au-dessus de l'eau en cm : surface en m²), pour la fiche
        'courbe': ' '.join(f'{round((z - c.z_eau) * 100)}:{round(a)}' for z, a in c.courbe),
    }


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('code', help='code du SDIS (ex. 86)')
    ap.add_argument('--fils', type=int, default=6, help='téléchargements en parallèle')
    a = ap.parse_args(argv)

    plans = json.loads((SORTIE / f'plans_tous_{a.code}.geojson').read_text())['features']
    pleins = surfaces_pleines(a.code)
    dalles = lidar.charger_dalles(a.code, CACHE)
    cache = CACHE / f'lidar_{a.code}'
    print(f"{len(plans)} plans d'eau, {len(dalles)} dalles LiDAR HD dans la zone.", flush=True)

    def une(f):
        pid = f['properties']['id']
        g = lidar.geom_l93(f['geometry'])
        try:
            mnt, tr = lidar.lire_mnt(pid, g, cache)
        except Exception as e:  # un MNT manquant ne doit pas arrêter la zone
            print(f'  {pid} : MNT illisible ({e})', flush=True)
            return None
        c = lidar.analyser(pid, mnt, tr, g)
        x0, y0, x1, y1 = lidar.emprise_l93(g, 0)
        dalle = lidar.nom_dalle((x0 + x1) / 2, (y0 + y1) / 2)
        return ligne(c, pleins.get(pid, 0.0), dalle, dalles.get(dalle, {}))

    lignes = []
    with ThreadPoolExecutor(a.fils) as ex:
        for i, l in enumerate(ex.map(une, plans), 1):
            if l:
                lignes.append(l)
            if i % 50 == 0:
                print(f'  {i}/{len(plans)}', flush=True)
    sortie = SORTIE / f'lidar_tous_{a.code}.csv'
    with open(sortie, 'w', newline='') as f:
        w = csv.DictWriter(f, COLONNES)
        w.writeheader()
        w.writerows(lignes)
    par = {}
    for l in lignes:
        par[l['methode'] or 'aucune'] = par.get(l['methode'] or 'aucune', 0) + 1
    print(f'{sortie.name} : {len(lignes)} plans d\'eau ; méthodes {par}')


if __name__ == '__main__':
    main()
