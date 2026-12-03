# 대륙 이동과 판 구조론 — 원본 자료 내려받기 (표준 라이브러리만)
# 1) GPlates 웹 서비스: 과거 해안선 (MULLER2019 모델), 0~250 Ma 10 Ma 간격
# 2) PB2002 판 경계 (Bird 2003) — github fraxen/tectonicplates
# 3) USGS 지진 목록 (규모 6 이상, 2000~2025년)
# 4) Smithsonian GVP 완신세(Holocene) 화산 목록 (WFS GeoJSON)
# 실행: python tools/plates_download.py   (결과: tools/raw/plates/)
import os, urllib.request, time

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, 'raw', 'plates')
os.makedirs(RAW, exist_ok=True)

def get(url, name, force=False):
    path = os.path.join(RAW, name)
    if os.path.exists(path) and os.path.getsize(path) > 50 and not force:
        print('skip', name); return path
    print('GET', url)
    req = urllib.request.Request(url, headers={'User-Agent': 'edu-globe-script'})
    with urllib.request.urlopen(req, timeout=180) as r, open(path, 'wb') as f:
        f.write(r.read())
    print('  ->', name, os.path.getsize(path))
    time.sleep(0.5)
    return path

TIMES = list(range(0, 251, 10))
# 과거 위치를 따라가 볼 도시 (경도, 위도) — 순서는 plates_build.py 의 CITIES 와 같아야 한다
CITY_PTS = [(126.98, 37.57), (72.88, 19.08), (151.21, -33.87), (-74.0, 40.71), (-46.63, -23.55), (3.38, 6.52)]

def get_points():
    q = ','.join(f'{x},{y}' for x, y in CITY_PTS)
    for t in TIMES:
        get(f'https://gws.gplates.org/reconstruct/reconstruct_points/?points={q}&time={t}&model=MULLER2019', f'cities_{t}.json')

if __name__ == '__main__':
    for t in TIMES:
        get(f'https://gws.gplates.org/reconstruct/coastlines/?time={t}&model=MULLER2019', f'coast_{t}.json')
    get('https://raw.githubusercontent.com/fraxen/tectonicplates/master/GeoJSON/PB2002_boundaries.json', 'PB2002_boundaries.json')
    get('https://raw.githubusercontent.com/fraxen/tectonicplates/master/GeoJSON/PB2002_plates.json', 'PB2002_plates.json')
    get('https://raw.githubusercontent.com/fraxen/tectonicplates/master/LICENSE.md', 'tectonicplates_LICENSE.md')
    # 경계 종류(발산·수렴·변환)는 Bird 원본 'steps' 파일의 분류 코드로 정한다
    get('http://peterbird.name/oldFTP/PB2002/PB2002_steps.dat.txt', 'PB2002_steps.dat.txt')
    get('http://peterbird.name/oldFTP/PB2002/2001GC000252_readme.txt', 'PB2002_readme.txt')
    get('https://earthquake.usgs.gov/fdsnws/event/1/query?format=csv&starttime=2000-01-01&endtime=2025-12-31&minmagnitude=6&orderby=time-asc',
        'usgs_m6_2000_2025.csv')
    get('https://webservices.volcano.si.edu/geoserver/GVP-VOTW/ows?service=WFS&version=1.0.0&request=GetFeature'
        '&typeName=GVP-VOTW:Smithsonian_VOTW_Holocene_Volcanoes&outputFormat=application%2Fjson',
        'gvp_holocene.json')
    get_points()
