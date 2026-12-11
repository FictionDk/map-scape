# 两京十五日 · 运河行纪

马伯庸小说《两京十五日》的交互式文学地理示例：全幅三维地形底图（南京—北京，洪熙元年 1425）＋朱瞻基十五日行程动画。纯离线，无运行时网络依赖。

## 打开方式

- **`index.html`** — 成品。双击即可在浏览器打开（无需服务器）。
- **`terrain.svg` / `terrain.png`** — 独立底图，可单独阅读或导出。
- **`itinerary.md`** — 逐日行程考据（时间、地点、里程、证据等级、推测依据）。
- **`geography.md`** — 地理口径：古今区分、投影公式、数据来源与归属。

## 文件清单

| 文件 | 说明 |
| --- | --- |
| `index.html` | 成品：内嵌地形 SVG、15 日行程数据与播放器脚本的单文件页面。由 `build.py` 生成，勿手改。 |
| `player.html.in` | 页面模板。`@@MAP@@`/`@@DATA@@`/`@@PLAYER@@` 三个占位符由构建器替换。 |
| `build.py` | 构建入口（薄包装）：调用技能 `svg-journey-player` 的 `build_journey.py`，用 `relief.project()` 把 `journey.json` 经纬度投影为 SVG 坐标，生成逐日轨迹（有据日实线、推测日虚线 `journey-spec`）、游标 `#traveller`，嵌入模板产出 `index.html`。 |
| `journey.json` | 15 日行程数据。每项 `{day,date,place,note,evidence,distance,inferred,points}`；`points` 为 `[经度,纬度]` 锚点，`inferred:true` 的日子以虚线绘制推测段，`distance` 为图上折线里程估算。 |
| `itinerary.md` | 逐日考据文档：农历日期、行程事件、里程估算（明里换算 1 里≈0.58 km）、章节出处链接、推测依据、四人分线、坐标误差表。 |
| `terrain.svg` | 三维底图：本地 DEM 采样为三角面网格，顶点按高程斜向投影（`x′=x−0.012h, y′=y−0.030h`），含地台侧壁、明初漕路走廊、大清河（济水故道）、济南—德州官道、明式城池图符与现代城市定位。由 `relief.py` 生成。 |
| `geography.md` | 地理口径与归属：1425 年时间截面、古今岸线概化、黄河不画今日北流、高程夸张说明、数据源（Mapzen/USGS/NOAA、Natural Earth、明史·河渠等）。 |
| `terrain.png` | 底图 PNG 导出（1000×1000），由技能脚本 `render_map.py` 从 `terrain.svg` 截图。 |
| `relief.py` | 底图驱动（薄包装）：定义基准面 `project(lon,lat)`＝`make_project(112.6,40.9,104,103)`（无副作用，`build.py` 复用）、`CITIES` 城池标注与 1425 岸线概化，调引擎 `relief_engine` 输出 `terrain.svg`；通用三维地形引擎在 `.agents/skills/svg-relief-terrain/`。 |
| `fetch_terrain.py` | 可选：重新下载原始数据（Natural Earth 陆形、Mapzen 高程瓦片）重建 `geography/`。日常构建不需要网络。 |
| `geography/` | 本地源数据：`heights.bin.gz`（gzip 二进制 DEM，339×362，小端 `<HHhh` 头）、`coast.json`（Natural Earth 陆形裁切）、`waterways.json`（历史水道/运河/官道/湖泊折线及来源）。 |

## 重建

通用能力在三份技能里（`.agents/skills/`）：`svg-sketch-map`（手绘淡彩 SVG 地图 + PNG 导出）、`svg-relief-terrain`（DEM→三维地形 SVG 引擎）、`svg-journey-player`（行程数据→动画播放器页面）。本项目目录只留资料、薄驱动与模板。

Python 环境由仓库根的 pyenv 虚拟环境提供：`.python-version` 已固定为 `map-scape`（3.13.14，只用标准库，零依赖）。进入仓库目录自动切换；首次使用需准备一次：

```bash
pyenv install 3.13.14              # 已装解释器可跳过
pyenv virtualenv 3.13.14 map-scape # 已建环境可跳过
python -V                          # 在仓库根执行，应输出 Python 3.13.14
```

```bash
python3 liangjing/relief.py   # geography/ → terrain.svg（薄驱动调 svg-relief-terrain 引擎）
python3 liangjing/build.py    # terrain.svg + journey.json → index.html（调 svg-journey-player 构建器）
python3 .agents/skills/svg-sketch-map/scripts/render_map.py liangjing/terrain.svg  # 可选：terrain.png
```

验收：用浏览器工具载入 `liangjing/index.html` 执行 `.agents/skills/svg-journey-player/scripts/check-journey.js`，`passed` 列表须含全部断言（逐日卡片、推测虚线、暂停冻结、实测 0.25×/8× 速率、倒放边界、重播、时间轴回拖、缩放）；`render_map.py` 截 PNG 目检侧壁闭合、明暗一致、无缺字。

## 数据口径（详见 itinerary.md / geography.md）

- 复述**小说**，不作历史行程证明；第 2、5、6、8、10、13、14 日含推测段，动图中红色虚线标示。
- 里程为锚点折线直线和（下限），未逐弯复原河道。
- 黄河按明初南流入泗淮绘制，不画 1855 年后的北流河道；地形为现代高程骨架。
