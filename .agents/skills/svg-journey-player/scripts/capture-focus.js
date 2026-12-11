// 焦点跟踪截图验收：放大 → 第 1 日稳定 → 截图 a → 跳远日稳定 → 截图 b。
// 由浏览器工具执行：async ({page}) => { … }；返回 {a, b, farDay, fallbackFar, centered, scrolled, scroll}。
// 说明：放大 155% 时边缘与地图上缘的城池滚不到视口正中（相机按死区语义停在界内），
// 截图前把游标滚到尽量居中（等价相机收敛目标）；b 图所选远日为"游标可居中（残差 ≤ 视口 10%）的日子中离第 1 日最远者"。
async ({page}) => {
  const click = selector => page.click(selector);
  const parts = new URL(page.url()).pathname.split('/').filter(Boolean);
  const project = decodeURIComponent(parts[parts.length - 2] || parts[parts.length - 1] || 'map');
  const scrolls = () => page.$eval('#map-scroll', n => `${n.scrollLeft},${n.scrollTop}`);
  // 视角稳定：滚动位置连续 5 轮（每轮 100ms）不变 —— 缓动入死区后自停，或被滚动边界截停
  const settled = async () => {
    let stable = 0, last = await scrolls();
    for (let i = 0; i < 100 && stable < 5; i++) {
      await new Promise(resolve => setTimeout(resolve, 100));
      const now = await scrolls();
      stable = now === last ? stable + 1 : 0;
      last = now;
    }
    if (stable < 5) throw new Error('Zoomed view did not settle');
  };
  // 把游标滚向视口正中（浏览器自动截停在滚动边界内），返回居中后残差
  const center = () => page.$eval('#map-scroll', node => {
    const b = document.getElementById('traveller').getBoundingClientRect();
    const r = node.getBoundingClientRect();
    node.scrollLeft += b.left + b.width / 2 - (r.left + r.width / 2);
    node.scrollTop += b.top + b.height / 2 - (r.top + r.height / 2);
    const b2 = document.getElementById('traveller').getBoundingClientRect();
    return {dx: Math.round(b2.left + b2.width / 2 - (r.left + r.width / 2)),
            dy: Math.round(b2.top + b2.height / 2 - (r.top + r.height / 2))};
  });
  const shot = async name => {
    const clip = await page.$eval('#map-scroll', node => {
      const r = node.getBoundingClientRect();
      return {x: r.x, y: r.y, width: r.width, height: r.height};
    });
    const path = `/tmp/${project}-focus-${name}.png`;
    await page.screenshot({path, clip});
    return path;
  };
  // b 图远日：居中残差 ≤ 视口 10% 的日子里，离第 1 日起点最远者；都不满足时退回真最远日
  const farPick = await page.evaluate(() => {
    const svg = document.querySelector('#map-scroll svg');
    const s = document.getElementById('map-scroll');
    const r = s.getBoundingClientRect();
    const ctm = svg.getScreenCTM();
    const count = JSON.parse(document.getElementById('journey-data').textContent).length;
    const maxX = s.scrollWidth - s.clientWidth, maxY = s.scrollHeight - s.clientHeight;
    const start = document.getElementById('travel-0').getPointAtLength(0);
    const sx = start.x * ctm.a + start.y * ctm.c + ctm.e, sy = start.x * ctm.b + start.y * ctm.d + ctm.f;
    let best = 0, bestD = -1, fallback = 0, fallbackD = -1;
    for (let i = 0; i < count; i++) {
      const p = document.getElementById(`travel-${i}`);
      if (!p) continue;
      const q = p.getPointAtLength(0);
      const x = q.x * ctm.a + q.y * ctm.c + ctm.e, y = q.x * ctm.b + q.y * ctm.d + ctm.f;
      const needX = x - r.left - r.width / 2 + s.scrollLeft, needY = y - r.top - r.height / 2 + s.scrollTop;
      const resX = Math.max(0, -needX, needX - maxX), resY = Math.max(0, -needY, needY - maxY);
      const d = Math.hypot(x - sx, y - sy);
      if (d > fallbackD) { fallbackD = d; fallback = i + 1; }
      if (resX <= r.width * 0.1 && resY <= r.height * 0.1 && d > bestD) { bestD = d; best = i + 1; }
    }
    return {day: best || fallback, fallback: best === 0};
  });
  const centered = {};
  await click('#zoom');
  await click('#days button:nth-child(1)');
  await settled();
  centered.a = await center();
  const before = await scrolls();
  const a = await shot('a');
  await click(`#days button:nth-child(${farPick.day})`);
  await settled();
  centered.b = await center();
  const after = await scrolls();
  const b = await shot('b');
  await click('#zoom');
  return {a, b, farDay: farPick.day, fallbackFar: farPick.fallback, centered, scrolled: before !== after, scroll: {before, after}};
}
