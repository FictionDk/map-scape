#!/usr/bin/env python3
"""Refresh xuanzang/geography inputs; network needed only for this script.

- ETOPO1 1-arc-minute relief via the NOAA CoastWatch ERDDAP griddap `etopo180`
  dataset (the AOML mirror hosts a different instance and is not a substitute).
- Natural Earth 1:50m land / rivers / lakes, pinned to v5.1.2 (public domain).
- GeoNames cities5000 extract for the modern locator points (CC BY 4.0).

Everything is validated before it replaces the bundled local inputs; a network
failure aborts without touching existing files. Offline builds read only the
local geography/ directory.
"""
from gzip import GzipFile
import io
import json
import math
import shutil
import struct
import sys
import tempfile
import zipfile
from datetime import date, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'geography'

ERDDAP = ('https://coastwatch.pfeg.noaa.gov/erddap/griddap/etopo180.csv'
          '?altitude[(9):6:(53)][(59):6:(119)]')  # 端点外仍多返回约一个步长，axis 留余量
NE = 'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/'
GEONAMES = 'https://download.geonames.org/export/dump/cities5000.zip'

# Datum: make_project(60, 52, 16.5, 22). SVG grid: origin (0,0), spacing 3 px,
# 324 columns x 315 rows (max x = 969, max y = 942, engine edge margin kept).
# sx=16.5 px/度：东界约 118.5°E——覆盖河朔（太行山、华北平原、燕山）与渤海湾西缘，
# 不再东伸至 121°E。
ORIGIN_LON, ORIGIN_LAT = 60.0, 52.0
SX, SY = 16.5, 22
COLS, ROWS, STEP = 324, 315, 3

LON_MIN, LON_MAX = 58.0, 119.0   # clip box with a margin around the plate
LAT_MIN, LAT_MAX = 8.0, 54.0

RIVER_SPECS = [  # (regex over name/asciiname, output name, stroke width)
    (('Huang', 'Yellow'), '黄河', 2.2),
    (('Indus', 'Sênggê', 'Sengge'), '印度河', 1.9),
    (('Ganges', 'Ganga'), '恒河', 2.2),
    (('Yamuna', 'Jumna'), '亚穆纳河', 1.6),
    (('Amu Darya', 'Oxus', 'Panj'), '阿姆河', 1.9),
    (('Syr Darya', 'Naryn'), '锡尔河', 1.6),
    (('Brahmaputra', 'Tsangpo', 'Yarlung'), '雅鲁藏布—布拉马普特拉河', 1.7),
    (('Chang', 'Yangtze', 'Jinsha'), '长江', 2.4),
    (('Mekong', 'Lancang'), '澜沧江—湄公河', 2.0),
    (('Salween', 'Thanlwin', 'Nu Jiang'), '怒江—萨尔温江', 1.8),
    (('Irrawaddy', 'Ayeyarwady', 'Irrawadi'), '伊洛瓦底江', 2.0),
]
TENM_SPECS = [  # 1:10m 补充（50m 未收录，按 name/name_en 精确匹配）：(精确名, 中文名, 线宽)
    (('Chao Phraya',), '湄南河', 1.7),
    (('Wei',), '渭河', 1.4),          # NE 10m 作「Wei」
    (('Min',), '岷江', 1.4),          # NE 10m 作「Min」（dissolve 367River）
    (('Hong', 'Red'), '红河', 1.7),   # 精确匹配，避开「Hongshui」（红水河，西江水系）
    (('Xi',), '珠江（西江）', 1.8),   # 珠江下游干流（dissolve 96River）
    (('Dong',), '东江', 1.3),         # dissolve 539River
    (('Bei',), '北江', 1.3),          # dissolve 552River
]

WESTERN_RIVERS = [  # (dissolve 精确匹配 id, 中文名, 所属水系)；水系归属人工核对（克州水文、塔里木河流域管理局），与线形采集分开注明
    ('349River', '塔里木河', '塔里木水系'),
    ('242River', '叶尔羌河', '塔里木水系'),
    ('947River', '阿克苏河', '阿克苏水系'),
    ('888River', '托什干河', '阿克苏水系'),
    ('879River', '玉龙喀什河', '和田水系'),
    ('348River', '孔雀河', '开都—孔雀水系'),
    ('1080River', '车尔臣河', '车尔臣河水系'),
    ('421River', '伊犁河', '伊犁水系'),
    ('461River', '巩乃斯河', '伊犁水系'),
    ('880River', '泽拉夫善河', '泽拉夫善水系'),
    ('186River', '帕米尔河', '喷赤河／阿姆河水系'),
]
WESTERN_LAKES = [('1159113927', '博斯腾湖')]
WESTERN_URLS = {
    'rivers': NE + 'ne_10m_rivers_lake_centerlines.geojson',
    'lakes': NE + 'ne_10m_lakes.geojson',
    'info': 'https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-rivers-lake-centerlines/',
}

CITIES = [  # (中文名, alias list for name/asciiname, rough lon/lat for disambiguation)
    ('西安', ("Xi'an", 'Xian', 'Sian'), (108.94, 34.27)),
    ('兰州', ('Lanzhou', 'Lanchou'), (103.84, 36.06)),
    ('武威', ('Wuwei', 'Liangzhou'), (102.63, 37.93)),
    ('敦煌', ('Dunhuang',), (94.66, 40.14)),
    ('哈密', ('Hami', 'Kumul'), (93.51, 42.83)),
    ('吐鲁番', ('Turpan', 'Turfan'), (89.19, 42.95)),
    ('库车', ('Kuche', 'Kuqa', 'Kuchar', 'Kucha'), (82.96, 41.72)),
    ('喀什', ('Kashi', 'Kashgar', 'Kaxgar'), (75.99, 39.47)),
    ('和田', ('Hotan', 'Khotan', 'Hetian'), (79.92, 37.11)),
    ('比什凯克', ('Bishkek', 'Biskek', 'Frunze'), (74.60, 42.87)),
    ('塔什干', ('Tashkent', 'Toshkent'), (69.24, 41.30)),
    ('撒马尔罕', ('Samarkand', 'Samarqand'), (66.96, 39.65)),
    ('巴米扬', ('Bamyan', 'Bamiyan'), (67.82, 34.82)),
    ('白沙瓦', ('Peshawar', 'Peshawer'), (71.55, 34.01)),
    ('斯利那加', ('Srinagar',), (74.80, 34.08)),
    ('瓦拉纳西', ('Varanasi', 'Banaras', 'Benares'), (83.01, 25.32)),
    ('巴特那', ('Patna',), (85.14, 25.61)),
    ('金奈', ('Chennai', 'Madras'), (80.27, 13.08)),
    ('太原', ('Taiyuan', "T'aiyuan"), (112.55, 37.87)),
    ('北京', ('Beijing', 'Peking'), (116.40, 39.90)),
    ('成都', ('Chengdu',), (104.07, 30.67)),
    ('昆明', ('Kunming',), (102.72, 25.04)),
    ('贵阳', ('Guiyang',), (106.63, 26.65)),
    ('南宁', ('Nanning',), (108.32, 22.82)),
    ('广州', ('Guangzhou', 'Canton'), (113.26, 23.13)),
    ('河内', ('Hanoi', 'Ha Noi'), (105.85, 21.03)),
    ('万象', ('Vientiane', 'Viangchan'), (102.63, 17.97)),
    ('曼谷', ('Bangkok', 'Krung Thep'), (100.50, 13.75)),
    ('仰光', ('Yangon', 'Rangoon'), (96.16, 16.87)),
]


def fetch(url, binary=False):
    request = Request(url, headers={'User-Agent': 'map-scape/xuanzang-atlas'})
    with urlopen(request, timeout=120) as reply:
        data = reply.read()
    stamp = reply.headers.get('Last-Modified')
    return (data if binary else data.decode('utf-8'), parsedate_to_datetime(stamp) if stamp else None)


def inside(p):
    return LON_MIN <= p[0] <= LON_MAX and LAT_MIN <= p[1] <= LAT_MAX


def clip_ring(ring, edge, axis, sign):
    kept = []
    if not ring:
        return kept
    prev = ring[-1]
    for curr in ring:
        a, b = sign * (prev[axis] - edge), sign * (curr[axis] - edge)
        if (a >= 0) != (b >= 0):
            t = a / (a - b)
            kept.append([prev[0] + t * (curr[0] - prev[0]), prev[1] + t * (curr[1] - prev[1])])
        if b >= 0:
            kept.append(curr)
        prev = curr
    return kept


def clip_line(points):
    segments, current = [], []
    prev = None
    for point in points:
        if inside(point):
            if prev is not None and abs(point[0] - prev[0]) + abs(point[1] - prev[1]) > 1.5:
                if len(current) > 1:
                    segments.append(current)
                current = []
            if prev is not None and not current:
                current.append(prev)
            current.append(point)
        elif current:
            if len(current) > 1:
                segments.append(current)
            current = []
        prev = point
    if len(current) > 1:
        segments.append(current)
    return segments


def rect_chord(a, b):
    """Liang–Barsky: the part of segment a→b inside the capture box, or None."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, a[0] - LON_MIN), (dx, LON_MAX - a[0]),
                 (-dy, a[1] - LAT_MIN), (dy, LAT_MAX - a[1])):
        if p == 0:
            if q < 0:
                return None
        else:
            r = q / p
            if p < 0:
                if r > t1:
                    return None
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    return None
                if r < t1:
                    t1 = r
    return [a[0] + t0 * dx, a[1] + t0 * dy], [a[0] + t1 * dx, a[1] + t1 * dy]


def clip_line_rect(points):
    """Clip a polyline to the box by intersecting each adjacent pair with it.

    Unlike clip_line(), no outside point is ever re-inserted and no distance
    threshold cuts a sub-line: maximal inside runs stay whole, a chord that
    crosses the box with both ends outside yields its inside part, and
    re-entries start a new segment — sub-lines never join across a gap.
    """
    segments, current = [], []
    for a, b in zip(points, points[1:]):
        chord = rect_chord(a, b)
        if chord is None:
            if len(current) > 1:
                segments.append(current)
            current = []
        elif current and current[-1] == chord[0]:
            current.append(chord[1])
        else:
            if len(current) > 1:
                segments.append(current)
            current = list(chord)
    if len(current) > 1:
        segments.append(current)
    return segments


def ring_area(ring):
    total = 0.0
    for (x0, y0), (x1, y1) in zip(ring, ring[1:]):
        total += x0 * y1 - x1 * y0
    return abs(total) / 2


def dem():
    text, _ = fetch(ERDDAP)
    lines = text.splitlines()
    if lines[0].strip() != 'latitude,longitude,altitude':
        raise ValueError(f'unexpected ERDDAP header: {lines[0]!r}')
    if not lines[1].startswith('degrees_north'):
        raise ValueError(f'unexpected ERDDAP units row: {lines[1]!r}')
    # Coordinates arrive as noisy floats: quantise to the 0.1-degree grid index.
    lat_axis = [9 + 0.1 * r for r in range(441)]
    lon_axis = [59 + 0.1 * c for c in range(601)]  # 只取 59–119.0：覆盖 plate（≤118.7）＋余量
    grid = [[None] * len(lon_axis) for _ in lat_axis]
    for line in lines[2:]:
        if not line.strip():
            continue
        lat, lon, alt = (float(v) for v in line.split(','))
        if not (LON_MIN <= lon <= 119.0):  # 端点外服务器可能多返回，窗外行直接跳过
            continue
        r, c = round((lat - 9) / 0.1), round((lon - 59) / 0.1)
        if not (0 <= r < len(lat_axis) and 0 <= c < len(lon_axis)):
            raise ValueError(f'coordinate outside requested window: {lat},{lon}')
        if abs(lat_axis[r] - lat) > 0.01 or abs(lon_axis[c] - lon) > 0.01:
            raise ValueError(f'coordinate off 0.1-degree grid: {lat},{lon}')
        if alt == 32767:
            raise ValueError(f'fill value at {lat},{lon}')
        if grid[r][c] is not None:
            raise ValueError(f'duplicate cell at {lat},{lon}')
        grid[r][c] = alt
    missing = [(lat_axis[r], lon_axis[c]) for r in range(len(lat_axis)) for c in range(len(lon_axis))
               if grid[r][c] is None]
    if missing:
        raise ValueError(f'ERDDAP window incomplete: {len(missing)} missing cells, first {missing[:3]}')
    def source(lon, lat):
        u, v = (lon - 59) / 0.1, (lat - 9) / 0.1
        c, r = int(u), int(v)
        u, v = u - c, v - r
        g = grid
        return ((1 - v) * ((1 - u) * g[r][c] + u * g[r][c + 1])
                + v * ((1 - u) * g[r + 1][c] + u * g[r + 1][c + 1]))
    samples = []
    for r in range(ROWS):
        lat = ORIGIN_LAT - (r * STEP) / SY
        for c in range(COLS):
            lon = ORIGIN_LON + (c * STEP) / SX
            samples.append(source(lon, lat))
    if sum(1 for s in samples if s > 0) < 1000:
        raise ValueError('sampled window has almost no land')
    pamir = source(73.5, 38.8)
    ganges = source(83.0, 26.0)
    if pamir < ganges + 2000:
        raise ValueError(f'plateau/plains sanity failed: pamir {pamir:.0f} m, ganges {ganges:.0f} m')
    payload = struct.pack('<HHhh', COLS, ROWS, 0, STEP) + struct.pack(f'<{len(samples)}h', *map(round, samples))
    return payload


def land():
    text, _ = fetch(NE + 'ne_50m_land.geojson')
    features = json.loads(text)['features']
    rings = []
    for feature in features:
        geometry = feature['geometry']
        polygons = geometry['coordinates'] if geometry['type'] == 'MultiPolygon' else [geometry['coordinates']]
        for polygon in polygons:
            ring = polygon[0]  # outer coastline rings; inland holes stay out of scope here
            for edge, axis, sign in ((LON_MIN, 0, 1), (LON_MAX, 0, -1), (LAT_MIN, 1, 1), (LAT_MAX, 1, -1)):
                ring = clip_ring(ring, edge, axis, sign)
            if len(ring) > 2:
                rings.append([[round(x, 4), round(y, 4)] for x, y in ring])
    if len(rings) < 3 or not max(rings, key=len):
        raise ValueError('land clipping produced too few rings')
    return rings


def waterways():
    text, _ = fetch(NE + 'ne_50m_rivers_lake_centerlines.geojson')
    rivers = []
    for feature in json.loads(text)['features']:
        props = feature['properties']
        names = (props.get('name') or '', props.get('name_en') or '', props.get('name_alt') or '')
        for keys, label, width in RIVER_SPECS:
            if any(key in name for name in names for key in keys):
                geometry = feature['geometry']
                lines = geometry['coordinates'] if geometry['type'] == 'MultiLineString' else [geometry['coordinates']]
                for line in lines:
                    for segment in clip_line(line):
                        rivers.append([label, width, [[round(x, 4), round(y, 4)] for x, y in segment]])
                break
    text10, _ = fetch(WESTERN_URLS['rivers'])  # 50m 未收录的支流级河道，从 1:10m 补
    for feature in json.loads(text10)['features']:
        props = feature['properties']
        if props.get('featurecla') != 'River':
            continue
        names = (props.get('name') or '', props.get('name_en') or '', props.get('name_alt') or '')
        for keys, label, width in TENM_SPECS:
            if any(name == key for name in names for key in keys):
                geometry = feature['geometry']
                lines = geometry['coordinates'] if geometry['type'] == 'MultiLineString' else [geometry['coordinates']]
                for line in lines:
                    for segment in clip_line_rect(line):
                        rivers.append([label, width, [[round(x, 4), round(y, 4)] for x, y in segment]])
                break
    for required in ('黄河', '长江', '澜沧江—湄公河', '伊洛瓦底江', '渭河', '岷江', '湄南河', '红河',
                     '珠江（西江）', '东江', '北江'):
        if not any(name == required for name, _, _ in rivers):
            raise ValueError(f'{required} not matched in Natural Earth rivers')

    text, _ = fetch(NE + 'ne_50m_lakes.geojson')
    lakes = []
    for feature in json.loads(text)['features']:
        props = feature['properties']
        names = (props.get('name') or '', props.get('name_en') or '')
        if any('Issyk' in name or 'Ysyk' in name for name in names):
            geometry = feature['geometry']
            polygons = geometry['coordinates'] if geometry['type'] == 'MultiPolygon' else [geometry['coordinates']]
            for polygon in polygons:
                ring = polygon[0]
                for edge, axis, sign in ((LON_MIN, 0, 1), (LON_MAX, 0, -1), (LAT_MIN, 1, 1), (LAT_MAX, 1, -1)):
                    ring = clip_ring(ring, edge, axis, sign)
                if len(ring) > 2:
                    lakes.append(['伊塞克湖（清池）', [[round(x, 4), round(y, 4)] for x, y in ring]])
    if not lakes:
        raise ValueError('Issyk-Kul not found in Natural Earth lakes')
    return {'rivers': rivers, 'lakes': lakes}


def western_waterways():
    """Extract the curated 1:10m western river/lake set (Natural Earth v5.1.2).

    Rivers match the `dissolve` id exactly (id + featurecla, e.g. 349River) and
    only featurecla 'River' is taken — no lake centerlines, no canals, no name
    guesses. Lakes match ne_id. Every original sub-line stays independent;
    lines crossing the capture box are split per adjacent-point intersection.
    """
    river_text, _ = fetch(WESTERN_URLS['rivers'])
    lake_text, _ = fetch(WESTERN_URLS['lakes'])
    hits = {did: [] for did, _, _ in WESTERN_RIVERS}
    for feature in json.loads(river_text)['features']:
        props = feature['properties']
        if props.get('dissolve') in hits and props.get('featurecla') == 'River':
            hits[props['dissolve']].append(feature)
    missing = sorted(did for did, got in hits.items() if not got)
    if missing:
        raise ValueError(f'Natural Earth 10m rivers: dissolve ids not matched: {missing}')
    rivers = []
    for did, name, basin in WESTERN_RIVERS:
        segments = []
        for feature in hits[did]:
            geometry = feature['geometry']
            lines = geometry['coordinates'] if geometry['type'] == 'MultiLineString' else [geometry['coordinates']]
            for line in lines:
                for segment in clip_line_rect(line):
                    segments.append([[round(x, 4), round(y, 4)] for x, y in segment])
        if not segments:
            raise ValueError(f'{name}（{did}）clipped to nothing inside the capture box')
        rivers.append({'id': did, 'name': name, 'basin': basin, 'segments': segments})

    wanted_lakes = dict(WESTERN_LAKES)
    lake_hits = {}
    for feature in json.loads(lake_text)['features']:
        props = feature['properties']
        raw = props.get('ne_id')
        lid = str(raw) if raw is not None else None  # 10m 湖层的 ne_id 是数值
        if lid not in wanted_lakes or lid in lake_hits:
            continue
        geometry = feature['geometry']
        polygons = geometry['coordinates'] if geometry['type'] == 'MultiPolygon' else [geometry['coordinates']]
        polys = []
        for polygon in polygons:  # outer ring first, inner rings (holes) kept
            rings = []
            for ring in polygon:
                for edge, axis, sign in ((LON_MIN, 0, 1), (LON_MAX, 0, -1), (LAT_MIN, 1, 1), (LAT_MAX, 1, -1)):
                    ring = clip_ring(ring, edge, axis, sign)
                if len(ring) > 2:
                    rings.append([[round(x, 4), round(y, 4)] for x, y in ring])
            if rings:
                polys.append(rings)
        if not polys or not max(ring_area(rings[0]) for rings in polys):
            raise ValueError(f'{wanted_lakes[lid]}（{lid}）clipped to nothing inside the capture box')
        lake_hits[lid] = {'id': lid, 'name': wanted_lakes[lid], 'polygons': polys}
    absent = sorted(set(wanted_lakes) - set(lake_hits))
    if absent:
        raise ValueError(f'Natural Earth 10m lakes: ne_id not matched: {absent}')
    return {
        'note': '现代参照：西域 1:1000 万选编河湖（Natural Earth，公有领域）。源数据河网不完备，'
                '缺漏不表示河流干涸或流域界线，不能据此把线段续至另一河或罗布泊；'
                '不新增流域面。水系归属为人工核对，与线形采集分开，见 geography.md。',
        'version': 'Natural Earth v5.1.2（1:10m 选编）',
        'source': WESTERN_URLS,
        'rivers': rivers,
        'lakes': [lake_hits[lid] for lid, _ in WESTERN_LAKES],
    }


def cities():
    blob, stamp = fetch(GEONAMES, binary=True)
    snapshot = stamp.astimezone(timezone.utc).date().isoformat() if stamp else date.today().isoformat()
    extracted = []
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        with archive.open('cities5000.txt') as stream:
            for raw in io.TextIOWrapper(stream, encoding='utf-8'):
                fields = raw.rstrip('\n').split('\t')
                extracted.append((fields[0], fields[1], fields[2], fields[3],
                                  float(fields[4]), float(fields[5]), fields[8], int(fields[14])))
    chosen, report = [], []
    for label, aliases, (hint_lon, hint_lat) in CITIES:
        hits = [row for row in extracted
                if row[1] in aliases or row[2] in aliases or any(a in aliases for a in row[3].split(','))]
        if not hits:
            raise ValueError(f'GeoNames: no city matched {label} via {aliases}')
        best = min(hits, key=lambda row: (
            0 if row[1] in aliases or row[2] in aliases else 1,
            (row[4] - hint_lat) ** 2 + ((row[5] - hint_lon) * math.cos(math.radians(hint_lat))) ** 2))
        chosen.append({'name': label, 'geonames_id': int(best[0]), 'lon': best[5], 'lat': best[4],
                       'admin1': best[6], 'population': best[7]})
        report.append(f"{label} <- {best[1]} ({best[0]}, {best[5]})")
    payload = {'source': 'GeoNames cities5000', 'license': 'CC BY 4.0',
               'url': 'https://download.geonames.org/export/dump/', 'snapshot': snapshot, 'cities': chosen}
    print('\n'.join(report))
    return payload


def write_bytes(path, data):
    path.write_bytes(data)


def write_atomic(path, data):
    tmp = path.with_name(path.name + '.part')
    tmp.write_bytes(data)
    tmp.replace(path)  # 校验完成后才原子替换


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    args = sys.argv[1:]
    if args == ['--western-waterways']:
        payload = western_waterways()  # 校验全部通过才会写盘
        data = json.dumps(payload, ensure_ascii=False, separators=(',', ':')).encode() + b'\n'
        write_atomic(OUT / 'western-waterways.json', data)
        print(f'Refreshed geography/western-waterways.json: rivers {len(payload["rivers"])}, '
              f'lakes {len(payload["lakes"])}')
    elif args:
        raise SystemExit(f'unknown arguments {args}; supported: --western-waterways')
    else:
        dem_payload = dem()
        land_payload = land()
        water_payload = waterways()
        cities_payload = cities()
        western_payload = western_waterways()
        backup = Path(tempfile.mkdtemp(prefix='xuanzang-geography-'))
        for name in ('heights.bin.gz', 'coast.json', 'waterways.json', 'cities.json', 'western-waterways.json'):
            source = OUT / name
            if source.is_file():
                shutil.copy2(source, backup / name)
        try:
            buf = io.BytesIO()
            with GzipFile(fileobj=buf, mode='wb', mtime=0) as gz:
                gz.write(dem_payload)
            write_bytes(OUT / 'heights.bin.gz', buf.getvalue())
            write_bytes(OUT / 'coast.json', json.dumps(land_payload, separators=(',', ':')).encode() + b'\n')
            write_bytes(OUT / 'waterways.json', json.dumps(water_payload, ensure_ascii=False, separators=(',', ':')).encode() + b'\n')
            write_bytes(OUT / 'cities.json', json.dumps(cities_payload, ensure_ascii=False, indent=1).encode() + b'\n')
            write_atomic(OUT / 'western-waterways.json',
                         json.dumps(western_payload, ensure_ascii=False, separators=(',', ':')).encode() + b'\n')
        except OSError:
            for name in ('heights.bin.gz', 'coast.json', 'waterways.json', 'cities.json', 'western-waterways.json'):
                if (backup / name).is_file():
                    shutil.copy2(backup / name, OUT / name)
            raise
        shutil.rmtree(backup, ignore_errors=True)
        rivers = len(water_payload['rivers'])
        print(f'Refreshed geography/: DEM {COLS}x{ROWS}, land rings {len(land_payload)}, '
              f'river segments {rivers}, lakes {len(water_payload["lakes"])}, cities {len(cities_payload["cities"])}, '
              f'western rivers {len(western_payload["rivers"])}, western lakes {len(western_payload["lakes"])}')
