#!/usr/bin/env python3
"""Shared oblique-relief engine: binary DEM → three-dimensional terrain SVG layers.

Project-agnostic: the engine reads and writes no data files. A project driver
supplies the make_project(...) datum, a generalized coast ring already in SVG
coordinates, and the layer orchestration; see SKILL.md for the protocol.
"""
from gzip import decompress
from html import escape
import math
from pathlib import Path
import struct

# Standard 1000×1000 canvas: terrain plate bounds and mesh spacing.
LEFT, TOP, RIGHT, BOTTOM = 18, 38, 966, 938
MESH_STEP = 6
VERTICAL_X, VERTICAL_Y = -0.012, -0.030
BASE_DEPTH = 950


def make_project(origin_lon, origin_lat, sx, sy):
    """Return project(lon, lat) → exact SVG datum coordinates, without rounding."""
    def project(lon, lat):
        return (lon - origin_lon) * sx, (origin_lat - lat) * sy
    return project


def raised(x, y, height):
    return x + VERTICAL_X * height, y + VERTICAL_Y * height


def path(points, closed=False):
    return 'M' + 'L'.join(f'{x:.2f},{y:.2f}' for x, y in points) + ('Z' if closed else '')


def geographic_path(project, points, closed=False):
    return path((project(*point) for point in points), closed)


class Elevation:
    def __init__(self, data):
        self.cols, self.rows, self.origin, self.step = struct.unpack_from('<HHhh', data)
        self.heights = struct.unpack_from(f'<{self.cols * self.rows}h', data, 8)

    @classmethod
    def from_file(cls, path):
        return cls(decompress(Path(path).read_bytes()))

    def at(self, x, y):
        u, v = (x - self.origin) / self.step, (y - self.origin) / self.step
        col, row = int(u), int(v)
        u, v = u - col, v - row
        i = row * self.cols + col
        a, b = self.heights[i:i + 2]
        c, d = self.heights[i + self.cols:i + self.cols + 2]
        return max(0, (1-v) * ((1-u)*a + u*b) + v * ((1-u)*c + u*d))


def land_intervals(ring, y):
    """Scanline intervals avoid repeated point-in-polygon work per vertex."""
    intersections = []
    previous = ring[-1]
    for current in ring:
        if (previous[1] > y) != (current[1] > y):
            intersections.append(previous[0] + (y - previous[1]) *
                                 (current[0] - previous[0]) / (current[1] - previous[1]))
        previous = current
    intersections.sort()
    return list(zip(intersections[::2], intersections[1::2]))


def vertex_row(dem, ring, y):
    spans = land_intervals(ring, y)
    return [(x, y, dem.at(x, y) if any(a <= x <= b for a, b in spans) else 0)
            for x in range(LEFT, RIGHT + 1, MESH_STEP)]


def face_color(a, b, c):
    # Normals come from the same sampled 3D surface as the projected vertices.
    ux, uy, uz = b[0]-a[0], b[1]-a[1], (b[2]-a[2]) * .022
    vx, vy, vz = c[0]-a[0], c[1]-a[1], (c[2]-a[2]) * .022
    nx, ny, nz = uy*vz-uz*vy, uz*vx-ux*vz, ux*vy-uy*vx
    norm = math.sqrt(nx*nx + ny*ny + nz*nz)
    light = max(0, (-.48*nx - .56*ny + .68*nz) / norm)
    height = (a[2] + b[2] + c[2]) / 3
    stops = ((0,(232,230,191)), (150,(219,221,178)),
             (600,(178,193,147)), (1300,(184,182,146)),
             (2200,(204,189,164)), (3200,(225,211,190)))
    for (low, rgb0), (high, rgb1) in zip(stops, stops[1:]):
        if height <= high:
            t = (height-low)/(high-low)
            rgb = [a + t*(b-a) for a,b in zip(rgb0,rgb1)]
            break
    else:
        rgb = stops[-1][1]
    shade = .69 + .39*light
    # Quantisation joins equal-colour facets within a row without hiding relief.
    return '#'+''.join(f'{max(0,min(255,round(value*shade/3)*3)):02x}' for value in rgb)


def mesh(out, dem, ring):
    out.append('<g id="terrain-mesh" clip-path="url(#land-clip)" stroke-width=".22" stroke-linejoin="round">')
    previous = vertex_row(dem, ring, TOP)
    for y in range(TOP + MESH_STEP, BOTTOM + 1, MESH_STEP):
        current = vertex_row(dem, ring, y)
        colors = {}
        for i in range(len(current)-1):
            a,b,c,d = previous[i],previous[i+1],current[i+1],current[i]
            for triangle in ((a,b,d), (b,c,d)):
                color = face_color(*triangle)
                colors.setdefault(color, []).append(path((raised(*p) for p in triangle), True))
        for color, faces in colors.items():
            out.append(f'<path fill="{color}" stroke="{color}" d="{"".join(faces)}"/>')
        previous = current
    out.append('</g>')


def sidewalls(out, dem, ring):
    # Continue the actual boundary heights down to a common below-sea datum.
    south = vertex_row(dem, ring, BOTTOM)
    east = []
    for y in range(TOP, BOTTOM+1, MESH_STEP):
        spans = land_intervals(ring, y)
        height = dem.at(RIGHT, y) if any(a <= RIGHT <= b for a,b in spans) else 0
        east.append((RIGHT,y,height))
    out.append('<g id="terrain-sidewalls" stroke="#8f8068" stroke-width=".35">')
    for edge, fill in ((south,'#b2a184'), (east,'#998d76')):
        for a,b in zip(edge, edge[1:]):
            polygon = [raised(*a), raised(*b), raised(b[0],b[1],-BASE_DEPTH), raised(a[0],a[1],-BASE_DEPTH)]
            out.append(f'<path d="{path(polygon,True)}" fill="{fill}"/>')
        for depth in (300,620):
            out.append(f'<path d="{path(raised(x,y,-depth) for x,y,_ in edge)}" fill="none" stroke="#d9c5a2" stroke-width="1.2"/>')
    out.append('</g>')


def text(out, x, y, label, size=12, fill='#4a4a39', anchor='start', **attrs):
    extra = ' '.join(f'{key.replace("_","-")}="{escape(str(value),quote=True)}"' for key,value in attrs.items())
    out.append(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" paint-order="stroke" stroke="#f4eed9" stroke-width="3" stroke-linejoin="round" {extra}>{escape(label)}</text>')
