# -*- coding: utf-8 -*-
"""
해수면 상승 페이지용 고도 자료 만들기 (표준 라이브러리만 사용)

원본: NOAA NCEI(옛 NGDC) ETOPO1 1분 격자
  - 얼음 윗면 고도  : ERDDAP etopo180        (변수 altitude, 정수 m)
  - 기반암(얼음 밑) : ERDDAP noaa_ngdc_d374_30ba_3613 = ETOPO1_Bed_g_gmt4 (변수 z, m)
  (같은 서버의 etopo1_bedrock 은 pacioos 서버로 넘겨져 응답이 없었다)
  서버: https://upwell.pfeg.noaa.gov/erddap/griddap/
  STRIDE=10 → 10분(1/6°) 간격으로 한 점씩 뽑는다(평균이 아니라 표본점). 적도에서 약 18.5 km.

인코딩(8비트 회색 PNG, 가로 2160 = 경도 -180→179.833, 세로 1081 = 위도 90→-90):
  0       : 고도 ≤ 0 m (바다, 또는 이미 해수면보다 낮은 땅 / 호수 바닥 — 구분 못 함)
  1..120  : 육지 고도(m). ETOPO1 은 1 m 단위 정수라 그대로 쓴다.
  200     : 고도 > 120 m 인 땅(얼음 아님)
  201     : 그린란드 빙상(얼음 두께 = 얼음 윗면 - 기반암 > 0, 북반구)
  202     : 남극 빙상(같은 기준, 남반구. 떠 있는 빙붕도 포함됨)

결과: data/sealevel_elev.js  →  window.DATA_SEALEVEL = {...}
실행: python tools/sealevel_elev.py   (원본 CSV 는 tools/raw/sealevel/ 에 저장·재사용)
"""
import os, sys, struct, zlib, base64, json, urllib.request, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW = os.path.join(HERE, 'raw', 'sealevel')
OUT = os.path.join(ROOT, 'data', 'sealevel_elev.js')
BASE = 'https://upwell.pfeg.noaa.gov/erddap/griddap/'
STRIDE = 10
STEP = STRIDE / 60.0                 # 1/6 도
W = 2160                             # 경도 -180 .. 180-1/6
H = 1081                             # 위도 90 .. -90

os.makedirs(RAW, exist_ok=True)


def fetch(ds, var, lat0, lat1, fname):
    path = os.path.join(RAW, fname)
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        return path
    url = (f'{BASE}{ds}.csv?{var}[({lat0}):{STRIDE}:({lat1})][(-180):{STRIDE}:(180)]')
    for k in range(4):
        try:
            print('GET', url, flush=True)
            with urllib.request.urlopen(url, timeout=600) as r:
                data = r.read()
            with open(path, 'wb') as f:
                f.write(data)
            return path
        except Exception as e:
            print('  retry', k, e, flush=True)
            time.sleep(5)
    sys.exit('download failed: ' + url)


def read_csv(path, grid):
    """ERDDAP csv: 1행 이름, 2행 단위, 이후 lat,lon,value"""
    with open(path, encoding='utf-8') as f:
        f.readline(); f.readline()
        for line in f:
            a = line.strip().split(',')
            if len(a) < 3 or a[2] in ('', 'NaN'):
                continue
            lat, lon, v = float(a[0]), float(a[1]), float(a[2])
            j = round((90 - lat) / STEP)
            i = round((lon + 180) / STEP)
            if i >= W:          # 경도 180 = -180 과 같은 열
                continue
            grid[j * W + i] = v


def band_list(lo, hi, rows=120):
    """위도 lo..hi 를 rows 행씩 나눈 (시작, 끝) 목록 (격자점에 맞춤)"""
    out, a = [], lo
    while a <= hi + 1e-9:
        b = min(hi, a + (rows - 1) * STEP)
        out.append((round(a, 6), round(b, 6)))
        a = b + STEP
    return out


def fmt(x):
    s = ('%.6f' % x).rstrip('0').rstrip('.')
    return s


def main():
    ice = [None] * (W * H)
    for (a, b) in band_list(-90.0, 90.0):
        p = fetch('etopo180', 'altitude', fmt(a), fmt(b), f'ice_{fmt(a)}_{fmt(b)}.csv')
        read_csv(p, ice)
    bed = [None] * (W * H)
    # 빙상은 남극(-90~-60)과 그린란드(58~84)에만 있다 → 그 위도만 기반암을 받는다
    for (a, b) in band_list(-90.0, -60.0) + band_list(58.0, 84.0):
        p = fetch('noaa_ngdc_d374_30ba_3613', 'z', fmt(a), fmt(b), f'bed_{fmt(a)}_{fmt(b)}.csv')
        read_csv(p, bed)

    miss = sum(1 for v in ice if v is None)
    print('missing ice cells', miss)

    code = bytearray(W * H)
    nG = nA = 0
    for k in range(W * H):
        e = ice[k]
        if e is None:
            e = 0
        bb = bed[k]
        thick = (e - bb) if bb is not None else 0
        lat = 90 - (k // W) * STEP
        lon = -180 + (k % W) * STEP
        # 북쪽은 그린란드 섬 범위만 빙상으로 본다(배핀섬 등 캐나다 쪽 작은 차이 제외)
        greenland_box = (-75 <= lon <= -10) and not (lon < -60 and lat < 74)
        if bb is not None and thick > 0 and (lat < 0 or greenland_box):
            if lat > 0:
                code[k] = 201; nG += 1
            else:
                code[k] = 202; nA += 1
            continue
        if e <= 0:
            code[k] = 0
        elif e <= 120:
            code[k] = int(round(e))
        else:
            code[k] = 200
    print('greenland ice cells', nG, 'antarctic ice cells', nA)

    # PNG(회색 8비트) 직접 쓰기. 각 행 앞에 필터 1(Sub) 을 붙여 압축률을 높인다
    raw = bytearray()
    for j in range(H):
        row = code[j * W:(j + 1) * W]
        raw.append(1)
        prev = 0
        for v in row:
            raw.append((v - prev) & 255); prev = v
    def chunk(t, d):
        c = struct.pack('>I', len(d)) + t + d
        return c + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 0, 0, 0, 0)) \
        + chunk(b'IDAT', zlib.compress(bytes(raw), 9)) + chunk(b'IEND', b'')
    with open(os.path.join(RAW, 'sealevel_elev.png'), 'wb') as f:
        f.write(png)

    meta = {
        'w': W, 'h': H, 'step': STEP, 'lon0': -180, 'lat0': 90,
        'codes': {'sea': 0, 'landMax': 120, 'high': 200, 'iceGreenland': 201, 'iceAntarctica': 202},
        'source': 'NOAA NCEI ETOPO1 (Ice Surface: ERDDAP etopo180, Bedrock: ERDDAP noaa_ngdc_d374_30ba_3613), '
                  '1/6° 간격 표본점, https://upwell.pfeg.noaa.gov/erddap/',
        'made': time.strftime('%Y-%m-%d'),
    }
    js = ('/* 해수면 상승 페이지 고도 자료. tools/sealevel_elev.py 로 생성.\n'
          '   png: 8비트 회색 PNG(data URI). 0=바다(고도≤0), 1~120=육지 고도(m), 200=120m 초과 땅,\n'
          '   201=그린란드 빙상, 202=남극 빙상. 가로=경도 -180→, 세로=위도 90→-90, 간격 1/6° */\n'
          'window.DATA_SEALEVEL = ' + json.dumps(meta, ensure_ascii=False)[:-1]
          + ',"png":"data:image/png;base64,' + base64.b64encode(png).decode() + '"};\n')
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write(js)
    print('png bytes', len(png), 'js bytes', os.path.getsize(OUT))


if __name__ == '__main__':
    main()
