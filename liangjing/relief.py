#!/usr/bin/env python3
"""Build the offline, north-up relief atlas from the bundled geography inputs.

Thin driver over the shared svg-relief-terrain engine; this file only holds the
liangjing datum, city labels, historical coast generalisation and orchestration.

The public project() is the unchanged geographic datum used by the journey
player. Only terrain vertices have a vertical, oblique displacement. Importing
this module neither opens data files nor redraws the atlas.
"""
import json
from html import escape
from pathlib import Path
import sys

SKILL = Path(__file__).resolve().parents[1] / '.agents/skills/svg-relief-terrain/scripts'
sys.path.insert(0, str(SKILL))

from relief_engine import Elevation, geographic_path, make_project, mesh, path, sidewalls, text

ROOT = Path(__file__).resolve().parent

project = make_project(112.6, 40.9, 104, 103)


def historical_coast():
    # These two alluvial shore segments are explicitly schematic, not a survey
    # of 1425. Omit modern Chongming and the post-1855 Yellow River delta.
    ring = max(json.loads((ROOT / 'geography/coast.json').read_text()), key=len)
    start, end = ring.index([117.7667, 38.3117]), ring.index([119.4499, 37.1248])
    ring[start + 1:end] = [[118.02,38.12], [118.15,37.95], [118.20,37.72],
                          [118.38,37.47], [118.62,37.29], [118.98,37.18]]
    start, end = ring.index([119.4268, 34.7142]), ring.index([120.1841, 31.9662])
    ring[start + 1:end] = [[119.62,34.46], [119.94,34.27], [119.86,34.08],
                          [119.96,33.85], [120.12,33.50], [120.17,33.14],
                          [120.22,32.80], [120.25,32.53], [120.41,32.27],
                          [120.50,32.10]]
    return ring


# The ancient labels use approximate old-town sites, not modern municipal centroids.
# Each modern locator has its own longitude/latitude; proximity is not identity.
CITIES = (
    ('南京·应天府',118.78,32.04,'今南京',118.80,32.06,615,902,'end',1.25),
    ('仪真',119.18,32.27,'今仪征',119.18,32.27,658,861,'end',.65),
    ('扬州',119.43,32.40,'今扬州',119.42,32.40,743,877,'start',.85),
    ('高邮',119.44,32.79,'今高邮',119.46,32.78,744,832,'start',.65),
    ('淮安府',119.14,33.51,'今淮安·淮安区',119.14,33.50,715,769,'start',.85),
    ('清江浦',119.02,33.61,'今淮安·清江浦区',119.03,33.60,647,735,'end',.6),
    ('宿迁',118.30,33.96,'今宿迁一带',118.28,33.96,611,710,'start',.65),
    ('徐州',117.19,34.27,'今徐州',117.18,34.26,450,692,'end',.85),
    ('沛县',116.93,34.73,'今沛县一带',116.94,34.72,477,637,'start',.65),
    ('济宁',116.57,35.41,'今济宁',116.59,35.42,444,574,'start',.8),
    ('南旺',116.36,35.58,'今汶上·南旺镇',116.36,35.58,384,538,'end',.55),
    ('东昌府',115.98,36.46,'今聊城',115.98,36.45,378,461,'start',.8),
    ('济南府',117.03,36.68,'今济南',117.00,36.65,490,425,'start',.85),
    ('临清',115.70,36.92,'今临清',115.71,36.84,295,397,'end',.8),
    ('德州',116.30,37.45,'今德州',116.30,37.45,410,352,'start',.8),
    ('沧州',116.86,38.31,'今沧州一带',116.84,38.30,470,268,'start',.75),
    ('直沽·天津卫',117.18,39.16,'今天津',117.20,39.13,503,182,'start',.85),
    ('通州',116.66,39.91,'今北京·通州区',116.66,39.91,460,112,'start',.7),
    ('北京·顺天府',116.40,39.90,'今北京',116.40,39.90,397,69,'middle',1.25),
    ('良乡',116.14,39.73,'今北京·房山区',116.14,39.73,344,151,'end',.65),
)


def cities(out):
    out.append('<!-- journey-lines -->')
    out.append('<g id="city-labels">')
    for ancient,lon,lat,modern,mlon,mlat,lx,ly,anchor,scale in CITIES:
        x,y = project(lon,lat)
        mx,my = project(mlon,mlat)
        endpoint = lx + (5 if anchor == 'end' else -5 if anchor == 'start' else 0)
        out.append(f'<path d="M{x:.2f},{y:.2f}L{endpoint},{ly-5}" fill="none" stroke="#746c53" stroke-width=".7"/>')
        out.append(f'<use href="#ming-city" transform="translate({x:.2f} {y:.2f}) scale({scale})"><title>{escape(ancient)}：明式城池图符，非城墙测绘</title></use>')
        out.append(f'<circle cx="{mx:.2f}" cy="{my:.2f}" r="2.5" fill="#f6f1de" stroke="#397e87" stroke-width="1.2"><title>{escape(modern)}：现代地理定位参照</title></circle>')
        text(out,lx,ly,ancient,16 if scale>1 else 13,font_weight='600',anchor=anchor)
        text(out,lx,ly+14,modern,9.5,'#39737a',anchor)
    for label,lon,lat,dx,dy in (('今青岛',120.38,36.07,13,7),('今郑州',113.63,34.75,12,4)):
        x,y = project(lon,lat)
        out.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="2.5" fill="#f6f1de" stroke="#397e87" stroke-width="1.2"/>')
        text(out,x+dx,y+dy,label,11,'#39737a')
    out.append('</g>')


def build():
    dem = Elevation.from_file(ROOT / 'geography/heights.bin.gz')
    water = json.loads((ROOT / 'geography/waterways.json').read_text())
    coast = historical_coast()
    ring = [project(*point) for point in coast]
    coast_d = path(ring,True)
    out = ['<svg xmlns="http://www.w3.org/2000/svg" id="liangjing-terrain" width="1000" height="1000" viewBox="0 0 1000 1000" role="img" aria-labelledby="terrain-title terrain-desc" font-family="Noto Serif CJK SC,Source Han Serif SC,Droid Sans Fallback,serif">',
           '<title id="terrain-title">两京山河：洪熙元年运河地形图</title>',
           '<desc id="terrain-desc">北上南京至北京，含良乡。现代DEM顶点构成立体三角面和厚地台；明初河漕走廊、大清河（济水故道）与济南—德州官道示意，历史岸线概化。青色圆点及今字为现代城市定位；古城图符并非城墙实测。黄河以南流入泗淮的分流示意，不画1855年后的北流河道。</desc>',
           '<defs>',
           '<linearGradient id="sea" x2=".7" y2="1"><stop stop-color="#c6dce0"/><stop offset="1" stop-color="#e1e9de"/></linearGradient>',
           f'<path id="land-outline" d="{coast_d}"/>',
           '<clipPath id="plate-clip"><rect x="18" y="38" width="948" height="900"/></clipPath>',
           '<clipPath id="land-clip"><use href="#land-outline"/></clipPath>',
           '<pattern id="sea-ripples" width="69" height="43" patternUnits="userSpaceOnUse"><path d="M5 12q8 3 17 0m28 20q8 3 15 0" fill="none" stroke="#759da5" stroke-width=".75" opacity=".23"/></pattern>',
           '<g id="ming-city" stroke="#675640" stroke-linejoin="round" stroke-width=".7">',
           '<path d="M-15 0L-6-7 15-4 6 4Z" fill="#d7c59d"/>',
           '<path d="M-15-4L6 0 6 6-15 2Z" fill="#b9a47f"/><path d="M6 0L15-8 15-2 6 6Z" fill="#8f8166"/>',
           '<path d="M-15-4V-7h3v3l3 .6v-3h3v3l3 .6v-3h3v3l3 .6v-3h3v3l3 .6V0Z" fill="#e8d5aa"/>',
           '<path d="M6 0V-3l3-2v-3l3-2v3l3-1v-3" fill="none"/>',
           '<path d="M-5 0v-4h7v5" fill="#dbc59c"/><path d="M-8-4l6-6 7 7-6-1Z" fill="#777b70"/>',
           '<path d="M-1 5V2q1-3 3 0v3" fill="#584c3e"/>',
           '<path d="M-10-10v-4h5v5m2-1v-5h6v6" fill="#d9c39a"/><path d="M-13-14l5-4 6 5m-4-2 6-5 6 6" fill="#777b70"/>',
           '</g></defs>',
           '<rect width="1000" height="1000" fill="#f4efdf"/>',
           '<path d="M27 952L976 952 985 979 41 981Z" fill="#655943" opacity=".10"/>']
    sidewalls(out,dem,ring)
    out.append('<g clip-path="url(#plate-clip)">')
    out.append('<rect x="18" y="38" width="948" height="900" fill="url(#sea)"/>')
    out.append('<rect x="18" y="38" width="948" height="900" fill="url(#sea-ripples)"/>')
    out.append('<use href="#land-outline" fill="none" stroke="#aacbd0" stroke-width="8"/>')
    out.append('<use href="#land-outline" fill="#e5e4be"/>')
    mesh(out,dem,ring)
    out.append('<use href="#land-outline" fill="none" stroke="#879b89" stroke-width=".8"/>')
    out.append('<g fill="none" stroke="#6c837a" stroke-width=".5" opacity=".15">')
    for lon in (114,116,118,120,122):
        x,_ = project(lon,40)
        out.append(f'<path d="M{x:.2f} 38V938"/>')
    for lat in (32,34,36,38,40):
        _,y = project(116,lat)
        out.append(f'<path d="M18 {y:.2f}H966"/>')
    out.append('</g>')
    out.append('<g id="historical-waterways" fill="none" stroke-linecap="round" stroke-linejoin="round">')
    for name,points in water['lakes']:
        out.append(f'<path d="{geographic_path(project,points,True)}" fill="#b4d0cc" stroke="#7faaa9" stroke-width=".6"><title>{escape(name)}：早明湖泊示意，非今日湖界</title></path>')
    for name,width,points in water['rivers']:
        color = '#ac9568' if name.startswith('黄河') else '#80aeb2'
        out.append(f'<path d="{geographic_path(project,points)}" stroke="{color}" stroke-width="{width}"><title>{escape(name)}</title></path>')
    for name,points in water['canals']:
        d = geographic_path(project,points)
        out.append(f'<path d="{d}" stroke="#e8f1dd" stroke-width="4.5"/><path d="{d}" stroke="#4c9097" stroke-width="2.3"><title>{escape(name)}：明初漕路走廊，非精测河线</title></path>')
    name,points = water['lastLeg']
    out.append(f'<path d="{geographic_path(project,points)}" stroke="#4c9097" stroke-width="1.6" stroke-dasharray="3 3"><title>{escape(name)}</title></path>')
    for name,points in water.get('roads',()):
        out.append(f'<path d="{geographic_path(project,points)}" stroke="#8a6f4d" stroke-width="1.6" stroke-dasharray="5 4"><title>{escape(name)}</title></path>')
    out.append('</g>')
    # Regional labels sit on the landscape, while city labels remain above routes.
    for x,y,label,size,fill in ((163,255,'太 行 山',22,'#697757'),(263,74,'燕 山',20,'#647052'),
            (584,449,'泰 山',18,'#6f7858'),(668,534,'沂 蒙 山',18,'#707d58'),
            (247,309,'华 北 平 原',20,'#8a8a63'),(239,792,'江 淮 平 原',19,'#8b8e6a'),
            (764,278,'渤 海',27,'#638c95'),(888,578,'黄 海',27,'#638c95'),
            (178,614,'黄河分流 → 泗淮',13,'#987d4f'),(191,635,'明初多支南徙 · 非今日北流',10,'#987d4f'),
            (502,803,'淮 水',14,'#4c8b94'),(552,889,'长 江',16,'#4c8b94'),
            (326,502,'会通河',12,'#4c8b94'),(385,310,'卫河漕路',12,'#4c8b94'),
            (513,226,'白河漕路',12,'#4c8b94'),(529,666,'泗水旧漕道',12,'#4c8b94'),
            (728,804,'湖漕',12,'#4c8b94')):
        text(out,x,y,label,size,fill,letter_spacing='1')
    cities(out)
    out.append('</g>')
    out.append('<rect x="18" y="38" width="948" height="900" fill="none" stroke="#897d62" stroke-width=".8"/>')
    # Small editorial plates leave the entire regional terrain visible around them.
    out.append('<g id="map-furniture">')
    out.append('<rect x="36" y="56" width="217" height="106" rx="3" fill="#f4efdf" fill-opacity=".91" stroke="#c6b998"/>')
    text(out,53,82,'两 京 山 河',27,'#514a37',font_weight='700')
    text(out,54,108,'南京 → 北京 · 洪熙元年',13)
    text(out,54,129,'公元 1425 年｜明初漕路底图',10)
    text(out,54,147,'现代地势立体化 · 古今分层阅读',10,'#7b7966')
    out.append('<path d="M925 92V58m0 0-6 13 6-3 6 3Z" fill="#56665e" stroke="#56665e" stroke-width="1"/>')
    text(out,925,51,'北 N',11,'#56665e','middle')
    out.append('<g transform="translate(-716 -18)">')
    out.append('<rect x="752" y="668" width="193" height="212" rx="4" fill="#f3efdd" fill-opacity=".92" stroke="#bbc6ae"/>')
    text(out,768,692,'读图 · 古今有别',14,font_weight='600')
    out.append('<use href="#ming-city" transform="translate(782 718) scale(.7)"/>')
    text(out,806,720,'明式城池 · 古地名',10)
    out.append('<circle cx="782" cy="738" r="3" fill="#f6f1de" stroke="#397e87" stroke-width="1.3"/>')
    text(out,806,742,'青圈／今字 · 今日定位',10)
    out.append('<path d="M770 758H794" stroke="#4c9097" stroke-width="2.5"/>')
    text(out,806,762,'明初河漕走廊',10)
    out.append('<path d="M770 778H794" stroke="#4c9097" stroke-width="1.6" stroke-dasharray="3 3"/>')
    text(out,806,782,'通惠河故线 · 可需陆转',9.5)
    out.append('<path d="M770 798H794" stroke="#8a6f4d" stroke-width="1.6" stroke-dasharray="5 4"/>')
    text(out,806,802,'官道示意 · 济南—德州',10)
    text(out,768,820,'岸线、河道均概化；山高夸张。',10)
    text(out,768,836,'DEM三角面 · 地台有厚度。',10)
    out.append('<path d="M770 852h57v5h-57Z" fill="#657363"/><path d="M827 852h57v5h-57Z" fill="#f7f1dd" stroke="#657363" stroke-width=".7"/>')
    text(out,770,868,'0',8)
    text(out,884,868,'约100 km（35°N）',8,anchor='end')
    out.append('</g>')
    text(out,31,990,'地势：Mapzen / USGS / NOAA · 陆形：Natural Earth（公有领域） · 史源与加工说明见 geography.md',9,'#7f785f')
    out.append('</g></svg>')
    (ROOT / 'terrain.svg').write_text('\n'.join(out)+'\n', encoding='utf-8')
    print('Generated liangjing/terrain.svg from local DEM, shoreline and historical waterways')


if __name__ == '__main__':
    build()
