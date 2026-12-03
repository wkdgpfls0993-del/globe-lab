# -*- coding: utf-8 -*-
"""시차와 날짜변경선 데이터 만들기 (표준 라이브러리만 사용)

원본 (퍼블릭 도메인, Natural Earth, nvkelso/natural-earth-vector 저장소):
  https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_time_zones.geojson
  https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_geographic_lines.geojson
내려받은 파일 위치: tools/raw/timezones/

결과: data/timezones_data.js  (window.DATA_TZ = {...})
  - grid: 실제 시간대 다각형을 0.25° 격자(1440x720, 등장방형: 가로 경도 -180→180, 세로 위도 90→-90)로 칠한 결과.
          행마다 [길이, 지물번호, 길이, 지물번호, ...] (지물번호 255 = 자료 없음)
  - feats: 지물번호 → [zone(UTC와의 차, 시간), places(자료 속 지역 이름)]
  - idl: 날짜변경선(International Date Line) 선 조각들, [[lon,lat],...] (소수 2자리)
실행: python -I tools/timezones_build.py   (이 폴더에서)
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, 'raw', 'timezones')
OUT = os.path.join(HERE, '..', 'data', 'timezones_data.js')
W, H = 1440, 720
STEP = 360.0 / W


def rasterize(rings, grid, val):
    """짝홀 규칙 스캔라인 채우기. rings: [[(lon,lat),...],...]"""
    rows = {}
    for ring in rings:
        n = len(ring)
        for i in range(n - 1 if ring[0] == ring[-1] else n):
            x1, y1 = ring[i]
            x2, y2 = ring[(i + 1) % n]
            if y1 == y2:
                continue
            ylo, yhi = (y1, y2) if y1 < y2 else (y2, y1)
            # 행 중심 위도 yc = 90 - (r+0.5)*STEP 가 [ylo, yhi) 안에 드는 행
            r_start = int((90 - yhi) / STEP - 0.5)
            r_end = int((90 - ylo) / STEP - 0.5) + 1
            for r in range(max(0, r_start), min(H - 1, r_end) + 1):
                yc = 90 - (r + 0.5) * STEP
                if ylo <= yc < yhi:
                    x = x1 + (yc - y1) * (x2 - x1) / (y2 - y1)
                    rows.setdefault(r, []).append(x)
    for r, xs in rows.items():
        xs.sort()
        row = grid[r]
        for k in range(0, len(xs) - 1, 2):
            c0 = int(round((xs[k] + 180) / STEP))
            c1 = int(round((xs[k + 1] + 180) / STEP))
            for c in range(max(0, c0), min(W, c1)):
                row[c] = val


def main():
    tz = json.load(open(os.path.join(RAW, 'ne_10m_time_zones.geojson'), encoding='utf-8'))
    grid = [[255] * W for _ in range(H)]
    feats = []
    for i, f in enumerate(tz['features']):
        p, g = f['properties'], f['geometry']
        feats.append([p['zone'], p.get('places') or ''])
        polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
        rings = [[tuple(pt[:2]) for pt in ring] for poly in polys for ring in poly]
        rasterize(rings, grid, i)
    rle = []
    for row in grid:
        out, cur, n = [], row[0], 0
        for v in row:
            if v == cur:
                n += 1
            else:
                out += [n, cur]; cur, n = v, 1
        out += [n, cur]
        rle.append(out)
    empty = sum(row.count(255) for row in grid)

    gl = json.load(open(os.path.join(RAW, 'ne_10m_geographic_lines.geojson'), encoding='utf-8'))
    idl = []
    for f in gl['features']:
        if f['properties']['name'] != 'International Date Line':
            continue
        g = f['geometry']
        lines = g['coordinates'] if g['type'] == 'MultiLineString' else [g['coordinates']]
        for ln in lines:
            pts = [[round(x, 2), round(y, 2)] for x, y in (pt[:2] for pt in ln)]
            simp = [pts[0]]
            for k in range(1, len(pts) - 1):
                a, b, c = simp[-1], pts[k], pts[k + 1]
                cross = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
                if abs(cross) > 1e-6:
                    simp.append(b)
            simp.append(pts[-1])
            idl.append(simp)

    data = {
        'src': 'Natural Earth 1:10m Time Zones / Geographic Lines (public domain)',
        'w': W, 'h': H, 'grid': rle, 'feats': feats, 'idl': idl,
    }
    with open(OUT, 'w', encoding='utf-8') as fo:
        fo.write('/* 시간대·날짜변경선 데이터. 만든 스크립트: tools/timezones_build.py\n'
                 '   출처: Natural Earth ne_10m_time_zones, ne_10m_geographic_lines (퍼블릭 도메인)\n'
                 '   https://github.com/nvkelso/natural-earth-vector */\n')
        fo.write('window.DATA_TZ=' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n')
    print('features', len(feats), 'empty px', empty, 'idl parts', len(idl), 'idl pts', sum(map(len, idl)),
          'bytes', os.path.getsize(OUT))


if __name__ == '__main__':
    main()
