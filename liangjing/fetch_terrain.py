"""Recreate the two local basemap inputs; network needed only to refresh them.

Uses Pillow and Python 3.10+. The cartographic build itself runs offline (relief.py).
Natural Earth 1:50m Land is public domain. Mapzen Terrain Tiles: global GMTED2010
and SRTM courtesy of USGS; ETOPO1 courtesy of NOAA/NCEI. Height resampling and
cartographic modifications are by this atlas, not the original data providers.
"""
from concurrent.futures import ThreadPoolExecutor
from gzip import compress
from io import BytesIO
import json
import math
from pathlib import Path
import struct
from urllib.request import urlopen

from PIL import Image

OUT = Path(__file__).resolve().parent / 'geography'
ZOOM = 7
# Unprojected grid in map pixels: rows run southward, with a southern margin
# for mountains whose displaced peaks project back into the visible page.
ORIGIN = -6
STEP = 3
COLS = 339
ROWS = 362


def source_pixel(x, y):
    lon, lat = 112.6 + x / 104, 40.9 - y / 103
    scale = (1 << ZOOM) * 256
    return (lon + 180) * scale / 360 - .5, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) * scale / 2 - .5


def elevation():
    xs = [source_pixel(ORIGIN + STEP*c, 0)[0] for c in range(COLS)]
    ys = [source_pixel(0, ORIGIN + STEP*r)[1] for r in range(ROWS)]
    keys = [(x, y) for x in range(int(min(xs))//256, (int(max(xs))+1)//256 + 1)
            for y in range(int(min(ys))//256, (int(max(ys))+1)//256 + 1)]
    def fetch(key):
        x, y = key
        url = f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{ZOOM}/{x}/{y}.png'
        with urlopen(url, timeout=40) as reply:
            return key, Image.open(BytesIO(reply.read())).convert('RGB')
    with ThreadPoolExecutor(6) as pool:
        tiles = dict(pool.map(fetch, keys))
    def height(i, j):
        r, g, b = tiles[i//256,j//256].getpixel((i%256, j%256))
        return 256*r + g + b/256 - 32768
    grid = []
    for y in ys:
        j = int(y)
        v = y - j
        for x in xs:
            i = int(x)
            u = x-i
            h = (1-v)*((1-u)*height(i,j) + u*height(i+1,j)) + v*((1-u)*height(i,j+1) + u*height(i+1,j+1))
            grid.append(round(h))
    # Little-endian: grid width, height, origin (both axes), spacing, then signed metres.
    data = struct.pack('<HHhh', COLS, ROWS, ORIGIN, STEP) + struct.pack(f'<{len(grid)}h', *grid)
    (OUT/'heights.bin.gz').write_bytes(compress(data, mtime=0))


def clip(poly, axis, edge, sign):
    kept = []
    if not poly:
        return kept
    prev = poly[-1]
    for curr in poly:
        a, b = sign*(prev[axis]-edge), sign*(curr[axis]-edge)
        if (a >= 0) != (b >= 0):
            t = a/(a-b)
            kept.append([prev[k] + t*(curr[k]-prev[k]) for k in (0,1)])
        if b >= 0:
            kept.append(curr)
        prev = curr
    return kept


def shoreline():
    url = 'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_50m_land.geojson'
    with urlopen(url, timeout=40) as response:
        features = json.load(response)['features']
    land = []
    for f in features:
        geom = f['geometry']
        polygons = geom['coordinates'] if geom['type']=='MultiPolygon' else [geom['coordinates']]
        for polygon in polygons:
            # Source land is a coastline mask, not an inland-water dataset.
            ring = polygon[0]
            for a,e,s in ((0,112,1),(0,122.8,-1),(1,30.6,1),(1,41.3,-1)):
                ring = clip(ring,a,e,s)
            if len(ring)>2:
                land.append([[round(x,4),round(y,4)] for x,y in ring])
    (OUT/'coast.json').write_text(json.dumps(land, separators=(',',':'))+'\n')


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    elevation()
    shoreline()
