# -*- coding: utf-8 -*-
"""
북극항로 vs 수에즈 항로 주제(topics/routes.html) 데이터 만들기  — 표준 라이브러리만 사용

1) 두 항로의 경유점(위도, 경도)을 정의하고, 경유점 사이 큰원을 0.05° 간격으로 쪼개
   Natural Earth 1:50m 육지(raw/routes/ne_50m_land.geojson)와 겹치는지 검사한다.
   (수에즈 운하 구간, 출발·도착 항구 바로 앞 구간은 육지와 붙어 있으므로 검사에서 뺀다)
2) 경유점 큰원 거리 합을 계산해 출력한다(페이지도 같은 방식으로 다시 계산한다).
3) NSIDC Sea Ice Index v4(G02135) 월별 바다얼음 범위 shapefile(극 입체 투영, 미터)을
   읽어 km 정수 좌표로 줄여 data/routes_ice.js 에 담는다.
   또 3월·9월 범위 표(csv)에서 1979~최근 값과 9월 추세(10년당 %)를 계산해 담는다.

원본: tools/raw/routes/
  extent_N_YYYYMM_polygon_v4.0.zip   https://noaadata.apps.nsidc.org/NOAA/G02135/north/monthly/shapefiles/shp_extent/
  median_extent_N_MM_1981-2010_polyline_v4.0.zip   .../shapefiles/shp_median/
  N_03_extent_v4.0.csv, N_09_extent_v4.0.csv        https://noaadata.apps.nsidc.org/NOAA/G02135/north/monthly/data/
  ne_50m_land.geojson  https://github.com/nvkelso/natural-earth-vector (검사용, 페이지에 넣지 않음)
실행: python -I tools/routes_build.py
"""
import json, math, os, struct, zipfile, io, sys

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, 'raw', 'routes')
OUT = os.path.join(HERE, '..', 'data')

# ---------------------------------------------------------------
# 1. 경유점 — [위도, 경도, 이름(있으면 이름표)]
#    이름이 있는 점은 해협·운하·바다 이름표 자리로 쓴다.
# ---------------------------------------------------------------
NSR = [
    [35.02, 129.08, '부산항'],
    [35.25, 129.55, '대한해협'],
    [37.9, 133.0, '동해'],
    [40.7, 139.3, None],
    [41.33, 140.0, None],
    [41.55, 140.5, '쓰가루 해협'],
    [41.62, 141.0, None],
    [41.6, 141.7, None],
    [41.5, 143.0, None],
    [42.6, 147.0, None],
    [46.0, 153.5, '태평양 북서부'],
    [50.4, 158.6, None],
    [53.4, 162.0, None],
    [55.2, 164.7, None],
    [58.0, 166.5, None],
    [60.0, 172.0, '베링해'],
    [62.3, -178.5, None],
    [63.2, -174.0, None],
    [64.05, -172.2, None],
    [65.0, -169.9, None],
    [65.85, -169.2, '베링 해협'],
    [67.2, -170.3, '추코트해'],
    [69.0, -176.0, None],
    [69.85, -179.9, None],
    [70.25, 176.8, None],
    [70.7, 171.0, '동시베리아해'],
    [71.5, 160.0, None],
    [72.8, 152.0, None],
    [73.95, 146.5, None],
    [74.4, 144.0, None],
    [74.4, 140.6, '산니코프 해협'],
    [74.3, 137.0, None],
    [75.0, 128.0, '랍테프해'],
    [76.6, 116.0, None],
    [77.75, 110.0, None],
    [77.93, 106.0, None],
    [77.95, 104.4, '빌키츠키 해협'],
    [77.9, 102.5, None],
    [77.6, 99.0, None],
    [76.8, 93.0, None],
    [75.6, 86.0, '카라해'],
    [74.3, 76.0, None],
    [74.0, 70.3, None],
    [72.6, 66.3, None],
    [71.0, 60.6, None],
    [70.55, 58.3, '카라 해협'],
    [70.3, 55.5, None],
    [70.9, 45.0, '바렌츠해'],
    [71.0, 33.0, None],
    [71.45, 25.8, '노르카프(노르웨이 북쪽 끝)'],
    [70.4, 18.0, None],
    [68.3, 10.5, '노르웨이해'],
    [64.0, 5.5, None],
    [61.0, 3.6, None],
    [57.5, 4.6, '북해'],
    [54.0, 4.3, None],
    [52.3, 3.7, None],
    [51.98, 4.02, '로테르담항'],
]

SUEZ = [
    [35.02, 129.08, '부산항'],
    [34.6, 129.0, None],
    [33.6, 127.7, None],
    [32.6, 126.6, None],
    [29.0, 123.5, '동중국해'],
    [25.0, 120.05, '대만 해협'],
    [23.0, 118.6, None],
    [19.0, 114.5, '남중국해'],
    [12.0, 110.6, None],
    [7.0, 106.0, None],
    [3.0, 105.0, None],
    [1.35, 104.6, None],
    [1.2, 104.25, '싱가포르 해협'],
    [1.17, 103.8, None],
    [1.18, 103.45, None],
    [2.0, 102.0, '믈라카 해협'],
    [3.2, 100.6, None],
    [5.0, 98.9, None],
    [6.3, 95.0, None],
    [5.5, 81.0, '스리랑카 남쪽'],
    [7.6, 73.2, '인도양'],
    [13.3, 54.0, None],
    [12.5, 48.0, '아덴만'],
    [12.2, 44.6, None],
    [12.58, 43.38, '바브엘만데브 해협'],
    [13.3, 42.95, None],
    [15.0, 41.9, None],
    [20.0, 38.6, '홍해'],
    [24.0, 36.5, None],
    [27.0, 34.4, None],
    [27.68, 33.95, None],
    [28.5, 33.0, None],
    [29.5, 32.62, None],
    [29.93, 32.57, None],   # 수에즈(운하 남쪽 입구)
    [30.35, 32.38, '수에즈 운하'],
    [30.58, 32.32, None],
    [31.27, 32.31, None],   # 포트사이드(운하 북쪽 입구)
    [31.6, 32.3, None],
    [34.2, 24.0, '지중해'],
    [35.5, 14.5, None],
    [37.4, 11.4, '시칠리아 해협'],
    [37.8, 9.5, None],
    [37.5, 3.0, None],
    [36.0, -4.0, None],
    [36.0, -5.0, None],
    [35.97, -5.6, '지브롤터 해협'],
    [35.9, -6.3, None],
    [36.7, -9.5, None],
    [39.0, -10.2, None],
    [43.3, -9.8, None],
    [46.3, -7.0, '비스케이만'],
    [48.6, -5.6, None],
    [49.8, -3.0, '영국 해협'],
    [50.3, 0.5, None],
    [51.0, 1.45, '도버 해협'],
    [51.6, 2.6, None],
    [51.98, 4.02, '로테르담항'],
]
# 육지 검사에서 빼는 구간(경유점 번호 i → i+1): 항구 바로 앞, 수에즈 운하
SKIP = {
    'nsr': {0, len(NSR) - 2},
    'suez': {0, len(SUEZ) - 2, 32, 33, 34, 35, 36},
}

R_KM = 6371.0
NM_KM = 1.852


def dist_km(a, b):
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R_KM * math.asin(min(1, math.sqrt(h)))


def v3(lat, lon):
    la, lo = math.radians(lat), math.radians(lon)
    return (math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la))


def gc_points(a, b, step=0.05):
    va, vb = v3(*a[:2]), v3(*b[:2])
    dot = max(-1, min(1, sum(x * y for x, y in zip(va, vb))))
    ang = math.acos(dot)
    n = max(1, int(math.ceil(math.degrees(ang) / step)))
    out = []
    for i in range(n + 1):
        t = i / n
        if ang < 1e-9:
            v = va
        else:
            s = math.sin(ang)
            k1, k2 = math.sin((1 - t) * ang) / s, math.sin(t * ang) / s
            v = tuple(k1 * x + k2 * y for x, y in zip(va, vb))
        out.append((math.degrees(math.asin(max(-1, min(1, v[2])))), math.degrees(math.atan2(v[1], v[0]))))
    return out


def load_land():
    with open(os.path.join(RAW, 'ne_50m_land.geojson'), encoding='utf-8') as f:
        gj = json.load(f)
    polys = []
    for ft in gj['features']:
        g = ft['geometry']
        parts = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
        for p in parts:
            ring = p[0]
            xs = [c[0] for c in ring]; ys = [c[1] for c in ring]
            polys.append((min(xs), max(xs), min(ys), max(ys), p))
    return polys


def in_ring(x, y, ring):
    c = False
    n = len(ring)
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            c = not c
        j = i
    return c


def on_land(lat, lon, polys):
    for x0, x1, y0, y1, p in polys:
        if x0 <= lon <= x1 and y0 <= lat <= y1:
            if in_ring(lon, lat, p[0]) and not any(in_ring(lon, lat, h) for h in p[1:]):
                return True
    return False


def check_route(name, pts, polys):
    bad = []
    for i in range(len(pts) - 1):
        if i in SKIP[name]:
            continue
        for la, lo in gc_points(pts[i], pts[i + 1]):
            if on_land(la, lo, polys):
                bad.append((i, round(la, 2), round(lo, 2)))
    return bad


# ---------------------------------------------------------------
# 3. shapefile 읽기 (Polygon=5, PolyLine=3 만)
# ---------------------------------------------------------------
def read_shp(zpath):
    z = zipfile.ZipFile(zpath)
    name = [n for n in z.namelist() if n.endswith('.shp')][0]
    b = z.read(name)
    pos = 100
    shapes = []
    while pos < len(b):
        _, clen = struct.unpack('>ii', b[pos:pos + 8])
        rec = b[pos + 8: pos + 8 + clen * 2]
        pos += 8 + clen * 2
        st = struct.unpack('<i', rec[:4])[0]
        if st not in (3, 5):
            continue
        nparts, npts = struct.unpack('<ii', rec[36:44])
        parts = list(struct.unpack('<%di' % nparts, rec[44:44 + 4 * nparts]))
        off = 44 + 4 * nparts
        xy = struct.unpack('<%dd' % (2 * npts), rec[off: off + 16 * npts])
        parts.append(npts)
        for k in range(nparts):
            ring = []
            for q in range(parts[k], parts[k + 1]):
                ring.append(int(round(xy[2 * q] / 1000)))   # m → km
                ring.append(int(round(xy[2 * q + 1] / 1000)))
            shapes.append(ring)
    return shapes


def read_csv(path):
    rows = []
    with open(path, encoding='utf-8') as f:
        next(f)
        for line in f:
            c = [s.strip() for s in line.split(',')]
            if len(c) < 6:
                continue
            y, ext = int(c[0]), float(c[4])
            if ext < 0:      # 결측(-9999)
                continue
            rows.append([y, ext])
    return rows


def trend(rows):
    """최소제곱 직선 기울기(백만 km²/년)와 1981~2010 평균"""
    xs = [r[0] for r in rows]; ys = [r[1] for r in rows]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sl = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    base = [r[1] for r in rows if 1981 <= r[0] <= 2010]
    base = sum(base) / len(base)
    return sl, base


def main():
    polys = load_land()
    ok = True
    for name, pts in (('nsr', NSR), ('suez', SUEZ)):
        bad = check_route(name, pts, polys)
        tot = sum(dist_km(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
        print(f'{name}: {len(pts)}점, {tot:,.0f} km = {tot / NM_KM:,.0f} 해리, 육지 겹침 {len(bad)}점')
        segs = {}
        for i, la, lo in bad:
            segs.setdefault(i, []).append((la, lo))
        for i, v in segs.items():
            ok = False
            print(f'   구간 {i} {pts[i][:2]}→{pts[i+1][:2]}: {len(v)}점 예 {v[:3]}')
    gc = dist_km(NSR[0], NSR[-1])
    print(f'부산→로테르담 큰원 거리 {gc:,.0f} km')

    paths = {
        'nsr': [[p[0], p[1], p[2]] if p[2] else [p[0], p[1]] for p in NSR],
        'suez': [[p[0], p[1], p[2]] if p[2] else [p[0], p[1]] for p in SUEZ],
        'landCheck': 'Natural Earth 1:50m 육지와 겹치지 않음(운하·항구 앞 구간 제외)' if ok else '육지 겹침 있음 — 확인 필요',
    }
    with open(os.path.join(OUT, 'routes_paths.js'), 'w', encoding='utf-8') as f:
        f.write('/* 부산→로테르담 두 항로 경유점 [위도, 경도, 이름표]. tools/routes_build.py 가 만듦.\n'
                '   단순화한 경유점이며 실제 항로와 다를 수 있다. */\n')
        f.write('window.DATA_ROUTES = ' + json.dumps(paths, ensure_ascii=False, separators=(',', ':')) + ';\n')

    ice = {}
    for key, fn in (('2026-03', 'extent_N_202603_polygon_v4.0.zip'), ('2026-09', 'extent_N_202609_polygon_v4.0.zip'),
                    ('1980-03', 'extent_N_198003_polygon_v4.0.zip'), ('1980-09', 'extent_N_198009_polygon_v4.0.zip')):
        ice[key] = read_shp(os.path.join(RAW, fn))
    med = {}
    for key, fn in (('03', 'median_extent_N_03_1981-2010_polyline_v4.0.zip'), ('09', 'median_extent_N_09_1981-2010_polyline_v4.0.zip')):
        med[key] = read_shp(os.path.join(RAW, fn))
    mar, sep = read_csv(os.path.join(RAW, 'N_03_extent_v4.0.csv')), read_csv(os.path.join(RAW, 'N_09_extent_v4.0.csv'))
    sl, base = trend(sep)
    sl3, base3 = trend(mar)
    data = {
        'proj': 'NSIDC 극 입체 투영(북극, EPSG:3411 계열): 중심경도 -45°, 표준위도 70°, Hughes 1980 타원체, 단위 km',
        'ice': ice, 'median': med,
        'extent': {'03': mar, '09': sep},
        'trend': {
            '09': {'slope': round(sl, 4), 'base8110': round(base, 3), 'pctPerDecade': round(sl * 10 / base * 100, 1)},
            '03': {'slope': round(sl3, 4), 'base8110': round(base3, 3), 'pctPerDecade': round(sl3 * 10 / base3 * 100, 1)},
        },
        'source': 'NSIDC Sea Ice Index, Version 4 (G02135), Fetterer et al.',
    }
    print('9월 추세', data['trend']['09'], '3월 추세', data['trend']['03'])
    print('9월 최근', sep[-3:], '3월 최근', mar[-3:])
    with open(os.path.join(OUT, 'routes_ice.js'), 'w', encoding='utf-8') as f:
        f.write('/* NSIDC Sea Ice Index v4 (G02135) 월별 북극 바다얼음 범위(농도 15% 이상 칸) 다각형.\n'
                '   좌표는 극 입체 투영 x,y (km). tools/routes_build.py 가 만듦.\n'
                '   https://nsidc.org/data/g02135 */\n')
        f.write('window.DATA_ICE = ' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n')
    for fn in ('routes_paths.js', 'routes_ice.js'):
        print(fn, os.path.getsize(os.path.join(OUT, fn)), 'bytes')


if __name__ == '__main__':
    main()
