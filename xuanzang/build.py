#!/usr/bin/env python3
"""Assemble xuanzang/journey.json, route.svg and index.html.

events.json (hand-curated, the only route source) + geography/places.json
(ancient/modern gazetteer) -> journey.json in the svg-journey-player schema.
The same ancient layer is stamped onto terrain.svg twice: once with the full
static route (route.svg), once without it for the animation player
(index.html). Runs offline; reads only local geography inputs.
"""
import importlib.util
import json
import math
import sys
import tempfile
from html import escape
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / '.agents/skills/svg-journey-player/scripts'
sys.path.insert(0, str(SKILL))
from build_journey import build as build_player

ROOT = Path(__file__).resolve().parent

SYMBOLS = {'city': ('anc-city', '城楼＝城址'), 'stupa': ('anc-stupa', '塔寺＝寺院遗迹'),
           'pass': ('anc-pass', '双峰＝山口通道'), 'region': ('anc-region', '菱形＝古国区域约位')}
PHASES = {'west': '西行入印', 'india': '印度游学', 'east': '东归'}
COLORS = {'west': '#a13f2c', 'india': '#2f6f4f', 'east': '#31479b'}


# Label offsets, hand-tuned on the rendered PNG; geography never moves.
LABEL = {
    'changan': (-7, -7, 'end'), 'qinzhou': (7, 3, 'start'), 'lanzhou': (7, 3, 'start'),
    'liangzhou': (7, -6, 'start'), 'guazhou': (7, 8, 'start'), 'yiwu': (-7, -7, 'end'),
    'gaochang': (-10, -8, 'end'), 'agni': (7, 8, 'start'), 'qiuci': (7, -6, 'start'),
    'baluka': (7, 3, 'start'), 'ishikul': (8, -4, 'start'), 'suye': (-9, -7, 'end'),
    'qianquan': (7, -6, 'start'), 'talas': (-7, -7, 'end'), 'zheshi': (7, -6, 'start'),
    'samarkand': (-9, -8, 'end'), 'huoguo': (8, -4, 'start'), 'bohe': (-9, -8, 'end'),
    'fanyanna': (-9, -9, 'end'), 'jabetisi': (9, -4, 'start'), 'lampaka': (-8, -7, 'end'),
    'gandhara': (9, 2, 'start'), 'wuzhangna': (-9, -6, 'end'), 'taxila': (9, 6, 'start'),
    'jalandhara': (-8, -7, 'end'), 'mathura': (-9, -7, 'end'), 'kannauj': (-12, -11, 'end'),
    'utka': (-9, -6, 'end'), 'kalinga': (-9, 8, 'end'), 'kosala_south': (-9, -7, 'end'),
    'dhanakataka': (-9, 9, 'end'), 'kanchipura': (-9, -8, 'end'),
    'malava': (-9, -7, 'end'), 'valabhi': (-9, 8, 'end'), 'kamarupa': (9, -6, 'start'),
    'irana': (9, -5, 'start'), 'champa': (-8, -6, 'end'), 'kajangala': (9, 3, 'start'),
    'udabhanda': (9, -5, 'start'), 'andarab': (-9, -7, 'end'),
    'damiiti': (-9, -6, 'end'), 'pomiluo': (9, -5, 'start'), 'qiepantuo': (9, 2, 'start'),
    'wusha': (-9, -6, 'end'), 'qiesha': (-9, -7, 'end'), 'zhuojujia': (-9, 8, 'end'),
    'yutian': (-12, -8, 'end'), 'zhemotuo': (-9, -7, 'end'), 'nabobo': (-9, -8, 'end'),
    'shazhou': (9, -6, 'start'),
}
ALWAYS_LABELLED = {'changan', 'gaochang', 'suye', 'samarkand', 'fanyanna', 'kashmir',
                   'nalanda', 'kanchipura', 'kannauj', 'qiepantuo', 'yutian', 'shazhou'}
INDEX_REGIONS = [  # numbered edge index, per dense region
    ('河西与塔里木', ('guazhou', 'yiwu', 'agni', 'qiuci', 'baluka', 'wusha', 'qiesha', 'zhuojujia', 'zhemotuo', 'nabobo')),
    ('中亚与兴都库什', ('qianquan', 'talas', 'zheshi', 'huoguo', 'bohe', 'jabetisi', 'lampaka', 'urasha', 'andarab', 'damiiti', 'pomiluo')),
    ('犍陀罗与五河', ('gandhara', 'wuzhangna', 'taxila', 'udabhanda', 'jalandhara')),
    ('恒河流域', ('sravasti', 'kapilavastu', 'kushinagar', 'sarnath', 'vaishali', 'pataliputra', 'bodhi', 'rajagriha')),
    ('东印度沿海', ('irana', 'champa', 'kajangala', 'samatata', 'tamralipti', 'utka', 'kalinga', 'kamarupa')),
    ('中印度内陆', ('ayodhya', 'mathura', 'prayaga', 'kosambi', 'kosala_south', 'dhanakataka', 'malava', 'valabhi')),
]
BADGE = {  # numbered-circle offset from the icon, default (8, -9); anchors never move
    'guazhou': (10, 8),
    'sravasti': (-10, -11), 'kapilavastu': (11, -7), 'kushinagar': (11, -2),
    'sarnath': (-11, 2), 'vaishali': (12, -12), 'pataliputra': (12, -5),
    'bodhi': (-11, 4), 'rajagriha': (13, 7), 'prayaga': (12, -10), 'kosambi': (-11, -4),
    'yiwu': (10, -8), 'ayodhya': (9, -9), 'irana': (10, -8), 'champa': (12, -10),
    'kajangala': (10, -9), 'zheshi': (9, -9), 'qiuci': (9, -9),
}
LEADER = {'nalanda': (24, -35)}  # always-labelled places displaced into free space（相对图标的偏移）

HISTORICAL_NOTES = {  # 文献景观注（《大唐西域记》卷一）：只叠加在 route.svg 与播放器上，
    # 非新增停靠点、非可用补水点；引线从原编号旁出发
    'qianquan': {'symbol': 'sym-grass-spring', 'symbol_offset': (-15, 18),
                 'text': '千泉 · 泉草（约位）', 'text_offset': (0, -26), 'anchor': 'middle',
                 'leader': (0, -19)},
    'agni': {'text': '焉耆 · 灌溉绿洲', 'text_offset': (22, 14), 'anchor': 'start',
             'leader': (11, 11)},
}


def project_loader():
    spec = importlib.util.spec_from_file_location('xuanzang_relief', ROOT / 'relief.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.project


def load_inputs():
    places = json.loads((ROOT / 'geography/places.json').read_text())
    events = json.loads((ROOT / 'events.json').read_text())
    by_id = {}
    for section in ('ancient', 'modern'):
        for entry in places[section]:
            if entry['id'] in by_id:
                raise SystemExit(f'duplicate place id: {entry["id"]}')
            by_id[entry['id']] = entry
    for entry in by_id.values():
        lon, lat = entry.get('lon'), entry.get('lat')
        if (lon is None) != (lat is None):
            raise SystemExit(f'half-located place: {entry["id"]}')
        if lon is not None and not (-180 <= lon <= 180 and -90 <= lat <= 90):
            raise SystemExit(f'invalid coordinates: {entry["id"]}')
    for event in events:
        if event['phase'] not in PHASES:
            raise SystemExit(f'unknown phase in {event["id"]}')
        for stop in event['stops']:
            if isinstance(stop, str):
                if stop not in by_id:
                    raise SystemExit(f'unknown place ref {stop} in {event["id"]}')
                if by_id[stop].get('lon') is None:
                    raise SystemExit(f'unlocated place on route: {stop} in {event["id"]}')
            else:
                if not (-180 <= stop['lon'] <= 180 and -90 <= stop['lat'] <= 90):
                    raise SystemExit(f'invalid waypoint in {event["id"]}')
                if not stop.get('basis'):
                    raise SystemExit(f'waypoint without basis in {event["id"]}')
    if events[0]['stops'][0] != 'changan' or events[-1]['stops'][-1] != 'changan':
        raise SystemExit('journey must start and end at Tang Chang\'an')
    return places, events, by_id


def resolve_points(stops, by_id):
    points = []
    for stop in stops:
        if isinstance(stop, str):
            entry = by_id[stop]
            points.append([entry['lon'], entry['lat']])
        else:
            points.append([stop['lon'], stop['lat']])
    return points


def haversine(a, b):
    lon1, lat1, lon2, lat2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(h))


def distance_text(points):
    if len(points) < 2 or all(p == points[0] for p in points):
        return '约 0 公里（停留节点，不计里程）'
    total = sum(haversine(a, b) for a, b in zip(points, points[1:]))
    return f'约 {round(total / 10) * 10} 公里（锚点间示意距离，非史载里程）'


def make_journey(events, by_id):
    journey = []
    for index, event in enumerate(events):
        points = resolve_points(event['stops'], by_id)
        journey.append({'day': index + 1, 'phase': event['phase'],
                        'date': f"{event['ce']} · {event['tang']}",
                        'date_kind': event['time'], 'date_rel': event['date'],
                        'place': event['place'], 'note': event['note'], 'evidence': event['evidence'],
                        'distance': distance_text(points), 'inferred': event['inferred'],
                        'points': points})
    (ROOT / 'journey.json').write_text(json.dumps(journey, ensure_ascii=False, indent=1) + '\n')
    return journey


def ancient_defs():
    out = ['<defs>',
           '<g id="anc-city" stroke="#4a3f30" stroke-linejoin="round" stroke-width=".9">'
           '<path d="M-9 5h18"/><path d="M-7 5V-1h14V5" fill="#e3d3a6"/>'
           '<path d="M-4-1v-6h8v6" fill="#d7c59d"/><path d="M-6-7h12l-2 3h-8Z" fill="#b9a47f"/>'
           '<path d="M-1.5 5V1h3v4" fill="#6b5b45"/></g>',
           '<g id="anc-stupa" stroke="#4a3f30" stroke-linejoin="round" stroke-width=".9">'
           '<path d="M-8 5h16"/><path d="M-5 5v-3h10v3" fill="#e3d3a6"/>'
           '<path d="M-4-2a4 4 0 0 1 8 0q0 2-4 2t-4-2Z" fill="#d7c59d"/>'
           '<path d="M0-2v-5"/><circle cy="-8" r="1.4" fill="#b9a47f"/></g>',
           '<g id="anc-pass" stroke="#4a3f30" stroke-linejoin="round" stroke-width=".9">'
           '<path d="M-11 5-4-7l3 5 3-5 7 12" fill="#e3d3a6"/><path d="M-4-7l-1.5-3M4-7l1.5-3" fill="none"/></g>',
           '<g id="anc-region" fill="none" stroke="#4a3f30" stroke-width="1.1"><path d="M0-8 7 0 0 8-7 0Z" fill="#e9dfc2"/></g>',
           '</defs>']
    return ''.join(out)


def ancient_layer(by_id, events):
    """One icon per ancient place, in first-visit order; above the journey slot."""
    used, seen = [], set()
    for event in events:
        for stop in event['stops']:
            if isinstance(stop, str) and stop not in seen:
                seen.add(stop)
                used.append(stop)
    counter, n = {}, 0
    for _, ids in INDEX_REGIONS:
        for pid in ids:
            n += 1
            counter[pid] = n
    out = ['<g id="ancient-layer" aria-label="唐代古地名层">', ancient_defs()]
    for pid in used:
        entry = by_id[pid]
        x, y = project(entry['lon'], entry['lat'])
        symbol = SYMBOLS[entry['type']][0]
        title = f"{entry['name']}（{entry['precision']}）：{entry['modern']}"
        if pid in counter:
            title = f"{counter[pid]} · {title}"
        out.append(f'<use id="anc-{pid}" href="#{symbol}" transform="translate({x:.2f} {y:.2f}) scale(1.15)">'
                   f'<title>{escape(title)}</title></use>')
        if pid in counter:
            bdx, bdy = BADGE.get(pid, (8, -9))
            bx, by = x + bdx, y + bdy
            tip = escape(f"{counter[pid]} · {entry['name']}（{entry['precision']}）：{entry['modern']}")
            out.append(f'<g data-tip="{tip}">'
                       f'<circle cx="{bx:.2f}" cy="{by:.2f}" r="5.4" fill="#f8f4e4" stroke="#4a3f30" stroke-width=".8"/>'
                       f'<text x="{bx:.2f}" y="{by + 2.8:.2f}" font-size="8" text-anchor="middle" fill="#4a3f30">{counter[pid]}</text></g>')
        note = HISTORICAL_NOTES.get(pid)
        if note:
            nx, ny = (bx, by) if pid in counter else (x + 8, y - 6)
            if note.get('symbol'):
                sx, sy = note['symbol_offset']
                out.append(f'<use href="#{note["symbol"]}" transform="translate({x + sx:.2f} {y + sy:.2f})"/>')
            ldx, ldy = note['leader']
            out.append(f'<path d="M{nx:.2f},{ny:.2f}L{x + ldx:.2f},{y + ldy:.2f}" fill="none" stroke="#5b6b4f" stroke-width=".7" stroke-opacity=".8"/>')
            tx, ty = note['text_offset']
            out.append(f'<text x="{x + tx:.2f}" y="{y + ty:.2f}" font-size="9.5" fill="#5b6b4f" text-anchor="{note["anchor"]}" '
                       f'paint-order="stroke" stroke="#f4eed9" stroke-width="3" stroke-linejoin="round">{escape(note["text"])}</text>')
        dx, dy, anchor = LABEL.get(pid, (8, -6, 'start'))
        if pid in ALWAYS_LABELLED:
            ldx, ldy = LEADER.get(pid, (dx, dy))
            lx, ly = x + ldx, y + ldy
            if pid in LEADER:
                out.append(f'<path d="M{x:.2f},{y:.2f}L{lx - 4:.2f},{ly - 3:.2f}" fill="none" stroke="#4a3f30" stroke-width=".7" stroke-opacity=".75"/>')
            out.append(f'<text x="{lx:.2f}" y="{ly:.2f}" font-size="13" font-weight="600" fill="#3f3428" '
                       f'text-anchor="{anchor}" paint-order="stroke" stroke="#f4eed9" stroke-width="3" '
                       f'stroke-linejoin="round">{escape(entry["name"])}</text>')
    out.append('</g>')
    return ''.join(out), counter


def legend_panel(counter, by_id):
    # 图例位于左下阿拉伯海空白区（东扩后原右下位置会盖住华南与中南半岛）
    out = ['<g id="map-legend">',
           '<rect x="36" y="640" width="248" height="290" rx="4" fill="#f3efdd" fill-opacity=".93" stroke="#bbc6ae"/>',
           '<text x="50" y="664" font-size="13" font-weight="600" fill="#514a37">读图 · 唐贞观年间（629–645）</text>']
    y = 682
    for phase, name in PHASES.items():
        out.append(f'<path d="M50 {y - 3}H72" stroke="{COLORS[phase]}" stroke-width="2.4" fill="none"/>')
        out.append(f'<text x="78" y="{y}" font-size="9.5" fill="#4a4a39">{name}</text>')
        y += 13
    out.append(f'<path d="M50 {y - 3}H72" stroke="#4a4a39" stroke-width="2" stroke-dasharray="5 4" fill="none"/>')
    out.append(f'<text x="78" y="{y}" font-size="9.5" fill="#4a4a39">虚线＝推测走廊（附依据）</text>')
    y += 13
    for key, (symbol, hint) in SYMBOLS.items():
        out.append(f'<use href="#{symbol}" transform="translate(57 {y - 3}) scale(.7)"/>')
        out.append(f'<text x="78" y="{y}" font-size="9.5" fill="#4a4a39">{hint}</text>')
        y += 13
    y += 3
    out.append(f'<text x="50" y="{y}" font-size="8.5" fill="#5b6b4f">泉草／绿洲小注＝文献景观约位（《西域记》卷一）</text>')
    y += 12
    out.append(f'<text x="50" y="{y}" font-size="9.5" fill="#7b7966">编号索引（同名古址只绘一图标）：</text>')
    y += 12
    for region, ids in INDEX_REGIONS:
        text = f'{region}：' + '　'.join(f'{counter[pid]}{by_id[pid]["name"]}' for pid in ids)
        while text:
            out.append(f'<text x="50" y="{y}" font-size="8.2" fill="#4a4a39">{escape(text[:40])}</text>')
            text = text[40:]
            y += 9.2
    out.append('</g>')
    return ''.join(out)


def static_route_group(journey):
    out = ['<defs>']
    for phase, color in COLORS.items():
        out.append(f'<marker id="arrow-{phase}" viewBox="0 0 8 8" refX="5" refY="4" markerWidth="4.5" '
                   f'markerHeight="4.5" orient="auto-start-reverse"><path d="M0 0L8 4 0 8Z" fill="{color}"/></marker>')
    out.append('</defs><g id="static-route" aria-label="全程行程线，方向箭头示行进方向">')
    for item in journey:
        points = item['points']
        if len(points) < 2 or all(p == points[0] for p in points):
            continue
        xy = [f'{x:.2f},{y:.2f}' for x, y in (project(*p) for p in points)]
        color = COLORS[item['phase']]
        dash = ' stroke-dasharray="6 4"' if item['inferred'] else ''
        out.append(f'<path d="M{"L".join(xy)}" fill="none" stroke="{color}" stroke-width="2.6" '
                   f'stroke-opacity=".85"{dash} marker-end="url(#arrow-{item["phase"]})">'
                   f'<title>{escape(item["place"] + " · " + item["date"])}</title></path>')
    out.append('</g>')
    return ''.join(out)


def main():
    global project
    project = project_loader()
    places, events, by_id = load_inputs()
    journey = make_journey(events, by_id)
    ancient, counter = ancient_layer(by_id, events)
    terrain = (ROOT / 'terrain.svg').read_text()
    assert '<!-- journey-lines -->' in terrain, 'terrain.svg lacks the journey slot'

    route = terrain.replace('<!-- journey-lines -->',
                            static_route_group(journey) + ancient + legend_panel(counter, by_id), 1)
    route = route.replace('玄奘西行 · 现代地势基准图', '玄奘西行 · 三维往返行程图')
    route = route.replace('不含古地名、行程线与游标',
                          '在其上叠加唐代古地名层与全程行程线；实线为文献可确认的行进次序，'
                          '跨山越漠的推测走廊画虚线并注明依据；现代河道不声称为唐代水系')
    route = route.replace('古地名与行程线另见 route.svg', '古地名层与全程行程线（静图）')
    start = route.find('<g id="modern-reference-legend"')  # terrain 读图小框与 route 图例重复
    assert start > -1, 'terrain.svg lacks the modern-reference-legend id'
    end = route.find('</g></g>', start) + 8  # 该组与外层 map-furniture 组共用收尾标签
    route = route[:start] + '</g>' + route[end:]  # 补回 map-furniture 的收尾
    (ROOT / 'route.svg').write_text(route, encoding='utf-8')

    with tempfile.TemporaryDirectory(prefix='xuanzang-anim-') as tmp:
        anim_map = Path(tmp) / 'map.svg'
        anim_map.write_text(terrain.replace('<!-- journey-lines -->', '<!-- journey-lines -->' + ancient, 1),
                            encoding='utf-8')
        build_player(ROOT / 'journey.json', anim_map, ROOT / 'player.html.in',
                     ROOT / 'index.html', project_path=ROOT / 'relief.py', marker_label='奘')
    html = (ROOT / 'index.html').read_text()
    css = '\n'.join(f'#travel-{i}{{stroke:{COLORS[item["phase"]]}}}' for i, item in enumerate(journey))
    css += '\n' + '\n'.join(f'#days button:nth-child({i + 1})[aria-current=true]{{background:{COLORS[item["phase"]]};'
                            f'border-color:{COLORS[item["phase"]]}}}' for i, item in enumerate(journey))
    html = html.replace('/* @@PHASE-CSS@@ */', css)
    (ROOT / 'index.html').write_text(html)
    print(f'Built xuanzang: {len(journey)} nodes -> journey.json, route.svg, index.html')


if __name__ == '__main__':
    main()
