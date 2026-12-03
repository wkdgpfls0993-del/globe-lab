"""세계 인구와 도시 분포 페이지 데이터 만들기 → data/population_data.js

원본 (tools/raw/population/ 에 저장):
  - World Bank API, SP.POP.TOTL (총인구), 2023·2024·2025년
      https://api.worldbank.org/v2/country/all/indicator/SP.POP.TOTL?date=2025&format=json&per_page=400
  - World Bank API 나라 목록(집계 지역 구분용)
      https://api.worldbank.org/v2/country?format=json&per_page=400
  - Natural Earth 1:50m admin 0 countries (LABEL_X/LABEL_Y, CONTINENT, NAME_KO)
      https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson
  - UN DESA, World Urbanization Prospects 2025, File 18 (100 Largest Cities, Degree of Urbanisation)
      https://population.un.org/wup/assets/Download/Cities/WUP2025-F18-DEGURBA-100_Largest_Cities.xlsx

실행: python -I -X utf8 tools/population_build.py   (이 폴더 기준, 표준 라이브러리만)
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, 'raw', 'population')
OUT = os.path.join(HERE, '..', 'data', 'population_data.js')
sys.path.insert(0, HERE)
from population_xlsx import read_sheets  # noqa: E402

YEARS = [2025, 2024, 2023]          # 최신 연도부터 찾는다
CITY_YEAR = 2025
CITY_N = 30

CONT_KO = {'Asia': '아시아', 'Europe': '유럽', 'Africa': '아프리카', 'North America': '북아메리카',
           'South America': '남아메리카', 'Oceania': '오세아니아'}

# Natural Earth 에 없거나 대륙이 'Seven seas' 인 나라: World Bank 지역 + 지리적 위치로 정한다
CONT_FIX = {
    'MDV': 'Asia', 'MUS': 'Africa', 'SYC': 'Africa', 'COM': 'Africa', 'STP': 'Africa', 'CPV': 'Africa',
    'BHR': 'Asia', 'SGP': 'Asia', 'HKG': 'Asia', 'MAC': 'Asia', 'TUV': 'Oceania', 'GIB': 'Europe',
    'XKX': 'Europe', 'CHI': 'Europe', 'IMN': 'Europe', 'FRO': 'Europe', 'MCO': 'Europe', 'LIE': 'Europe',
    'AND': 'Europe', 'SMR': 'Europe', 'MLT': 'Europe', 'GIB': 'Europe',
}
# World Bank 코드와 Natural Earth 코드가 다른 경우
CODE_FIX = {'XKX': 'KOS', 'CHI': 'JEY'}  # 채널제도는 저지섬 위치로 대신한다

# 이름(한국어). Natural Earth NAME_KO 가 없을 때만 쓴다
NAME_FIX = {'CHI': '채널 제도', 'XKX': '코소보', 'HKG': '홍콩', 'MAC': '마카오', 'CHN': '중국', 'PRK': '북한',
            'TUR': '튀르키예', 'GIB': '지브롤터'}

CITY_KO = {
    'Jakarta': '자카르타', 'Dhaka': '다카', 'Tōkyō (Tokyo)': '도쿄', 'New Delhi': '뉴델리', 'Shanghai': '상하이',
    'Guangzhou': '광저우', 'Al-Qahirah (Cairo)': '카이로', 'Manila': '마닐라', 'Kolkata': '콜카타', 'Seoul': '서울',
    'Karachi': '카라치', 'Mumbai': '뭄바이', 'São Paulo': '상파울루', 'Ciudad de México (Mexico City)': '멕시코시티',
    'Lagos': '라고스', 'Beijing': '베이징', 'Krung Thep Maha Nakhon (Bangkok)': '방콕', 'Lahore': '라호르',
    'Moskva (Moscow)': '모스크바', 'Osaka': '오사카', 'New York City': '뉴욕', 'Bangalore': '벵갈루루',
    'Bengaluru': '벵갈루루', 'Chennai': '첸나이', 'Tehrān (Tehran)': '테헤란', 'Shenzhen': '선전',
    'Luanda': '루안다', 'Kinshasa': '킨샤사', 'Ho Chi Minh City': '호찌민', 'Thành phố Hồ Chí Minh (Ho Chi Minh City)': '호찌민',
    'Hyderabad': '하이데라바드', 'Bogotá': '보고타', 'Lima': '리마', 'Buenos Aires': '부에노스아이레스',
    'Chengdu': '청두', 'Istanbul': '이스탄불', 'Los Angeles': '로스앤젤레스', 'Rio de Janeiro': '리우데자네이루',
    'London': '런던', 'Paris': '파리', 'Nagoya': '나고야', 'Ahmedabad': '아마다바드', 'Surabaya': '수라바야',
    'Bandung': '반둥', 'Wuhan': '우한', 'Tianjin': '톈진', 'Chongqing': '충칭', 'Xi\'an': '시안',
    'Hà Nội (Hanoi)': '하노이', 'Hanoi': '하노이', 'Baghdad': '바그다드', 'Riyadh': '리야드', 'Nairobi': '나이로비',
    'Dar es Salaam': '다르에스살람', 'Johannesburg': '요하네스버그', 'Abidjan': '아비장', 'Addis Ababa': '아디스아바바',
    'Surat': '수라트', 'Pune': '푸네', 'Hangzhou': '항저우', 'Nanjing': '난징', 'Suzhou': '쑤저우',
    'Yangon': '양곤', 'Kabul': '카불', 'Faisalabad': '파이살라바드', 'Chittagong': '치타공',
}


def load(name):
    with open(os.path.join(RAW, name), encoding='utf-8') as f:
        return json.load(f)


def main():
    # ---- 나라 목록: 집계 지역(World, 소득 그룹 등) 빼기 ----
    meta = {c['id']: c for c in load('wb_country.json')[1]}
    real = {k: c for k, c in meta.items() if c['region']['value'] != 'Aggregates'}

    pops = {}
    for y in YEARS:
        for r in load(f'wb_pop_{y}.json')[1]:
            iso = r['countryiso3code']
            if r['value'] is None or not iso:
                continue
            pops.setdefault(iso, {})[y] = r['value']
    world = {y: pops['WLD'][y] for y in YEARS if y in pops.get('WLD', {})}

    # ---- Natural Earth 중심점 ----
    ne = load('ne_50m_admin_0_countries.geojson')['features']
    ne_by = {}
    for f in ne:
        p = f['properties']
        for k in ('WB_A3', 'ISO_A3_EH', 'ISO_A3', 'ADM0_A3'):
            v = p.get(k)
            if v and v != '-99' and v not in ne_by:
                ne_by[v] = p

    out, notes = [], []
    for iso, c in sorted(real.items()):
        vals = pops.get(iso, {})
        year = next((y for y in YEARS if y in vals), None)
        if year is None:
            notes.append(f'인구 값 없음: {iso} {c["name"]}')
            continue
        p = ne_by.get(CODE_FIX.get(iso, iso))
        if p:
            lat, lon = p['LABEL_Y'], p['LABEL_X']
            cont = p['CONTINENT']
            name = p.get('NAME_KO') or NAME_FIX.get(iso) or c['name']
            pos = 'NE'
        else:
            if c['latitude']:
                lat, lon = float(c['latitude']), float(c['longitude'])
            else:  # 좌표가 없으면 막대는 세우지 않고 합계에만 넣는다
                lat = lon = None
                notes.append(f'좌표 없음(막대 없음, 합계에는 포함): {iso} {c["name"]} {vals[year]}')
            cont = None
            name = NAME_FIX.get(iso) or c['name']
            pos = 'WB 수도'
            notes.append(f'Natural Earth 없음 → World Bank 수도 좌표: {iso} {c["name"]}')
        cont = CONT_FIX.get(iso, cont)
        if cont not in CONT_KO:
            notes.append(f'대륙 미정: {iso} {c["name"]} ({cont})')
            continue
        if NAME_FIX.get(iso):
            name = NAME_FIX[iso]
        out.append({'iso': iso, 'n': name, 'en': c['name'], 'c': CONT_KO[cont], 'lat': None if lat is None else round(lat, 2),
                    'lon': None if lon is None else round(lon, 2), 'pop': vals[year], 'y': year, 'pos': pos})

    out.sort(key=lambda d: -d['pop'])
    years = sorted({d['y'] for d in out})

    # ---- 대도시 (UN WUP 2025, File 18) ----
    rows = read_sheets(os.path.join(RAW, 'WUP2025-F18-DEGURBA-100_Largest_Cities.xlsx'))['Data']
    head = rows[0]
    ix = {h: i for i, h in enumerate(head)}
    cities = []
    for r in rows[1:]:
        if r[ix['Year']] == CITY_YEAR and r[ix['Rank_Order']] <= CITY_N:
            en = r[ix['City_Name']]
            if en not in CITY_KO:
                notes.append(f'도시 한글 이름 없음: {en}')
            cities.append({'rank': int(r[ix['Rank_Order']]), 'en': en, 'n': CITY_KO.get(en, en),
                           'country': r[ix['Location']], 'iso': r[ix['ISO3_Code']],
                           'lat': round(r[ix['PWCent_Latitude']], 3), 'lon': round(r[ix['PWCent_Longitude']], 3),
                           'pop': round(r[ix['Population']] * 1000), 'cap': int(r[ix['Capital']])})
    cities.sort(key=lambda d: d['rank'])
    # 인구 1000만 명 이상 도시(메가시티) 수: 100대 도시 표에서 센다
    mega = [r for r in rows[1:] if r[ix['Year']] == CITY_YEAR and r[ix['Population']] >= 10000]
    mega_n = len(mega)

    data = {
        'year': max(years), 'years': years,
        'worldWB': world.get(max(years)),
        'countries': out,
        'cityYear': CITY_YEAR,
        'cities': cities,
        'megaN': mega_n,
        'src': {
            'pop': 'https://api.worldbank.org/v2/country/all/indicator/SP.POP.TOTL?date=2025&format=json&per_page=400',
            'ne': 'https://www.naturalearthdata.com/ (ne_50m_admin_0_countries, LABEL_X/LABEL_Y)',
            'city': 'https://population.un.org/wup/assets/Download/Cities/WUP2025-F18-DEGURBA-100_Largest_Cities.xlsx',
        },
    }
    js = ('/* 세계 인구와 도시 분포 데이터 — tools/population_build.py 로 생성. 손으로 고치지 말 것.\n'
          ' * 나라 인구: World Bank WDI SP.POP.TOTL ' + data['src']['pop'] + '\n'
          ' * 나라 위치: Natural Earth 1:50m admin0 LABEL_X/LABEL_Y (없으면 World Bank 수도 좌표)\n'
          ' * 도시: UN DESA World Urbanization Prospects 2025, File 18 ' + data['src']['city'] + '\n */\n'
          'window.DATA_POP = ' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n')
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write(js)

    tot = sum(d['pop'] for d in out)
    print('나라 수', len(out), '연도', years, '나라 합계', tot, 'WB 세계', data['worldWB'])
    by = {}
    for d in out:
        by[d['c']] = by.get(d['c'], 0) + d['pop']
    for k, v in sorted(by.items(), key=lambda x: -x[1]):
        print(k, v, round(v / tot * 100, 1))
    for d in out[:10]:
        print(d['n'], d['pop'], d['y'])
    for c in cities:
        print(c['rank'], c['n'], c['country'], c['pop'])
    print('\n'.join(notes))
    print('메가시티(1000만 이상)', mega_n)
    print('크기', os.path.getsize(OUT))


if __name__ == '__main__':
    main()
