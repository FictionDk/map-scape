# AGENTS.md

## 项目概述

本仓库是地图项目集合。每个项目目录（如 `liangjing/`）自包含：全部资料（考据文档、`geography/` 源数据）、薄驱动代码（只含项目基准面、配色、标注与编排）和生成输出（`terrain.svg`、`index.html` 等）。与具体项目无关的通用能力一律放 `.agents/skills/`，项目驱动通过 `sys.path.insert` 导入技能脚本，项目内不留技能代码副本。

## 技能清单

| 技能 | 路径 | 用途 | 入口 |
| --- | --- | --- | --- |
| `svg-sketch-map` | `.agents/skills/svg-sketch-map/` | 手绘淡彩风格 SVG 地图的绘制与优化，并用 Chrome/Chromium 导出经检查的 PNG | `python3 .agents/skills/svg-sketch-map/scripts/render_map.py <map>.svg [--output x.png]` |
| `svg-relief-terrain` | `.agents/skills/svg-relief-terrain/` | gzip 二进制 DEM → 斜投影三维地形 SVG 引擎（地台侧壁、三角面网格、法线光照配色） | 驱动内 `from relief_engine import …`；引擎 `scripts/relief_engine.py` |
| `svg-journey-player` | `.agents/skills/svg-journey-player/` | 行程数据 + 底图 + 模板 → 自包含动画播放器单文件页面，附浏览器验收脚本 | `python3 .agents/skills/svg-journey-player/scripts/build_journey.py …`；验收 `scripts/check-journey.js` |

各技能的输入格式、协议与验收清单见其 `SKILL.md`。

## Python 环境（pyenv）

本仓库用 pyenv 固定 Python 环境：根目录 `.python-version` 已写 `map-scape`，进入仓库目录即自动切换（虚拟环境实体在 `~/.pyenv/versions/map-scape`，不占仓库目录）。技能脚本只用标准库，环境零依赖，不需要 `requirements.txt`。

首次克隆后的准备（pyenv 与 pyenv-virtualenv 已装时）：

```bash
pyenv install 3.13.14              # 已装解释器可跳过
pyenv virtualenv 3.13.14 map-scape # 已建环境可跳过
cd <仓库根> && python -V            # 校验输出 Python 3.13.14
```

校验失败时检查 `pyenv version` 是否显示 `map-scape (set by …/.python-version)`；不要用系统 Python 或 pip 全局安装代替。

## 如何用技能构建动态地图（含三维地形）

以 `liangjing/` 为实例，按序管线：

1. **准备资料**（进项目目录）：
   - `geography/` 三件套：`heights.bin.gz`（gzip 二进制 DEM，小端 `<HHhh` 头 + 按行有符号 16 位米值）、`coast.json`（陆形折线）、`waterways.json`（水道/运河/官道折线）；
   - `journey.json`（逐日行程，schema 见 `svg-journey-player/SKILL.md`）；
   - 考据文档（如 `itinerary.md`、`geography.md`）与项目皮肤模板 `player.html.in`。
2. **写薄驱动生成底图** `terrain.svg`：项目驱动（如 `liangjing/relief.py`）`sys.path.insert` 技能脚本目录后 `from relief_engine import …`，用 `make_project(origin_lon, origin_lat, sx, sy)` 定义基准面，做岸线概化、水道渲染、城池标注与图层编排：

   ```bash
   python3 liangjing/relief.py   # → liangjing/terrain.svg
   ```

   基准面必须与行程投影一致：行程播放器复用同一个 `project`。
3. **导出 PNG**（`svg-sketch-map`）：

   ```bash
   python3 .agents/skills/svg-sketch-map/scripts/render_map.py liangjing/terrain.svg
   ```

4. **合成播放器页面**（`svg-journey-player`）：底图 + 行程 + 模板 → `index.html`；`--project` 指向暴露无副作用 `project(lon, lat)` 的驱动模块，保证与底图共用基准面：

   ```bash
   python3 .agents/skills/svg-journey-player/scripts/build_journey.py \
     liangjing/journey.json liangjing/terrain.svg liangjing/player.html.in \
     -o liangjing/index.html --project liangjing/relief.py --marker-label 朱
   ```

5. **浏览器验收**：载入成品页执行 `check-journey.js`，`passed` 列表含全部断言（逐日卡片、推测虚线、暂停冻结、实测 0.25×/8× 速率、倒放边界、重播、缩放）才交付。
6. **目检成品**：`render_map.py` 的 PNG 检查侧壁闭合、明暗方向一致、无缺字；打开 `index.html` 走一遍播放/缩放。

## 新项目清单

1. 建项目目录（平铺，不分子目录，`geography/` 除外）；
2. 备齐资料：DEM/陆形/水道三件套进 `geography/`，行程锚点进 `journey.json`，考据文档；
3. 写薄驱动：`make_project` 基准面 + 岸线概化 + 图层编排，调 `svg-relief-terrain` 出 `terrain.svg`；
4. 写（或复制技能中性模板 `player.template.html` 定制）`player.html.in`：保留 `@@MAP@@/@@DATA@@/@@PLAYER@@` 占位符、DOM id 协议与 `.journey-reveal`/`.journey-spec` 两条 CSS；
5. 按上面管线第 3–4 步生成 `terrain.png` 与 `index.html`；
6. `browser` 跑 `check-journey.js` + PNG 目检，全部通过后交付；README 记文件清单与重建命令。
