---
name: svg-journey-player
description: 把行程 JSON、底图 SVG 与 HTML 模板合成为一个自包含的行程动画播放器单文件页面，并附浏览器验收脚本。
---

# SVG 行程动画播放器（journey.json → 单文件 index.html）

## 使用范围

为地图项目构建带逐日行程动画的交互页面（`index.html`）时使用。纯离线产物：底图 SVG、行程数据与播放器脚本全部内嵌，双击即可打开。项目只需提供 `journey.json`、底图、项目皮肤模板和一个投影模块；播放逻辑与构建器由本技能提供。

## journey.json schema

按日有序的数组，每项：

```json
{"day": 1, "date": "…", "place": "…", "note": "…", "evidence": "…",
 "distance": "约 …", "inferred": false, "points": [[119.43, 32.40], …]}
```

- `points` 为 `[经度, 纬度]` 锚点折线；`inferred: true` 的日子画虚线（`journey-spec`）。
- 空 `points` 留白不插值——绝不跨证据缺口插值；单点复制成零长路径。
- `day` 必须是从 1 开始的连续递增整数。
- `distance` 以"约"开头（验收脚本断言）。

## 投影模块约定

`--project` 指向一个 Python 模块文件，暴露无副作用的 `project(lon, lat) -> (x, y)`：与底图共用同一基准面（例如 `svg-relief-terrain` 的 `make_project(...)` 产物），坐标不取整。构建器按文件路径 importlib 加载，导入时不得有副作用。

## 模板 DOM id 协议

模板保留 `@@MAP@@`/`@@DATA@@`/`@@PLAYER@@` 三个占位符，并包含以下 DOM id（播放器脚本按 id 取元素，缺一不可）：

- 地图：`map-scroll`、`zoom`、`traveller`（游标，由构建器注入）、`travel-<i>`/`reveal-<i>`（逐日轨迹，由构建器注入，锚点 `<!-- journey-lines -->` 必须存在于底图 SVG）；
- 数据：`<script type="application/json" id="journey-data">`；
- 信息卡：`date`、`day-no`、`place`、`note`、`distance`、`evidence`、`status`；
- 控件：`seek`（range，模板须在 `@@DATA@@` 后把 `max` 设为天数）、`play`、`back`、`prev`、`slower`、`faster`、`rate`、`days`（逐日按钮容器，由脚本填充）。

两条构建协议 CSS 缺一不可：

```css
.journey-reveal{fill:none;stroke:#fff;stroke-width:7;stroke-linecap:round;stroke-linejoin:round}
.journey-ink.journey-spec{stroke-dasharray:7 5}
```

参考实现见 `scripts/player.template.html`（中性样式，可直接用作新项目起点；项目皮肤模板如 `liangjing/player.html.in` 自定页头、图例与文案）。

## 悬停浮窗与纪年徽记

播放器脚本自动启用地图悬停浮窗：底图内**全部** `<title>` 元素（含 svg 根标题）都会被采纳后移除，以消灭浏览器原生延迟提示——非根标题转为父元素的 `data-tip`，svg 根标题转为 svg 的 `aria-label`（并从 `aria-labelledby` 中剔除其 id）。鼠标/触摸悬停时显示 `#map-tip` 气泡；事件委托覆盖 `<use>`、`<g>` 与 `<path>`。皮肤模板需含 `.map-tip` CSS（参考 `scripts/player.template.html`）。journey 条目另有可选字段 `date_kind`（`"recorded"`＝文献年月、`"inferred"`＝学界推定）与 `date_rel`（相对时间原文），date 元素据此显示「文献／推定」徽记并把 `date_rel` 放进 title；字段缺失时行为与旧版一致。
多模态截图验收可用 `scripts/vlm-check.py`（`-p PROMPT | --prompt-file FILE` + 若干 PNG，模型输出 JSON，取全部布尔值判定，全真退出 0）。

## 构建

```bash
python3 .agents/skills/svg-journey-player/scripts/build_journey.py \
  <project>/journey.json <project>/terrain.svg <project>/player.html.in \
  -o <project>/index.html --project <project>/relief.py --marker-label 朱
```

`--marker-label` 为游标印章字（默认"行"）。`<` 一律转义为 `\u003c`；底图先经 XML 解析校验。

## 验收

用浏览器工具载入成品 `index.html`，执行本技能的 `check-journey.js`，返回的 `passed` 列表须包含全部断言：逐日卡片定位、推测日虚线/有据日实线、里程文案、游标移动、暂停冻结、实测 0.25× 与 8× 速率、变速边界、上一日、倒放边界、正放终点、重播、时间轴回拖、地图缩放。全部通过才交付；断言失败时先修模板/构建器补齐协议，不得放宽断言。

大图模式焦点跟踪另做 VLM 截图验收：浏览器工具执行 `scripts/capture-focus.js` 截取放大后第 1 日与最远日两张 `#map-scroll` 截图，再 `VLM_API_KEY=<key> python3 scripts/vlm-verify.py <before.png> <after.png>` 判定视角平移与游标居中（`panned`/`marker_visible`/`marker_centered` 全真退出 0）。
