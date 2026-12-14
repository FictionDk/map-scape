#!/usr/bin/env python3
"""Build the offline, north-up modern relief basemap for the Xuanzang atlas.

Thin driver over the shared svg-relief-terrain engine; this file holds the
project datum, the modern-city reference layer and orchestration. terrain.svg
is a pure modern-reference map: no ancient places, no journey lines, no
playback cursor — the historical layer is added by build.py on top of the
`<!-- journey-lines -->` slot.

The public project() is the unchanged geographic datum used by the journey
player and build.py. Only terrain vertices have a vertical, oblique
displacement, and they are drawn from a 0.25x view of the raw DEM so that a
full-continent summit range stays legible. Importing this module opens no
data files and redraws nothing.
"""
import json
import math
from html import escape
from pathlib import Path
import sys

SKILL = Path(__file__).resolve().parents[1] / '.agents/skills/svg-relief-terrain/scripts'
sys.path.insert(0, str(SKILL))

from relief_engine import (BOTTOM, LEFT, MESH_STEP, RIGHT, TOP, Elevation,
                           face_color, geographic_path, make_project, path,
                           raised, text)

ROOT = Path(__file__).resolve().parent

project = make_project(60, 52, 16.5, 22)

HEIGHT_SCALE = 0.25  # visual vertical compression for a trans-continental span


LANDFORM_LABELS = [  # (中文名, 经度, 纬度, 字号, dy)：区域内排字锚点（东经、北纬），非峰顶或区域中心测量值；
    # dy 为实测避让的文本相对偏移，锚点不因图面拥挤移动
    ('天山', 81.5, 43.0, 16, 10),
    ('博格达山', 88.29, 43.83, 13, 0),  # UNESCO 1414-004，取代模糊的「天山支脉」
    ('塔里木盆地', 83.3, 39.4, 15, 0),
    ('秦岭', 107.6, 33.6, 12.5, 0),
    ('渭河平原', 106.1, 34.9, 10.5, 0),
    ('成都平原', 103.4, 30.3, 11, 0),
    ('横断山脉', 99.2, 27.9, 12, 0),
    ('云贵高原', 104.1, 25.6, 13, 0),
    ('若开山脉', 93.8, 21.2, 11, 0),
    ('长山山脉', 106.9, 16.2, 11, 0),
    ('昆仑山', 83.5, 36.0, 16, 0),
    ('青藏高原', 91.5, 33.0, 18, 0),
    ('华北平原', 115.8, 36.3, 13, 0),
    ('太行山', 113.6, 36.8, 13, 0),
    ('燕山', 117.1, 40.8, 11.5, 0),
    ('喜马拉雅山', 85.8, 28.1, 16, 0),
    ('恒河平原', 82.0, 26.1, 15, 0),
    ('印度河平原', 69.3, 28.1, 14, 0),
    ('伊朗高原', 63.5, 32.3, 18, 0),
    ('阿拉伯海', 65.5, 24.3, 24, 0),
    ('孟加拉湾', 88.5, 16.2, 24, 0),
]

LANDFORM_DISPLACED = {  # 实测避让：文本移出锚点时以细引线回到锚点，锚点本身不动
    '恒河平原': (-53, 0),
}

RIVER_LABEL_SEEDS = {  # 水名 → 拾取种子点：标签就近吸附到该河最折线顶点，直接标在河线旁
    '黄河': (110.3, 35.3), '长江': (107.6, 30.0), '渭河': (108.2, 34.5), '岷江': (103.6, 29.6),
    '雅鲁藏布—布拉马普特拉河': (92.0, 25.7), '恒河': (83.0, 25.3), '亚穆纳河': (78.2, 27.2),
    '印度河': (70.8, 26.3), '阿姆河': (64.3, 38.4), '锡尔河': (68.8, 40.6),
    '澜沧江—湄公河': (102.3, 18.3), '怒江—萨尔温江': (98.9, 23.8), '伊洛瓦底江': (95.6, 17.2),
    '湄南河': (100.3, 14.8), '红河': (105.4, 20.9),
    '珠江（西江）': (111.0, 23.1), '东江': (114.4, 23.5), '北江': (113.2, 24.3),
}

WESTERN_FILE = ROOT / 'geography/western-waterways.json'
WESTERN_DISPLAY = {  # 河名: (线宽, 颜色, 字母索引（None＝直标河名）, 文本相对锚点偏移, 锚点)
    '塔里木河':   (1.4, '#80aeb2', None, (0, -8), 'middle'),
    '叶尔羌河':   (0.9, '#6fa3ab', 'B',  (0, -8), 'middle'),
    '阿克苏河':   (1.0, '#6fa3ab', None, (-9, 4), 'end'),
    '托什干河':   (0.8, '#6fa3ab', 'D',  (0, -8), 'middle'),
    '玉龙喀什河': (0.8, '#6fa3ab', 'E',  (8, -6), 'start'),
    '孔雀河':     (0.8, '#6fa3ab', 'F',  (10, 2), 'start'),
    '车尔臣河':   (0.9, '#6fa3ab', None, (8, 3), 'start'),
    '伊犁河':     (1.0, '#6fa3ab', None, (0, -8), 'middle'),
    '巩乃斯河':   (0.8, '#6fa3ab', 'I',  (0, 10), 'middle'),
    '泽拉夫善河': (0.8, '#6fa3ab', 'J',  (0, -8), 'middle'),
    '帕米尔河':   (0.8, '#6fa3ab', 'K',  (0, -8), 'middle'),
}
LANDSCAPE_LABELS = {  # 景观名相对符号的文本偏移；实测重叠时只调这里，锚点不动
    'bayinbuluke': (20, -12, 'middle'),
}

class ScaledElevation:
    """Read-only DEM view used by the renderer; the file keeps raw metres."""

    def __init__(self, dem, scale=HEIGHT_SCALE):
        self.dem, self.scale = dem, scale

    def at(self, x, y):
        return self.scale * self.dem.at(x, y)


def land_rings():
    rings = json.loads((ROOT / 'geography/coast.json').read_text())
    return [[project(*point) for point in ring] for ring in rings]


def land_intervals(rings, y):
    """Scanline intervals of every land ring, merged so overlaps never double."""
    spans = []
    for ring in rings:
        spans.extend(row_intersections(ring, y))
    spans.sort()
    merged = []
    for start, end in spans:
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return [(a, b) for a, b in merged]


def row_intersections(ring, y):
    crossings = []
    previous = ring[-1]
    for current in ring:
        if (previous[1] > y) != (current[1] > y):
            crossings.append(previous[0] + (y - previous[1]) *
                             (current[0] - previous[0]) / (current[1] - previous[1]))
        previous = current
    crossings.sort()
    return list(zip(crossings[::2], crossings[1::2]))


def vertex_row(dem, rings, y):
    spans = land_intervals(rings, y)
    return [(x, y, dem.at(x, y) if any(a <= x <= b for a, b in spans) else 0)
            for x in range(LEFT, RIGHT + 1, MESH_STEP)]


def mesh(out, dem, rings):
    """Engine-equivalent triangle mesh over the plate rectangle, multi-ring clip."""
    out.append('<g id="terrain-mesh" clip-path="url(#land-clip)" stroke-width=".22" stroke-linejoin="round">')
    previous = vertex_row(dem, rings, TOP)
    for y in range(TOP + MESH_STEP, BOTTOM + 1, MESH_STEP):
        current = vertex_row(dem, rings, y)
        colors = {}
        for i in range(len(current) - 1):
            a, b, c, d = previous[i], previous[i + 1], current[i + 1], current[i]
            for triangle in ((a, b, d), (b, c, d)):
                color = face_color(*triangle)
                colors.setdefault(color, []).append(path((raised(*p) for p in triangle), True))
        for color, faces in colors.items():
            out.append(f'<path fill="{color}" stroke="{color}" d="{"".join(faces)}"/>')
        previous = current
    out.append('</g>')


def sidewalls(out, dem, rings):
    south = vertex_row(dem, rings, BOTTOM)
    east = []
    for y in range(TOP, BOTTOM + 1, MESH_STEP):
        spans = land_intervals(rings, y)
        height = dem.at(RIGHT, y) if any(a <= RIGHT <= b for a, b in spans) else 0
        east.append((RIGHT, y, height))
    out.append('<g id="terrain-sidewalls" stroke="#8f8068" stroke-width=".35">')
    for edge, fill in ((south, '#b2a184'), (east, '#998d76')):
        for a, b in zip(edge, edge[1:]):
            polygon = [raised(*a), raised(*b), raised(b[0], b[1], -950), raised(a[0], a[1], -950)]
            out.append(f'<path d="{path(polygon, True)}" fill="{fill}"/>')
        for depth in (300, 620):
            out.append(f'<path d="{path(raised(x, y, -depth) for x, y, _ in edge)}" fill="none" stroke="#d9c5a2" stroke-width="1.2"/>')
    out.append('</g>')


MODERN_LABEL = {  # (dx, dy, anchor, leader): hand-tuned to keep今名 off the ancient layer;
    # 恒河两城用短引线把今名引到图标群外不同侧，文字靠近引线端
    '敦煌': (0, 13, 'start', False), '吐鲁番': (2, 14, 'start', False), '库车': (2, 12, 'start', False),
    '比什凯克': (2, 13, 'start', False), '西安': (-7, 14, 'end', False),  # 按右边框向左排
    '瓦拉纳西': (-46, 40, 'end', True), '巴特那': (-24, 26, 'end', True),
}


def cities(out):
    data = json.loads((ROOT / 'geography/cities.json').read_text())
    out.append('<g id="modern-cities">')
    for city in data['cities']:
        x, y = project(city['lon'], city['lat'])
        dx, dy, anchor, leader = MODERN_LABEL.get(city['name'], (5, 3.5, 'start', False))
        lx, ly = x + dx, y + dy
        if leader:  # 引线止于文字贴近锚点一侧的端头
            ex = lx + 3 if anchor == 'end' else lx - 3
            out.append(f'<path d="M{x:.2f},{y:.2f}L{ex:.2f},{ly - 2.5:.2f}" fill="none" stroke="#4d8189" '
                       f'stroke-width=".9" stroke-opacity=".85"/>')
        out.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="2.4" fill="#f3eeda" stroke="#4d8189" stroke-width="1.1" stroke-opacity=".75">'
                   f'<title>{escape(city["name"])}：现代城市定位（GeoNames {city["geonames_id"]}）</title></circle>')
        text(out, lx, ly, f'今{city["name"]}', 9.5, '#4d8189', anchor, font_opacity='.85')
    out.append('</g>')


def river_label_anchor(river):
    """最长图内段（投影后折线弧长最长者）的弧长中点，用于河名/字母定位。"""
    best, best_len = None, -1.0
    for segment in river['segments']:
        pts = [project(*p) for p in segment]
        total = sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
        if total > best_len:
            best_len, best = total, pts
    acc = 0.0
    for a, b in zip(best, best[1:]):
        seg = math.dist(a, b)
        if acc + seg >= best_len / 2:
            t = (best_len / 2 - acc) / seg
            return a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])
        acc += seg
    return best[0]


def waterways(out):
    data = json.loads((ROOT / 'geography/waterways.json').read_text())
    western = json.loads(WESTERN_FILE.read_text())
    out.append('<g fill="none" stroke-linecap="round" stroke-linejoin="round">')
    for name, points in data['lakes']:
        out.append(f'<path d="{geographic_path(project, points, True)}" fill="#b4d0cc" fill-opacity=".85" stroke="#7faaa9" stroke-width=".6">'
                   f'<title>{escape(name)}：现代湖泊参照</title></path>')
    for lake in western['lakes']:  # 湖在河线下方
        for rings in lake['polygons']:
            d = ' '.join(geographic_path(project, ring, True) for ring in rings)
            evenodd = ' fill-rule="evenodd"' if len(rings) > 1 else ''
            out.append(f'<path d="{d}"{evenodd} fill="#b4d0cc" fill-opacity=".85" stroke="#7faaa9" stroke-width=".6">'
                       f'<title>{escape(lake["name"])}：现代湖泊参照（Natural Earth 1:10m）</title></path>')
    for name, width, points in data['rivers']:
        out.append(f'<path d="{geographic_path(project, points)}" stroke="#80aeb2" stroke-width="{width}" stroke-opacity=".9">'
                   f'<title>{escape(name)}：现代河道参照，非唐代水系复原</title></path>')
    for river in western['rivers']:
        width, color, _, _, _ = WESTERN_DISPLAY[river['name']]
        title = f'{river["name"]} · {river["basin"]} · 现代河道参照'
        for segment in river['segments']:  # 每条子线独立成 path，不跨空档接线
            out.append(f'<path d="{geographic_path(project, segment)}" stroke="{color}" stroke-width="{width}" stroke-opacity=".9">'
                       f'<title>{escape(title)}</title></path>')
    out.append('</g>')
    out.append('<g id="western-river-labels">')
    for river in western['rivers']:
        _, _, letter, (dx, dy), anchor = WESTERN_DISPLAY[river['name']]
        px, py = river_label_anchor(river)
        if letter:  # 蓝色字母，对应右上水系索引；不混入黑色古址数字
            text(out, px + dx, py + dy, letter, 10.5, '#3b7a84', anchor, font_style='italic', font_opacity='.95')
        else:  # 优先直标
            text(out, px + dx, py + dy, river['name'], 10, '#3b7a84', anchor, font_opacity='.95')
    out.append('</g>')
    by_name = {}
    for name, _, points in data['rivers']:
        by_name.setdefault(name, []).extend(points)
    out.append('<g id="river-labels">')
    for name, (slon, slat) in RIVER_LABEL_SEEDS.items():
        points = by_name.get(name)
        if not points:
            continue
        nearest = min(points, key=lambda p: (p[0] - slon) ** 2 + (p[1] - slat) ** 2)
        x, y = project(*nearest)
        text(out, x + 5, y - 4, name, 10, '#3b7a84', 'start', font_opacity='.95')
    out.append('</g>')


def landscapes(out):
    """现代参照景观：网格之上、河线及城市之下；重复引用图符，局地示意不圈边界。"""
    data = json.loads((ROOT / 'geography/landscapes.json').read_text())
    symbols = {'grassland': 'sym-grass', 'gravel-gobi': 'sym-gravel'}
    out.append('<g id="reference-landscapes">')
    for item in data['landscapes']:
        x, y = project(item['lon'], item['lat'])
        title = f"{item['name']}：现代参照景观，局地符号示意（{item['basis']}）"
        out.append(f'<use href="#{symbols[item["type"]]}" transform="translate({x:.2f} {y:.2f})">'
                   f'<title>{escape(title)}</title></use>')
        dx, dy, anchor = LANDSCAPE_LABELS.get(item['id'], (12, 14, 'start'))
        text(out, x + dx, y + dy, item['name'], 10.5, '#5d6b52', anchor, font_opacity='.9')
    out.append('</g>')

def deserts(out):
    """现代沙漠／戈壁示意范围：网格之上、河线与符号之下；手绘示意面，非实测边界。"""
    data = json.loads((ROOT / 'geography/deserts.json').read_text())
    out.append('<g id="desert-areas">')
    for item in data['deserts']:
        d = geographic_path(project, item['polygon'], True)
        title = f"{item['name']}：现代沙漠／戈壁示意范围，非实测边界（{item['basis']}）"
        out.append(f'<path d="{d}" fill="#d8bd8c" fill-opacity=".45"/>')
        out.append(f'<path d="{d}" fill="url(#desert-stipple)" stroke="#a98a55" stroke-width=".7" '
                   f'stroke-dasharray="4 3"><title>{escape(title)}</title></path>')
    out.append('</g><g id="desert-labels">')
    for item in data['deserts']:
        x, y = project(*item['label_at'])
        text(out, x, y, item['name'], item.get('label_size', 11), '#7d5f33', 'middle')
    out.append('</g>')


def build():
    dem = ScaledElevation(Elevation.from_file(ROOT / 'geography/heights.bin.gz'))
    rings = land_rings()
    land_d = ' '.join(path(ring, True) for ring in rings)
    out = ['<svg xmlns="http://www.w3.org/2000/svg" id="xuanzang-terrain" width="1000" height="1000" viewBox="0 0 1000 1000" role="img" aria-labelledby="terrain-title terrain-desc" font-family="Noto Serif CJK SC,Source Han Serif SC,Droid Sans Fallback,serif">',
           '<title id="terrain-title">玄奘西行 · 现代地势基准图</title>',
           '<desc id="terrain-desc">固定视角三维地势图，不是可旋转场景。高程取 NOAA ETOPO1，陆地与水系取 Natural Earth，均按现代资料绘制，仅作古今对照基准；不含古地名、行程线与游标。青色圆点为现代城市定位（GeoNames）；水草地为现代参照景观点，沙漠与戈壁为现代示意范围（非实测边界），西域河道为 1:10m 选编。</desc>',
           '<defs>',
           '<linearGradient id="sea" x2=".7" y2="1"><stop stop-color="#c3dae2"/><stop offset="1" stop-color="#dfe7da"/></linearGradient>',
           f'<path id="land-outline" d="{land_d}"/>',
           '<clipPath id="plate-clip"><rect x="18" y="38" width="948" height="900"/></clipPath>',
           '<clipPath id="land-clip"><use href="#land-outline"/></clipPath>',
           '<pattern id="sea-ripples" width="73" height="47" patternUnits="userSpaceOnUse"><path d="M5 12q8 3 17 0m28 20q8 3 15 0" fill="none" stroke="#759da5" stroke-width=".75" opacity=".2"/></pattern>',
           '<g id="sym-grass" fill="none" stroke-linecap="round">',
           '<path d="M-7 2Q-6-2-7.5-4M-3 2Q-1-1-2-4M2 2Q3-1 1.5-4M6 2Q7-1 6-3.5" stroke="#5f7d54" stroke-width="1"/>',
           '<path d="M-8 5.5q3 2 6.5 0t7.5 0" stroke="#4d8189" stroke-width=".9" stroke-opacity=".85"/></g>',
           '<g id="sym-gravel" fill="none" stroke="#8a7a5f" stroke-width="1" stroke-linejoin="round" stroke-linecap="round">',
           '<path d="M-7-2l3 2.5 3-2.5M-1 3.5l2.5-2 2.5 2M3-4.5l2.5 1 1 2.5"/></g>',
           '<g id="sym-grass-spring" fill="none" stroke-linecap="round">',
           '<ellipse rx="4" ry="1.6" cy="4.5" fill="#9fc3c9" fill-opacity=".9" stroke="#4d8189" stroke-width=".7"/>',
           '<path d="M-3 2Q-2.5-1-4-3M0 2Q1-1-.5-3.5M3 2Q3.5-1 2.5-3" stroke="#5f7d54" stroke-width="1"/></g>',
           '<pattern id="desert-stipple" width="12" height="10" patternUnits="userSpaceOnUse">'
           '<circle cx="2.5" cy="2.5" r="1.05" fill="#b08b53"/><circle cx="8.5" cy="6.5" r="1.05" fill="#b08b53"/>'
           '<circle cx="6" cy="9" r=".7" fill="#c4a26b"/>'
           '<path d="M1 5.5q3 1.6 6 0" fill="none" stroke="#b08b53" stroke-width=".7" opacity=".8"/></pattern>',
           '</defs>',
           '<rect width="1000" height="1000" fill="#f4efdf"/>',
           '<path d="M27 952L976 952 985 979 41 981Z" fill="#655943" opacity=".10"/>']
    sidewalls(out, dem, rings)
    out.append('<g clip-path="url(#plate-clip)">')
    out.append('<rect x="18" y="38" width="948" height="900" fill="url(#sea)"/>')
    out.append('<rect x="18" y="38" width="948" height="900" fill="url(#sea-ripples)"/>')
    out.append('<use href="#land-outline" fill="none" stroke="#aacbd0" stroke-width="8"/>')
    out.append('<use href="#land-outline" fill="#e5e4be"/>')
    mesh(out, dem, rings)
    out.append('<use href="#land-outline" fill="none" stroke="#879b89" stroke-width=".8"/>')
    out.append('<g fill="none" stroke="#6c837a" stroke-width=".5" opacity=".14">')
    for lon in range(60, 111, 10):
        x, _ = project(lon, 30)
        out.append(f'<path d="M{x:.2f} 38V938"/>')
    for lat in range(10, 51, 10):
        _, y = project(80, lat)
        out.append(f'<path d="M18 {y:.2f}H966"/>')
    out.append('</g>')
    deserts(out)
    landscapes(out)
    waterways(out)
    cities(out)
    for name, lon, lat, size, dy in LANDFORM_LABELS:
        x, y = project(lon, lat)
        disp = LANDFORM_DISPLACED.get(name)
        if disp:
            tx, ty = x + disp[0], y + dy + disp[1]
            edge = tx + 34 if disp[0] < 0 else tx - 34
            out.append(f'<path d="M{edge:.2f},{ty:.2f}L{x:.2f},{y + dy:.2f}" fill="none" stroke="#8a8a63" '
                       f'stroke-width=".7" stroke-opacity=".7"/>')
            text(out, tx, ty, name, size, '#8a8a63', 'middle')
        else:
            text(out, x, y + dy, name, size, '#8a8a63', 'middle')
    out.append('<!-- journey-lines -->')
    out.append('</g>')
    out.append('<rect x="18" y="38" width="948" height="900" fill="none" stroke="#897d62" stroke-width=".8"/>')
    out.append('<g id="map-furniture">')
    out.append('<rect x="36" y="56" width="235" height="104" rx="3" fill="#f4efdf" fill-opacity=".91" stroke="#c6b998"/>')
    text(out, 53, 82, '玄 奘 西 行', 27, '#514a37', font_weight='700')
    text(out, 54, 106, '长安 — 中亚 — 印度 · 往返行程图', 13)
    text(out, 54, 126, '现代地势基准 · 固定视角三维', 10, '#7b7966')
    text(out, 54, 144, '古地名与行程线另见 route.svg', 10, '#7b7966')
    out.append('<path d="M925 92V58m0 0-6 13 6-3 6 3Z" fill="#56665e" stroke="#56665e" stroke-width="1"/>')
    text(out, 925, 51, '北 N', 11, '#56665e', 'middle')
    out.append('<g id="western-water-index">')
    out.append('<rect x="700" y="96" width="248" height="122" rx="3" fill="#f3efdd" fill-opacity=".9" stroke="#bbc6ae"/>')
    text(out, 712, 115, '西域水系索引 · 现代河道参照', 10.5, '#4a4a39', font_weight='600')
    index_rows = [
        ('A', '塔里木河（塔里木）'), ('B', '叶尔羌河（塔里木）'), ('C', '阿克苏河（阿克苏）'),
        ('D', '托什干河（阿克苏）'), ('E', '玉龙喀什河（和田）'), ('F', '孔雀河（开都—孔雀）'),
        ('G', '车尔臣河（车尔臣）'), ('H', '伊犁河（伊犁）'), ('I', '巩乃斯河（伊犁）'),
        ('J', '泽拉夫善河（泽拉夫善）'), ('K', '帕米尔河（喷赤—阿姆）'),
    ]
    for i, (letter, label) in enumerate(index_rows):
        ix = 712 if i < 6 else 826
        iy = 133 + (i % 6) * 13.5
        out.append(f'<text x="{ix}" y="{iy:.1f}" font-size="8" fill="#4a4a39">'
                   f'<tspan fill="#3b7a84" font-style="italic">{letter}</tspan> {escape(label)}</text>')
    text(out, 712, 212, 'Natural Earth 1:10m · 河网不完备，缺漏≠干涸', 8, '#7b7966')
    out.append('</g>')
    out.append('<g id="modern-reference-legend" transform="translate(-756 -68)">')
    out.append('<rect x="792" y="718" width="165" height="126" rx="4" fill="#f3efdd" fill-opacity=".92" stroke="#bbc6ae"/>')
    text(out, 808, 740, '读图 · 现代参照', 13, font_weight='600')
    out.append('<circle cx="822" cy="758" r="3" fill="#f3eeda" stroke="#4d8189" stroke-width="1.2"/>')
    text(out, 844, 762, '今城市定位（GeoNames）', 9.5)
    out.append('<path d="M810 776H834" stroke="#80aeb2" stroke-width="2"/>')
    text(out, 844, 780, '现代河湖参照', 9.5)
    out.append('<use href="#sym-grass" transform="translate(817 794) scale(.75)"/>')
    text(out, 844, 798, '水草地（现代参照景观点）', 9.5)
    out.append('<rect x="808" y="806" width="26" height="10" fill="url(#desert-stipple)" stroke="#b89a63" stroke-width=".6" stroke-dasharray="3 3"/>')
    text(out, 844, 814, '沙漠／戈壁＝示意范围（现代，非实测边界）', 9.5)
    text(out, 808, 830, '非实时水情、非唐代水系与地貌复原', 9.5, '#7b7966')
    out.append('</g></g>')
    text(out, 31, 990, '高程 ETOPO1 · 陆形水系 Natural Earth v5.1.2（西域河道 1:10m 选编）· 城市 GeoNames · 景观与沙漠范围 UNESCO／Britannica／通行界说（示意）· 详见 geography.md', 9, '#7f785f')
    out.append('</svg>')
    (ROOT / 'terrain.svg').write_text('\n'.join(out) + '\n', encoding='utf-8')
    print('Generated xuanzang/terrain.svg from local DEM, shoreline and modern waterways')


if __name__ == '__main__':
    build()
