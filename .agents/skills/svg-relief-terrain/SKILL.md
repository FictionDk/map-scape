---
name: svg-relief-terrain
description: 把 gzip 二进制 DEM 渲染为带斜投影、地台侧壁与三角面网格的三维地形 SVG 底图引擎；项目驱动提供基准面投影、岸线概化与图层编排。
---

# SVG 三维地形引擎（DEM → 斜投影地形 SVG）

## 使用范围

为地图项目生成或重建三维地形底图（`terrain.svg`）时使用。引擎 `relief_engine.py` 只提供通用件，不读写任何项目数据文件；每个项目在自己的目录里写一个薄驱动（如 `liangjing/relief.py`），提供资料路径、配色与编排。

## 输入格式

DEM 为 gzip 压缩的二进制文件，解压后小端：

- 头部 `<HHhh`：列数、行数、原点 x/y（SVG 坐标）、采样间距；
- 其余为按行排列的有符号 16 位高程值（米）。

用 `Elevation(data)` 接收解压后的字节，或 `Elevation.from_file(path)` 直接读 gzip 文件。`dem.at(x, y)` 返回双线性插值高程（≥0）。

## 基准面与斜投影

- 基准面由驱动定义：`project = make_project(origin_lon, origin_lat, sx, sy)`，返回无副作用的 `project(lon, lat) -> (x, y)`，坐标不取整。行程播放器等下游必须复用同一个 `project`。
- 地形顶点另有垂直向斜投影：`raised(x, y, height)` → `(x − 0.012h, y − 0.030h)`（`VERTICAL_X, VERTICAL_Y`）。基准面坐标无此位移。

## 标准图层顺序

从底到顶（参考任一成熟驱动的 `build()` append 顺序）：

1. `sidewalls(out, dem, ring)` — 地台侧壁（南、东两边，落到 `BASE_DEPTH` 基准）；
2. 海面渐变与海纹（`<rect>` 引用 `<defs>` 中的渐变/pattern）；
3. 岸外浅水带 + 不透明陆地（`<use href="#land-outline">`，陆形路径放 `<defs>` 只留 `id`、`d`）；
4. `mesh(out, dem, ring)` — 三角面网格（`clip-path="url(#land-clip)"`，明暗由 `face_color` 法线光照决定）；
5. 岸线描边、经纬网、水系（湖泊/河流/运河/官道用 `geographic_path(project, points, closed)`）；
6. 区域标注与城池（`text(out, x, y, label, size, fill, anchor, **attrs)`，属性下划线自动转连字符）。

`geographic_path` 的第一个参数是驱动的 `project` 函数。

## 驱动编写约定

- 驱动导入方式：`sys.path.insert(0, <repo>/.agents/skills/svg-relief-terrain/scripts)` 后 `from relief_engine import ...`。
- 驱动负责：读 `geography/` 下的 DEM 与水道资料；岸线概化（历史岸线可对 `coast.json` 做示意化简化，概化段须在文档中声明）；`CITIES` 等项目标注；`build()` 编排图层并把结果写入项目目录。
- 画布常量 `LEFT/TOP/RIGHT/BOTTOM = 18, 38, 966, 938` 与 `MESH_STEP = 6` 属于引擎标准 1000×1000 画布；其他画布尺寸需在引擎内另行约定，不要在驱动里绕过。

## 验收

1. `python3 <project>/relief.py` 生成 `terrain.svg`，先用 `xml.etree.ElementTree.fromstring` 确认可解析。
2. 用 `svg-sketch-map` 技能的 `render_map.py` 截 PNG：

```bash
python3 .agents/skills/svg-sketch-map/scripts/render_map.py <project>/terrain.svg --output /tmp/terrain-check.png
```

3. 打开 PNG 目检：地台侧壁闭合无缺口；三角面明暗方向一致（受光面朝向一致）；网格不穿海（陆外无三角面）；文字无缺字。
4. 引擎代码改动时，与改动前的 `terrain.svg` 逐字节 diff，必须为零差异；若出现非语义差异，以 `ET.fromstring` 解析等价 + 逐元素比对代替，并如实报告原因。
