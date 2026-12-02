"""Série de surfaces en eau Sentinel-2 pour les plans d'eau d'une zone d'étude.

    uv run souleau-surfaces 86 --annee 2026 --mois 4-10

Écrit data/analyse/plans_tests_<code>.geojson (plans d'eau tests suivis) et
data/analyse/surfaces_<code>.csv (une ligne par plan d'eau et par jour).
"""
import argparse
import csv
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, List

from . import config
from . import sentinel2 as s2
from .inpe import charger_zone, choisir_plans_tests

RACINE = Path(__file__).resolve().parents[3]
SORTIE = RACINE / 'data' / 'analyse'
CACHE = RACINE / 'data' / 'cache'


def emprise_tuile(produit: s2.Produit):
    """Fonction qui dit si un plan d'eau est entièrement dans la dalle (1 km de marge)."""
    import rasterio
    from rasterio.warp import transform
    with rasterio.open(produit.urls['vert']) as ds:
        b, crs = ds.bounds, ds.crs

    def dedans(f: Dict) -> bool:
        xs, ys = s2._xy(f['geometry']['coordinates'])
        X, Y = transform('EPSG:4326', crs, xs, ys)
        return (min(X) > b.left + 1000 and max(X) < b.right - 1000
                and min(Y) > b.bottom + 1000 and max(Y) < b.top - 1000)
    return dedans


def mois_depuis(texte: str) -> List[int]:
    if '-' in texte:
        a, b = texte.split('-')
        return list(range(int(a), int(b) + 1))
    return [int(m) for m in texte.split(',')]


def ecrire_csv(mesures: List[s2.Mesure], plans: Dict[str, Dict], fichier: Path) -> None:
    fichier.parent.mkdir(parents=True, exist_ok=True)
    with fichier.open('w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['plan_id', 'date', 'produit', 'superficie_inpe_m2', 'pixels_contour',
                    'pixels_masques', 'pixels_eau', 'part_masquee', 'surface_eau_m2', 'aberrante'])
        par_plan = {}
        for m in mesures:
            par_plan.setdefault(m.plan_id, []).append(m)
        for pid, ms in par_plan.items():
            ref = plans[pid]['properties']['superficie']
            ab = s2.aberrantes([m.surface_eau_m2 for m in ms], ref)
            for m, a in zip(ms, ab):
                s = m.surface_eau_m2
                w.writerow([m.plan_id, m.date.date().isoformat(), m.produit, ref, m.pixels_contour,
                            m.pixels_masques, m.pixels_eau, round(m.part_masquee, 3),
                            '' if s is None else round(s), int(a)])


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('code', help='code du SDIS (ex. 86)')
    ap.add_argument('--annee', type=int, default=2026)
    ap.add_argument('--mois', default='4-10', help='ex. 4-10 ou 5,6,7')
    ap.add_argument('--fils', type=int, default=4, help='images lues en parallèle')
    a = ap.parse_args(argv)

    plans = charger_zone(a.code, CACHE)
    tuile = config.TUILES[a.code][0]
    print(f'{len(plans)} plans d\'eau INPE. Liste des images {tuile} {a.annee}, mois {a.mois}…', flush=True)
    produits = s2.produits_saison(tuile, a.annee, mois_depuis(a.mois))
    print(f'{len(produits)} images avec au plus {config.S2_NUAGES_MAX} % de nuages.', flush=True)
    tests = choisir_plans_tests(plans, emprise_tuile(produits[0]))
    for f in tests:
        p = f['properties']
        print(f"  plan d'eau test {f['id']} {p['nature']} {p['superficie']} m² ({p['commune']})")

    def une(pr):
        try:
            return s2.mesurer(pr, tests)
        except Exception as e:  # une image illisible ne doit pas arrêter la saison
            print(f'  {pr.nom} illisible : {e}', flush=True)
            return []

    mesures = []
    with ThreadPoolExecutor(a.fils) as ex:
        for i, ms in enumerate(ex.map(une, produits), 1):
            mesures += ms
            if i % 10 == 0:
                print(f'  {i}/{len(produits)} images', flush=True)
    mesures = s2.meilleure_par_jour(mesures)

    SORTIE.mkdir(parents=True, exist_ok=True)
    (SORTIE / f'plans_tests_{a.code}.geojson').write_text(
        json.dumps({'type': 'FeatureCollection', 'features': tests}, ensure_ascii=False))
    ecrire_csv(mesures, {f['id']: f for f in tests}, SORTIE / f'surfaces_{a.code}.csv')
    ok = sum(m.utilisable for m in mesures)
    print(f'{len(mesures)} mesures, {ok} utilisables -> data/analyse/surfaces_{a.code}.csv')


if __name__ == '__main__':
    main()
