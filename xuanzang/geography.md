# 地图依据（xuanzang）

## 投影与地台

- 基准面：`project = make_project(60, 52, 19, 22)`（经度 60°E、纬度 52°N 为 SVG 原点，每度 19×22 px，北向上）。`relief.py` 导入无副作用；行程播放器与正图共用同一基准面。
- 地台（引擎标准画布 1000×1000，`LEFT/TOP/RIGHT/BOTTOM = 18/38/966/938`）：西起约 61°E、东至约 110.8°E，北至约 50.3°N、南至约 9.4°N，覆盖河西、河中（Transoxania）、帕米尔、印度半岛大部与长安。
- **垂直压缩**：渲染器读的是 `0.25 × DEM` 的视图（`ScaledElevation`），压低跨大陆高峰的视觉位移；`geography/heights.bin.gz` 内保存**原始米值**，未改动。

## 高程数据

- 来源：NOAA ETOPO1（Ice Surface，1 角分）grid-registered，经 [CoastWatch ERDDAP `etopo180`](https://coastwatch.pfeg.noaa.gov/erddap/griddap/etopo180.html) 取 `altitude[(9):6:(53)][(59):6:(112)]` 的 `.csv` 子集（纬 9–53°N、经 59–112°E，步长 0.1°）。AOML 镜像不是本数据集的通用替代。
- 处理：双线性重采样到 SVG 原点 0、间距 3，324 列 × 315 行（最大 x=969、y=942，含引擎边缘插值余量）；解压后 `8 + 2×324×315 = 204128` 字节，小端 `<HHhh` 头（列、行、共用原点 0、步长 3）+ 行优先 int16 米值；gzip `mtime=0`。
- 校验：坐标轴与缺测（FillValue 32767）检查；帕米尔采样点（4417 m）显著高于恒河平原（82 m）。

## 陆形与水系

- 来源：[Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) **v5.1.2**（公有领域），1:50m：
  - `ne_50m_land.geojson` → `geography/coast.json`：裁取经 58–119°E、纬 8–54°N，保留各陆块外环（含海南岛等岛屿多环；东界 119°E 覆盖河朔与渤海湾西缘）。
  - `ne_50m_rivers_lake_centerlines.geojson` → `geography/waterways.json` 的 `rivers`：只选黄河、长江、印度河、恒河、亚穆纳河、阿姆河、锡尔河、雅鲁藏布—布拉马普特拉河、澜沧江—湄公河、怒江—萨尔温江、伊洛瓦底江，按 Modern Natural Earth 命名字段匹配，出图段落自动拆开；渭河、岷江、湄南河、红河、珠江（西江）、东江、北江 50m 未收录，另按 1:10m `name/name_en` **精确匹配**补入（`TENM_SPECS`，红河避开同名异河的「Hongshui/红水河」）。
  - `ne_50m_lakes.geojson` → `lakes`：伊塞克湖（清池）。
  - `ne_10m_rivers_lake_centerlines.geojson` + `ne_10m_lakes.geojson` → `geography/western-waterways.json`（**1:1000 万西域选编**）：河按 `dissolve` 精确匹配（id+featurecla，如 `349River`）且只取 `featurecla=River`（不含 Lake Centerline、运河），湖按 `ne_id`（博斯腾湖 1159113927）。选编 11 河：塔里木河、叶尔羌河（塔里木水系）；阿克苏河、托什干河（阿克苏水系）；玉龙喀什河（和田水系，不改名和田河干流）；孔雀河（开都—孔雀水系，缺失的开都河不从博斯腾湖逆向补画）；车尔臣河（独列内流河）；伊犁河、巩乃斯河（伊犁水系）；泽拉夫善河（独列）；帕米尔河（喷赤河／阿姆河水系）。**水系归属为人工核对**（[克州水文](https://www.xjkz.gov.cn/xjkz/c124077/202601/fec70286ae864231a66674df10898ba2.shtml)、[塔里木河流域管理局](https://www.tahe.gov.cn/)），与线形采集分开注明；每条原始子线独立保存，穿越采集框的线按相邻点对与矩形求交分段，不跨空档接线。源数据[不完备](https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-rivers-lake-centerlines/)，缺漏不表示河流干涸或流域界线，不新增流域面，不能据此把线段续至另一河或罗布泊。

## 景观参照（现代）

- `geography/landscapes.json`：水草地代表地的排字锚点，图上用重复引用的 SVG 图符（草簇＋短水纹＝水草地）做局地示意，不圈边界、不铺面，不是唐代植被面。
  - 巴音布鲁克水草地：[UNESCO 1414-003](https://whc.unesco.org/en/list/1414/maps/) 区域代表点 84°09′50″E、42°47′53″N。
- `geography/deserts.json`：现代沙漠／戈壁**示意范围**（塔克拉玛干沙漠、莫贺延碛〔哈顺戈壁〕、噶顺戈壁、库姆塔格沙漠）。轮廓为手绘约位、非实测边界，图上半透明点纹铺面并标注名称；悬停浮窗注明口径。莫贺延碛即《传》卷一「四夜五日无一渧沾喉」的流沙走廊所在；范围取现代通行界说，不作唐代地貌复原。
  - 塔克拉玛干沙漠：[Britannica「Taklimakan Desert」](https://www.britannica.com/place/Taklimakan-Desert) 塔里木盆地中部流沙海，范围示意。
  - 噶顺戈壁：[Britannica「Gobi」](https://www.britannica.com/place/Gobi) 地理与地貌说明中哈密以东、北山以北的区域（约位；原 landscapes.json 排字点已并入此面）。
  - 莫贺延碛（哈顺戈壁）、库姆塔格沙漠：瓜州—伊吾之间、罗布泊以东的通行范围示意（约位）。

## 历史景观注（route.svg 与播放器）

- 「千泉 · 泉草（约位）」与「焉耆 · 灌溉绿洲」为《[大唐西域记卷一](https://deerpark.app/cbeta/T2087/1)》文献约位注记（千泉「泉池千所」、阿耆尼「引水为田」），用原编号旁引线叠加在古址上，不是新增停靠点，也不是可用补水点。

## 现代城市定位点

- 来源：[GeoNames cities5000](https://download.geonames.org/export/dump/)，CC BY 4.0，快照 2026-12-11（`cities.json` 逐条记录 geonames_id、经纬度）。
- 18 城：西安、兰州、武威、敦煌、哈密、吐鲁番、库车、喀什、和田、比什凯克、塔什干、撒马尔罕、巴米扬、白沙瓦、斯利那加、瓦拉纳西、巴特那、金奈。按国家与 GeoNames ID 消歧（库车主记录名为 Xincheng、和田市城区记录为 1281019，见 places.json 注）。
- 今城市中心**不**自动充当古址坐标：古地坐标见 `geography/places.json`，每条含定位依据 URL 与精度（遗址／区域约位／未定位）。

## 重建

```bash
python xuanzang/fetch_terrain.py                     # 全量刷新（需网络）
python xuanzang/fetch_terrain.py --western-waterways # 单独刷新西域 1:10m 水系
python xuanzang/relief.py          # 离线：terrain.svg
python xuanzang/build.py           # 离线：journey.json、route.svg、index.html
```

资料下载完成并校验后一次性替换 `geography/` 本地输入；日常生成只读本地文件，网络失败不会覆盖可用输入。
