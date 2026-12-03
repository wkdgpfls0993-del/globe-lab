# 대륙 이동과 판 구조론 — 원본(tools/raw/plates)을 줄여 data/plates_*.js 로 만든다
# 표준 라이브러리만 사용. 먼저 tools/plates_download.py 실행.
#  data/plates_coastlines.js : window.DATA_PLATES_COAST  (0~250 Ma, 10 Ma 간격 과거 해안선)
#  data/plates_layers.js     : window.DATA_PLATES        (판 경계·지진·화산·도시 경로·계산한 통계)
import os, json, math, csv, re

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, 'raw', 'plates')
OUT = os.path.join(HERE, '..', 'data')
TIMES = list(range(0, 251, 10))
TOL = 0.22        # 단순화 허용 오차(도)
MIN_AREA = 1.2    # 이보다 작은 다각형(도² 근사, cos(위도) 보정) 생략

def rd(path):
    return open(os.path.join(RAW, path), encoding='utf-8').read()

# ---------- 1. 과거 해안선 ----------
def unwrap(ring):
    out = [list(ring[0])]
    for x, y in ring[1:]:
        px = out[-1][0]
        while x - px > 180: x -= 360
        while x - px < -180: x += 360
        out.append([x, y])
    return out

def dp(pts, tol):
    if len(pts) < 3: return pts
    keep = [False] * len(pts); keep[0] = keep[-1] = True
    st = [(0, len(pts) - 1)]
    while st:
        a, b = st.pop()
        ax, ay = pts[a]; bx, by = pts[b]
        dx, dy = bx - ax, by - ay; L = dx * dx + dy * dy
        best, bi = -1, -1
        for i in range(a + 1, b):
            px, py = pts[i]
            if L == 0: d = (px - ax) ** 2 + (py - ay) ** 2
            else:
                t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
                d = (px - ax - t * dx) ** 2 + (py - ay - t * dy) ** 2
            if d > best: best, bi = d, i
        if best > tol * tol:
            keep[bi] = True; st.append((a, bi)); st.append((bi, b))
    return [p for p, k in zip(pts, keep) if k]

def area(r):
    s = 0
    for (x1, y1), (x2, y2) in zip(r, r[1:] + r[:1]):
        c = math.cos(math.radians((y1 + y2) / 2))
        s += (x2 - x1) * c * (y1 + y2) / 2
    return abs(s)

def enc(r):
    """정수(0.1도) 차분 부호화: [x0,y0,dx1,dy1,...]"""
    out, px, py = [], 0, 0
    for i, (x, y) in enumerate(r):
        X, Y = round(x * 10), round(y * 10)
        if i == 0: out += [X, Y]
        else:
            if X == px and Y == py: continue
            out += [X - px, Y - py]
        px, py = X, Y
    return out

def coast(t):
    d = json.loads(rd(f'coast_{t}.json'))
    rings, polar = [], 0
    for f in d['features']:
        g = f['geometry']
        polys = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
        for p in polys:
            r = unwrap(p[0])
            span = r[-1][0] - r[0][0]
            if abs(span) > 300:            # 극을 둘러싸는 고리(남극 대륙 등): 극을 지나 닫는다
                pole = 90 if sum(y for _, y in r) > 0 else -90
                r = r + [[r[-1][0], pole], [r[0][0], pole]]
                polar += 1
            if r[0] == r[-1]: r = r[:-1]
            if area(r) < MIN_AREA: continue
            s = dp(r + [r[0]], TOL)[:-1]
            if len(s) < 3: continue
            rings.append(enc(s))
    return rings, polar

def build_coast():
    res, n = {}, 0
    for t in TIMES:
        rings, polar = coast(t)
        res[t] = rings; n += sum(len(r) for r in rings) // 2
        print(f'  {t} Ma: {len(rings)} rings, polar {polar}')
    data = {'times': TIMES, 'scale': 10, 'rings': {str(t): res[t] for t in TIMES},
            'model': 'MULLER2019', 'note': 'GPlates Web Service reconstruct/coastlines, simplified (tol %.2f deg, min area %.1f)' % (TOL, MIN_AREA)}
    s = '/* 과거 해안선: GPlates Web Service (gws.gplates.org) MULLER2019 모델 — Müller et al. (2019) Tectonics 38, doi:10.1029/2018TC005462, 모델 파일 CC BY 4.0 (Zenodo doi:10.5281/zenodo.10525286).\n   tools/plates_build.py 로 줄임: 0.1도 정수, 각 고리는 [x0,y0,dx,dy,...] 차분 부호화. */\nwindow.DATA_PLATES_COAST=' + json.dumps(data, separators=(',', ':')) + ';\n'
    open(os.path.join(OUT, 'plates_coastlines.js'), 'w', encoding='utf-8').write(s)
    print('coast points', n, 'bytes', len(s.encode()))

# ---------- 2. 판 경계 (Bird 2003 PB2002_steps) ----------
KIND = {'OSR': 'D', 'CRB': 'D', 'SUB': 'C', 'OCB': 'C', 'CCB': 'C', 'OTF': 'T', 'CTF': 'T'}

def build_bounds():
    lines, cur = [], None
    segs = []
    for ln in rd('PB2002_steps.dat.txt').splitlines():
        tk = ln.split()
        if len(tk) < 15: continue
        name = tk[1].lstrip(':'); cls = tk[-1].strip(':*')
        x1, y1, x2, y2 = map(float, tk[2:6])
        segs.append((name, cls, x1, y1, x2, y2))
        if cur and cur['n'] == name and cur['c'] == cls and abs(cur['p'][-2] - x1) < 1e-6 and abs(cur['p'][-1] - y1) < 1e-6:
            cur['p'] += [x2, y2]
        else:
            cur = {'n': name, 'c': cls, 'p': [x1, y1, x2, y2]}; lines.append(cur)
    out = []
    for L in lines:
        out.append({'n': L['n'], 'c': L['c'], 'k': KIND[L['c']], 'p': [round(v, 2) for v in L['p']]})
    return out, segs

# ---------- 거리 계산 (통계용) ----------
R = 6371.0
def xyz(lat, lon):
    a, b = math.radians(lat), math.radians(lon)
    return (math.cos(a) * math.cos(b), math.cos(a) * math.sin(b), math.sin(a))

def boundary_samples(segs, step_km=10):
    pts = []
    for _, _, x1, y1, x2, y2 in segs:
        A, B = xyz(y1, x1), xyz(y2, x2)
        dot = max(-1, min(1, sum(a * b for a, b in zip(A, B))))
        ang = math.acos(dot); n = max(1, int(ang * R / step_km))
        for i in range(n + 1):
            t = i / n
            if ang < 1e-9: P = A
            else:
                s = math.sin(ang)
                P = tuple(math.sin((1 - t) * ang) / s * a + math.sin(t * ang) / s * b for a, b in zip(A, B))
            pts.append(P)
    grid = {}
    for P in pts:
        lat = math.degrees(math.asin(max(-1, min(1, P[2])))); lon = math.degrees(math.atan2(P[1], P[0]))
        grid.setdefault((int((lat + 90) // 2), int((lon + 180) // 2) % 180), []).append(P)
    return grid

def near_km(grid, lat, lon, maxkm=0):
    """가장 가까운 경계 표본점까지 거리(km). maxkm=0 이면 전체를 찾는다."""
    P = xyz(lat, lon); best = 1e9
    def scan(cells):
        nonlocal best
        for Q in cells:
            d = sum(a * b for a, b in zip(P, Q))
            dist = math.acos(max(-1, min(1, d))) * R
            if dist < best: best = dist
    if maxkm:
        gi, gj = int((lat + 90) // 2), int((lon + 180) // 2)
        ri = math.ceil(maxkm / 222) + 1
        c = math.cos(math.radians(min(89, abs(lat) + 2 * ri)))
        rj = 90 if c < 0.05 else min(90, math.ceil(ri / c) + 1)
        for di in range(-ri, ri + 1):
            for dj in range(-rj, rj + 1):
                scan(grid.get((gi + di, (gj + dj) % 180), ()))
        return best
    for cells in grid.values(): scan(cells)
    return best

def nearest_seg(segs, lat, lon):
    best = (1e9, None)
    for sg in segs:
        for la, lo in ((sg[3], sg[2]), (sg[5], sg[4])):
            d = math.acos(max(-1, min(1, sum(a * b for a, b in zip(xyz(lat, lon), xyz(la, lo)))))) * R
            if d < best[0]: best = (d, sg)
    return best

# ---------- 3. 지진 ----------
def build_quakes():
    rows = list(csv.DictReader(open(os.path.join(RAW, 'usgs_m6_2000_2025.csv'), encoding='utf-8')))
    out = []
    for r in rows:
        if r['type'] != 'earthquake': continue
        out.append([round(float(r['latitude']), 2), round(float(r['longitude']), 2), round(float(r['depth'])), float(r['mag']), int(r['time'][:4])])
    return out

# ---------- 4. 화산 ----------
def build_volc():
    d = json.loads(rd('gvp_holocene.json'))
    out = []
    for f in d['features']:
        p = f['properties']
        out.append([round(p['Latitude'], 2), round(p['Longitude'], 2), p['Volcano_Name'], p['Country'], p.get('Primary_Volcano_Type') or ''])
    return out

# ---------- 5. 도시 경로 ----------
CITIES = ['서울', '뭄바이', '시드니', '뉴욕', '상파울루', '라고스']
def build_cities():
    tr = {}
    for t in TIMES:
        c = json.loads(rd(f'cities_{t}.json'))['coordinates']
        tr[str(t)] = [[round(x, 2), round(y, 2)] for x, y in c]
    return {'names': CITIES, 'track': tr}

# ---------- 6. 판 이름표 위치 확인 (PB2002_plates.json 안에 있는지) ----------
LABELS = [  # code, 이름, lat, lon  (이름표를 놓을 자리 — 판 안쪽인지 아래에서 확인)
    ('PA', '태평양판', -5, -150), ('NA', '북아메리카판', 50, -100), ('EU', '유라시아판', 55, 60),
    ('AF', '아프리카판', 5, 15), ('AN', '남극판', -75, 60), ('IN', '인도판', 12, 78),
    ('AU', '오스트레일리아판', -25, 130), ('SA', '남아메리카판', -15, -55), ('NZ', '나스카판', -20, -90),
    ('CO', '코코스판', 8, -95), ('PS', '필리핀해판', 18, 132), ('AR', '아라비아판', 23, 46),
    ('CA', '카리브판', 15, -75), ('SO', '소말리아판', -5, 40), ('AM', '아무르판', 45, 120), ('OK', '오호츠크판', 55, 150),
    ('JF', '후안데푸카판', 46, -128), ('SC', '스코샤판', -57, -45),
]
def pip(lat, lon, ring):
    ins = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        if (y1 > lat) != (y2 > lat):
            x = x1 + (lat - y1) * (x2 - x1) / (y2 - y1)
            if lon < x: ins = not ins
    return ins
def plate_of(feats, lat, lon):
    for f in feats:
        g = f['geometry']; polys = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
        for p in polys:
            if pip(lat, lon, p[0]): return f['properties']['Code']
    return None

if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    build_coast()
    bounds, segs = build_bounds()
    print('boundary lines', len(bounds), 'steps', len(segs))
    km = {'D': 0, 'C': 0, 'T': 0}
    for L in bounds:
        p = L['p']
        for i in range(0, len(p) - 2, 2):
            km[L['k']] += math.acos(max(-1, min(1, sum(a * b for a, b in zip(xyz(p[i + 1], p[i]), xyz(p[i + 3], p[i + 2])))))) * R
    grid = boundary_samples(segs)
    quakes = build_quakes(); volc = build_volc()
    TH = [100, 200, 300, 500]
    qd = [near_km(grid, q[0], q[1], 500) for q in quakes]
    vd = [near_km(grid, v[0], v[1], 500) for v in volc]
    near = {str(t): [sum(1 for d in qd if d <= t), sum(1 for d in vd if d <= t)] for t in TH}
    for t in TH: print(f'  <= {t} km: quakes {near[str(t)][0]}/{len(quakes)}, volcanoes {near[str(t)][1]}/{len(volc)}')
    feats = json.loads(rd('PB2002_plates.json'))['features']
    for code, nm, la, lo in LABELS:
        got = plate_of(feats, la, lo)
        print('label', code, '->', got, 'OK' if got == code else '<<< CHECK')
    seoul = plate_of(feats, 37.57, 126.98); print('Seoul plate:', seoul, 'nearest step', nearest_seg(segs, 37.57, 126.98), 'Hawaii', nearest_seg(segs, 19.421, -155.287))
    data = {
        'bounds': bounds,
        'boundKm': {k: round(v) for k, v in km.items()},
        'quakes': quakes, 'quakeRange': [2000, 2025], 'quakeMinMag': 6,
        'volc': volc,
        'stat': {'qTotal': len(quakes), 'vTotal': len(volc), 'near': near,
                 # 가까운 판 경계까지 거리(km): 하와이 킬라우에아(GVP 좌표 19.421,-155.287), 서울
                 'hawaiiKm': round(near_km(grid, 19.421, -155.287, 0), -1), 'seoulKm': round(near_km(grid, 37.57, 126.98, 0), -1)},
        'labels': [[c, n, la, lo] for c, n, la, lo in LABELS],
        'seoulPlate': seoul,
        'cities': build_cities(),
    }
    s = ('/* 판 경계: Bird (2003) PB2002, G3 4(3):1027 doi:10.1029/2001GC000252 — PB2002_steps.dat 의 경계 종류 코드(OSR,CRB=발산 / SUB,OCB,CCB=수렴 / OTF,CTF=변환).\n'
         '   지진: USGS FDSN event API, 2000-01-01~2025-12-31, 규모 6 이상 [위도,경도,깊이km,규모,연도].\n'
         '   화산: Smithsonian GVP Volcanoes of the World, 완신세(Holocene) 화산 [위도,경도,이름,나라,종류].\n'
         '   도시 경로: GPlates Web Service reconstruct_points, MULLER2019. 통계(stat)는 tools/plates_build.py 에서 계산. */\n'
         'window.DATA_PLATES=' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n')
    open(os.path.join(OUT, 'plates_layers.js'), 'w', encoding='utf-8').write(s)
    print('layers bytes', len(s.encode()))
