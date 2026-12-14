# 玄奘西行 · 三维往返行程图

从长安西行、经中亚至印度游学、再经帕米尔与于阗东归的动态地图。以《大唐大慈恩寺三藏法师传》（T2053）定事件次序、《大唐西域记》（T2087）核古名方位，按关键事件而非虚构逐日历法推进；现代三维地势底图上叠加唐人地名图标与行程线。

## 文件清单

| 文件 | 说明 |
|---|---|
| `index.html` | 自包含动画播放器（双击离线打开） |
| `route.svg` / `route.png` | 全程正图：古地层 + 三阶段行程线 + 图例索引 |
| `terrain.svg` / `terrain.png` | 纯现代参照三维底图（无古地名、无行程线） |
| `itinerary.md` | 逐卡考据：时间依据、短引、卷次链接、不确定性 |
| `geography.md` | 地图依据：投影、数据版本与归属、垂直压缩 |
| `events.json` | 手编行程事件（路线唯一来源，28 节点） |
| `geography/places.json` | 古今地点档案：古名、精度、定位依据、GeoNames 现代点 |
| `geography/heights.bin.gz` 等 | ETOPO1 高程、Natural Earth 陆形水系、GeoNames 城市点 |
| `fetch_terrain.py` | 资料刷新（需网络，校验后落盘） |
| `relief.py` | 底图薄驱动（离线） |
| `build.py` | 由 events.json + places.json 生成 journey.json、route.svg、index.html |
| `player.html.in` | 播放器皮肤模板 |

## 打开

直接双击 `index.html`（或 `route.svg`、`terrain.svg`）。全部资源内嵌，离线可用；逐卡出处与说明见页面卡片及 `itinerary.md`。

## 离线重建

```bash
python xuanzang/relief.py    # terrain.svg
python xuanzang/build.py     # journey.json / route.svg / index.html
python .agents/skills/svg-sketch-map/scripts/render_map.py xuanzang/route.svg
python .agents/skills/svg-sketch-map/scripts/render_map.py xuanzang/terrain.svg
```

首次刷新资料（需网络）：

```bash
python xuanzang/fetch_terrain.py
```

## 时间与证据口径

- 出发「629 年 · 贞观三年」（传卷一八月与卷五上表四月并列）；645 年贞观十九年正月（唐历）入长安。
- 卡片时间行区分文献年月（W01/E07，标「文献」）与学界编年推定（其余，标「约／推定」，据台大玄奘年表／《佛教史年表》，全部标「约」，出发年另有 627 说）。
- 动画 1× 每节点 4 秒，只表示阅读进度，不按实际年数播放；里程为锚点间示意距离，非史载里程。
- 实线＝文献可确认的行进次序；虚线＝推测走廊（跨山、越漠，依据见卡片）。亲至、遣人与传闻分层标注，僧伽罗、波斯等不入足迹。
