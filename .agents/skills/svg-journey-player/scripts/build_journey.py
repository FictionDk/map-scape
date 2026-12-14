#!/usr/bin/env python3
"""Assemble a self-contained SVG journey player page. Python standard library only.

Usage:
  python3 build_journey.py JOURNEY.json MAP.svg TEMPLATE.html -o OUT.html \
      --project module.py [--marker-label 行]

The --project module must expose a side-effect-free project(lon, lat) -> (x, y)
that shares the map's datum (see SKILL.md).
"""
import argparse
import importlib.util
import json
from pathlib import Path
import xml.etree.ElementTree as ET

MARKER = '''<g id="traveller" aria-hidden="true"><circle r="12" fill="#fff7dd" fill-opacity=".85" stroke="#9c3827" stroke-width="1.5"/><path d="M0 5V-24M1-24H23L19-18 23-12H1" fill="#a13f2c" stroke="#f9f0d8" stroke-width="1.4"/><text x="11" y="-15" fill="#fff8df" font-size="9" text-anchor="middle" font-family="sans-serif">{label}</text><circle r="4" fill="#a13f2c" stroke="#fff8df" stroke-width="1.5"/></g>'''


def load_project(path):
    spec = importlib.util.spec_from_file_location('journey_project', str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.project


def build(journey_path, map_path, template_path, out_path, project_path, marker_label='行'):
    journey = json.loads(Path(journey_path).read_text())
    days = [item['day'] for item in journey]
    assert days == list(range(1, len(journey) + 1)), 'Days must be consecutive integers starting at 1'
    project = load_project(project_path)
    overlays = []
    for index, item in enumerate(journey):
        points = item['points']
        # Missing daily positions stay blank; never interpolate across an evidence gap.
        if not points:
            continue
        xy = [project(*point) for point in points]
        if len(xy) == 1:
            xy.append(xy[0])
        d = 'M' + ' L'.join(f'{x},{y}' for x, y in xy)
        tip = (item['place'] + ' · ' + item['date']).replace('&', '&amp;').replace('<', '&lt;').replace('"', '&quot;')
        spec = ' journey-spec' if item.get('inferred') else ''
        overlays.append(f'<path class="journey-base" d="{d}" data-tip="{tip}"/><mask id="mask-{index}" maskUnits="userSpaceOnUse"><path id="reveal-{index}" class="journey-reveal" d="{d}"/></mask><path id="travel-{index}" class="journey-ink{spec}" d="{d}" mask="url(#mask-{index})" data-tip="{tip}"/>')
    svg = Path(map_path).read_text()
    ET.fromstring(svg)
    assert '<!-- journey-lines -->' in svg, 'Missing route insertion anchor'
    svg = svg.replace('<!-- journey-lines -->', '<g aria-hidden="true">' + ''.join(overlays) + '</g>')
    svg = svg.replace('</svg>', MARKER.format(label=marker_label) + '</svg>')
    data = json.dumps(journey, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    html = Path(template_path).read_text()
    player = (Path(__file__).resolve().parent / 'player.js').read_text()
    for token, value in [('@@MAP@@', svg), ('@@DATA@@', data), ('@@PLAYER@@', player)]:
        html = html.replace(token, value)
    Path(out_path).write_text(html)
    print(f'Built {out_path}; {len(journey)} days, all map and player assets embedded')


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('journey', help='journey.json: ordered day records with points=[lon, lat]')
    parser.add_argument('map', help='base map SVG containing <!-- journey-lines --> anchor')
    parser.add_argument('template', help='HTML template with @@MAP@@/@@DATA@@/@@PLAYER@@ placeholders')
    parser.add_argument('-o', '--output', required=True, help='output HTML path')
    parser.add_argument('--project', required=True, help='Python module file exposing project(lon, lat)')
    parser.add_argument('--marker-label', default='行', help='seal character drawn inside the traveller marker')
    args = parser.parse_args()
    build(args.journey, args.map, args.template, args.output, args.project, args.marker_label)


if __name__ == '__main__':
    main()
