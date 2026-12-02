#!/usr/bin/env python3
"""Prépare les données d'un ou plusieurs SDIS pour SAOUL'EAU.

    python3 outils/prep_sdis.py 17 86 79

Écrit data/<code>.json et met à jour data/index.json (liste du sélecteur de SDIS).
Sources : france-geojson (contour du département et communes),
OpenStreetMap via Overpass (bornes, citernes, étangs, fermes ; licence ODbL).
"""
import collections, json, math, os, sys, time, unicodedata, urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, '..', 'data'))
UA = 'saouleau-prototype/1.0'
FGJ = 'https://raw.githubusercontent.com/gregoiredavid/france-geojson/master'
OVERPASS = ['https://overpass-api.de/api/interpreter', 'https://overpass.kumi.systems/api/interpreter']
# Zones pilotes choisies à la main (lat0, lon0, lat1, lon1). Sinon : un carré autour du centre du département.
ZONES = {
    '17': ('Haute-Saintonge', (45.15, -0.70, 45.60, -0.05)),
    '86': ('Sud-Vienne', (46.15, 0.30, 46.55, 0.95)),
    '11': ('Corbières', (42.90, 2.45, 43.25, 2.95)),
}

def rebuild_index():
    """La liste du sélecteur est recalculée à partir des fichiers présents (sûr même si deux préparations tournent)."""
    items = []
    for name in sorted(os.listdir(OUT)):
        if not name.endswith('.json') or name == 'index.json': continue
        try:
            d = json.load(open(os.path.join(OUT, name), encoding='utf-8'))
            items.append({'code': d['code'], 'nom': d['nom'], 'bornes': len(d['hydrants'])})
        except Exception:
            continue
    with open(os.path.join(OUT, 'index.json'), 'w', encoding='utf-8') as f:
        json.dump(sorted(items, key=lambda d: d['code']), f, ensure_ascii=False, indent=1)

def http(url, data=None, tries=4):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers={'User-Agent': UA, 'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=180) as r:
                return r.read()
        except (urllib.error.URLError, TimeoutError) as e:
            if k == tries - 1: raise
            time.sleep(8 * (k + 1))

def overpass(q):
    last = None
    for k in range(6):
        ep = OVERPASS[k % len(OVERPASS)]
        try:
            return json.loads(http(ep, urllib.parse.urlencode({'data': q}).encode(), tries=1))
        except Exception as e:
            last = e; print('   Overpass occupé, nouvel essai…', flush=True); time.sleep(10 * (k + 1))
    raise last

def slug(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return '-'.join(''.join(c if c.isalnum() else ' ' for c in s).split())

def dp(pts, eps):
    if len(pts) < 3: return pts
    a, b = pts[0], pts[-1]; dmax, idx = 0, 0
    for i in range(1, len(pts) - 1):
        p = pts[i]; dx, dy = b[0] - a[0], b[1] - a[1]; n = math.hypot(dx, dy) or 1e-12
        d = abs(dy * p[0] - dx * p[1] + b[0] * a[1] - b[1] * a[0]) / n
        if d > dmax: dmax, idx = d, i
    if dmax > eps: return dp(pts[:idx + 1], eps)[:-1] + dp(pts[idx:], eps)
    return [a, b]

def dpr(ring, eps):
    pts = ring[:-1] if ring[0] == ring[-1] else ring
    if len(pts) < 4: return ring
    m = len(pts) // 2
    return dp(pts[:m + 1], eps)[:-1] + dp(pts[m:] + [pts[0]], eps)

def rings_of(geom):
    return [geom['coordinates']] if geom['type'] == 'Polygon' else geom['coordinates']

def pip(x, y, ring):
    c = False; j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]; xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi: c = not c
        j = i
    return c

def km(a, b):
    return math.hypot((a[0] - b[0]) * 111.0, (a[1] - b[1]) * 111.0 * math.cos(math.radians(a[0])))

def area(g):
    lat0 = sum(p['lat'] for p in g) / len(g); kx = 111320 * math.cos(math.radians(lat0)); ky = 110574
    pts = [(p['lon'] * kx, p['lat'] * ky) for p in g]; a = 0
    for i in range(len(pts)):
        x1, y1 = pts[i]; x2, y2 = pts[(i + 1) % len(pts)]; a += x1 * y2 - x2 * y1
    return abs(a) / 2

def spread(cands, n, key):
    cands = sorted(cands, key=key, reverse=True); chosen = []
    while cands and len(chosen) < n:
        if not chosen: chosen.append(cands.pop(0)); continue
        best = max(cands, key=lambda c: min(km(c['pt'], s['pt']) for s in chosen))
        chosen.append(best); cands.remove(best)
    return chosen

def build(code):
    print(f'SDIS {code}', flush=True)
    deps = json.loads(http(f'{FGJ}/departements-version-simplifiee.geojson'))['features']
    nom = next(f['properties']['nom'] for f in deps if f['properties']['code'] == code); s = f'{code}-{slug(nom)}'
    print('   contour et communes…', flush=True)
    outline_geo = json.loads(http(f'{FGJ}/departements/{s}/departement-{s}.geojson'))
    outline = []
    for poly in rings_of(outline_geo['geometry']):
        ring = dpr(poly[0], 0.0012)
        if len(ring) >= 4: outline.append([[round(p[1], 4), round(p[0], 4)] for p in ring])
    lats = [p[0] for r in outline for p in r]; lons = [p[1] for r in outline for p in r]
    bbox = (min(lats), min(lons), max(lats), max(lons))
    com = json.loads(http(f'{FGJ}/departements/{s}/communes-{s}.geojson'))['features']
    C = []
    for f in com:
        polys = [p[0] for p in rings_of(f['geometry'])]
        xs = [q[0] for p in polys for q in p]; ys = [q[1] for p in polys for q in p]
        big = max(polys, key=len)
        C.append({'nom': f['properties']['nom'], 'code': f['properties']['code'], 'bb': (min(xs), min(ys), max(xs), max(ys)), 'polys': polys,
                  'c': (round(sum(q[1] for q in big) / len(big), 4), round(sum(q[0] for q in big) / len(big), 4))})
    def commune_of(lat, lon):
        for i, c in enumerate(C):
            b = c['bb']
            if b[0] <= lon <= b[2] and b[1] <= lat <= b[3] and any(pip(lon, lat, p) for p in c['polys']): return i
        return min(range(len(C)), key=lambda i: (C[i]['c'][0] - lat) ** 2 + ((C[i]['c'][1] - lon) * 0.7) ** 2)

    if code in ZONES: zname, Z = ZONES[code]
    else:
        cy, cx = (bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2
        Z = (round(cy - 0.22, 2), round(cx - 0.32, 2), round(cy + 0.22, 2), round(cx + 0.32, 2))
        zname = 'autour de ' + C[commune_of(cy, cx)]['nom']
    inzone = lambda la, lo: Z[0] <= la <= Z[2] and Z[1] <= lo <= Z[3]

    print('   bornes OpenStreetMap…', flush=True)
    pei = overpass(f'[out:json][timeout:180];area["ref:INSEE"="{code}"]["admin_level"="6"]->.a;(node["emergency"~"^(fire_hydrant|suction_point|water_tank)$"](area.a););out body;')['elements']
    print(f'   {len(pei)} points d\'eau ; étangs et fermes de la zone pilote…', flush=True)
    zone = overpass(f'[out:json][timeout:180][bbox:{Z[0]},{Z[1]},{Z[2]},{Z[3]}];(way["natural"="water"]["water"~"^(pond|reservoir|basin|lake)$"];way["landuse"="reservoir"];);out geom tags;way["landuse"="farmyard"];out center tags;')['elements']

    # Réserves déclarées par SMS : citernes réelles de la zone, sinon cours de ferme
    tanks = [{'pt': (e['lat'], e['lon']), 'e': e} for e in pei if e['tags'].get('emergency') == 'water_tank' and inzone(e['lat'], e['lon'])]
    farms = [{'pt': (e['center']['lat'], e['center']['lon']), 'e': e, 'farm': True} for e in zone if e['tags'].get('landuse') == 'farmyard' and 'center' in e]
    sms = spread(tanks, 8, key=lambda c: c['e']['tags'].get('water_tank:type') == 'flexible')
    if len(sms) < 8: sms += spread(farms, 8 - len(sms), key=lambda c: 0)
    sms_ids = {c['e']['id'] for c in sms if not c.get('farm')}
    SMS = []
    for c in sms:
        t = c['e']['tags']; vol = t.get('water_tank:volume', ''); cap = None
        try:
            v = float(''.join(ch for ch in vol if ch.isdigit() or ch == '.'))
            cap = v / 1000 if v > 2000 else v
            if cap < 20: cap = None
        except ValueError: pass
        SMS.append({'lat': round(c['pt'][0], 5), 'lon': round(c['pt'][1], 5), 'ci': commune_of(*c['pt']), 'cap': cap, 'ref': t.get('ref'),
                    'flex': t.get('water_tank:type') == 'flexible', 'farm': bool(c.get('farm'))})

    # Bornes des mairies (tout le département)
    TYPE = {'pillar': 'PI', 'underground': 'BI', 'pipe': 'PA'}
    H = []
    for e in pei:
        if e['id'] in sms_ids: continue
        t = e['tags']; em = t.get('emergency')
        ty = TYPE.get(t.get('fire_hydrant:type'), 'PI') if em == 'fire_hydrant' else ('CI' if em == 'water_tank' else 'PA')
        H.append([round(e['lat'], 5), round(e['lon'], 5), t.get('ref') or ('OSM-' + str(e['id'])), ty, commune_of(e['lat'], e['lon']), e['id']])

    # Étangs suivis par satellite : vrais plans d'eau OSM de la zone
    cands = []
    for e in zone:
        t = e['tags']
        if t.get('landuse') == 'farmyard' or 'geometry' not in e: continue
        if t.get('water') not in ('pond', 'reservoir', 'lake') and t.get('landuse') != 'reservoir': continue
        A = area(e['geometry'])
        if not (4000 <= A <= 60000): continue
        la = sum(p['lat'] for p in e['geometry']) / len(e['geometry']); lo = sum(p['lon'] for p in e['geometry']) / len(e['geometry'])
        if inzone(la, lo): cands.append({'pt': (la, lo), 'e': e, 'A': A})
    P = []; seen = {}
    for c in spread(cands, 14, key=lambda c: c['A']):
        t = c['e']['tags']; ci = commune_of(*c['pt'])
        kind = 'Retenue' if (t.get('water') == 'reservoir' or t.get('landuse') == 'reservoir') else ("Plan d'eau" if t.get('water') == 'lake' else 'Étang')
        base = f"{kind} de {C[ci]['nom']}"; seen[base] = seen.get(base, 0) + 1
        ring = dpr([[p['lon'], p['lat']] for p in c['e']['geometry']], 0.00001)
        P.append({'name': base if seen[base] == 1 else f'{base} ({seen[base]})', 'kind': kind, 'ci': ci, 'lat': round(c['pt'][0], 5), 'lon': round(c['pt'][1], 5),
                  'A': round(c['A']), 'poly': [[round(q[1], 5), round(q[0], 5)] for q in ring], 'osm': c['e']['id']})

    # Scénario de démo : point de la zone avec le plus de réserves à moins de 5 km et des bornes à moins de 2 km
    best = None
    la = Z[0]
    while la <= Z[2]:
        lo = Z[1]
        while lo <= Z[3]:
            p = (la, lo)
            ns = sum(1 for s_ in SMS if km(p, (s_['lat'], s_['lon'])) <= 4.8)
            npd = sum(1 for q in P if km(p, (q['lat'], q['lon'])) <= 4.8)
            nh = sum(1 for h in H if abs(h[0] - la) < 0.02 and abs(h[1] - lo) < 0.03 and km(p, (h[0], h[1])) <= 2)
            score = (ns * 2 + npd + (1 if nh >= 3 else 0), nh)
            if best is None or score > best[0]: best = (score, p)
            lo += 0.01
        la += 0.01
    fire = {'lat': round(best[1][0], 3), 'lon': round(best[1][1], 3)}
    fire['nom'] = C[commune_of(fire['lat'], fire['lon'])]['nom']
    inz = collections.Counter(h[4] for h in H if inzone(h[0], h[1])) or collections.Counter(h[4] for h in H)
    default_commune = inz.most_common(1)[0][0] if inz else 0
    src = collections.Counter((e['tags'].get('source') or '').split(' ')[0] for e in pei if 'geoplateforme' in (e['tags'].get('source') or '') or 'sdis' in (e['tags'].get('source') or '').lower())
    data = {'code': code, 'nom': nom, 'zoneName': zname, 'zone': Z, 'bbox': bbox, 'outline': outline,
            'communes': [[c['nom'], c['c'][0], c['c'][1], c['code']] for c in C], 'hydrants': H, 'ponds': P, 'sms': SMS,
            'demoFire': fire, 'defaultCommune': default_commune, 'source': src.most_common(1)[0][0] if src else ''}
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, f'{code}.json'), 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
    print(f'   OK : {len(H)} bornes, {len(P)} étangs, {len(SMS)} réserves SMS, démo près de {fire["nom"]}', flush=True)
    return {'code': code, 'nom': nom, 'bornes': len(H)}

if __name__ == '__main__':
    idx_path = os.path.join(OUT, 'index.json')
    for code in sys.argv[1:]:
        try:
            build(code)
        except Exception as e:
            print(f'   ÉCHEC SDIS {code} : {e}', flush=True)
            continue
        rebuild_index()
        time.sleep(5)
