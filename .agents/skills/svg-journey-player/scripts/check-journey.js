async ({page}) => {
  const {default: assert} = await import('node:assert/strict');
  const text = selector => page.$eval(selector, node => node.textContent);
  const value = () => page.$eval('#seek', node => Number(node.value));
  const click = selector => page.click(selector);
  const frames = () => page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(resolve)))));
  const journey = JSON.parse(await page.$eval('#journey-data', node => node.textContent));
  const days = journey.length;
  const firstPath = predicate => journey.findIndex(item => predicate(item) && item.points.length);
  assert.equal(await page.$$eval('#days button', nodes => nodes.length), days);
  for (let day = 1; day <= days; day++) {
    await click(`#days button:nth-child(${day})`);
    assert.equal(await text('#day-no'), String(day).padStart(2, '0'));
    assert.equal(await value(), day - 1);
  }
  const firstInferred = firstPath(item => item.inferred === true);
  const firstKnown = firstPath(item => item.inferred !== true);
  assert(firstInferred > -1 && firstKnown > -1, 'Journey needs one inferred and one documented day with points');
  assert(await page.$eval(`#travel-${firstInferred}`, node => node.classList.contains('journey-spec')), 'Inferred day must render as dashed journey-spec');
  assert(!(await page.$eval(`#travel-${firstKnown}`, node => node.classList.contains('journey-spec'))), 'Documented day must render solid');
  assert((await text('#distance')).startsWith('约'), 'Day card shows distance estimate');
  await click('#days button:nth-child(1)');
  const startMarker = await page.$eval('#traveller', node => node.getAttribute('transform'));
  await click('#play');
  await page.waitForFunction(() => Number(document.querySelector('#seek').value) > 0.03);
  await click('#play');
  assert.notEqual(await page.$eval('#traveller', node => node.getAttribute('transform')), startMarker);
  const paused = await value();
  await frames();
  assert.equal(await value(), paused, 'Pause must freeze timeline');
  for (let i = 0; i < 3; i++) await click('#faster');
  assert.equal(await text('#rate'), '8×');
  assert(await page.$eval('#faster', node => node.disabled));
  for (let i = 0; i < 5; i++) await click('#slower');
  assert.equal(await text('#rate'), '0.25×');
  assert(await page.$eval('#slower', node => node.disabled));
  const measure = async () => {
    await click('#days button:nth-child(1)');
    await click('#play');
    const measured = await page.evaluate(() => new Promise(resolve => {
      requestAnimationFrame(start => {
        const first = Number(document.querySelector('#seek').value);
        function measure(now) {
          if (now - start < 160) return requestAnimationFrame(measure);
          resolve((Number(document.querySelector('#seek').value) - first) / ((now - start) / 1000));
        }
        requestAnimationFrame(measure);
      });
    }));
    await click('#play');
    return measured;
  };
  const slow = await measure();
  for (let i = 0; i < 5; i++) await click('#faster');
  const fast = await measure();
  assert(slow > 0.04 && slow < 0.09, `Slow speed: ${slow}`);
  assert(fast > 1.8 && fast < 2.2, `Fast speed: ${fast}`);
  await click('#days button:nth-child(10)');
  await click('#prev');
  assert.equal(await value(), 8);
  await click('#back');
  assert.equal(await page.$eval('#back', node => node.getAttribute('aria-pressed')), 'true');
  await click('#play');
  await page.waitForFunction(() => Number(document.querySelector('#seek').value) < 7.95);
  await click('#play');
  await page.focus('#seek');
  await page.keyboard.press('Home');
  assert.equal(await value(), 0);
  assert.equal(await text('#play'), '播放');
  assert(await page.$eval('#prev', node => node.disabled));
  await page.keyboard.press('End');
  assert.equal(await value(), days);
  assert.equal(await text('#status'), '行程结束');
  await click('#back');
  await click(`#days button:nth-child(${days})`);
  await click('#play');
  await page.waitForFunction(() => document.querySelector('#status').textContent === '行程结束');
  assert.equal(await value(), days);
  assert.equal(await text('#play'), '播放');
  await click('#play');
  await page.waitForFunction(() => Number(document.querySelector('#seek').value) > 0);
  await click('#play');
  assert((await value()) < days, 'Replay must restart before the final position');
  await click('#days button:nth-child(2)');
  await click('#back');
  await click('#play');
  await page.waitForFunction(() => Number(document.querySelector('#seek').value) === 0);
  assert.equal(await text('#play'), '播放');
  await click('#back');
  await page.focus('#seek');
  await page.keyboard.press('End');
  await page.keyboard.press('ArrowLeft');
  assert((await value()) < days, 'Timeline must support backward seeking');
  await click('#zoom');
  assert(await page.$eval('#map-scroll', node => node.scrollWidth > node.clientWidth));
  // 找 SVG 坐标下离第 1 日起点最远的一天（xuanzang 首尾同为长安，不能取最后一天）
  const farDay = await page.evaluate(() => {
    const paths = [...Array(JSON.parse(document.getElementById('journey-data').textContent).length)].map((_, i) => document.getElementById(`travel-${i}`)).filter(Boolean);
    const p0 = paths[0].getPointAtLength(0);
    let best = 0, d0 = -1;
    paths.forEach((p, i) => { const q = p.getPointAtLength(0); const d = Math.hypot(q.x - p0.x, q.y - p0.y); if (d > d0) { d0 = d; best = i; } });
    return best + 1;
  });
  const scrolls = () => page.$eval('#map-scroll', n => `${n.scrollLeft},${n.scrollTop}`);
  // 视角稳定：滚动位置连续 5 轮（每轮 100ms）不变 —— 缓动入死区后自停，或被滚动边界截停，都是相机的合法停止态
  const settled = async () => {
    let stable = 0, last = await scrolls();
    for (let i = 0; i < 100 && stable < 5; i++) {
      await new Promise(resolve => setTimeout(resolve, 100));
      const now = await scrolls();
      stable = now === last ? stable + 1 : 0;
      last = now;
    }
    assert(stable >= 5, 'Zoomed view must settle (camera eased into the dead zone or hit a scroll bound)');
  };
  // 放大 155% 时边缘城池滚不到视口中心：挑一个游标可居中的日子做死区断言
  const centerable = () => page.evaluate(() => {
    const svg = document.querySelector('#map-scroll svg');
    const s = document.getElementById('map-scroll');
    const r = s.getBoundingClientRect();
    const ctm = svg.getScreenCTM();
    const count = JSON.parse(document.getElementById('journey-data').textContent).length;
    let best = 1, bestSlack = -Infinity;
    for (let i = 0; i < count; i++) {
      const p = document.getElementById(`travel-${i}`);
      if (!p) continue;
      const q = p.getPointAtLength(0);
      const x = q.x * ctm.a + q.y * ctm.c + ctm.e, y = q.x * ctm.b + q.y * ctm.d + ctm.f;
      const needX = x - r.left - r.width / 2 + s.scrollLeft, needY = y - r.top - r.height / 2 + s.scrollTop;
      const slack = Math.min(s.scrollWidth - s.clientWidth - needX, needX, s.scrollHeight - s.clientHeight - needY, needY);
      if (slack > bestSlack) { bestSlack = slack; best = i + 1; }
    }
    return best;
  });
  await click(`#days button:nth-child(1)`);
  await settled();
  const before = await scrolls();
  await click(`#days button:nth-child(${farDay})`);
  await settled();
  assert.notEqual(await scrolls(), before, 'Large jump must pan the zoomed view toward the marker');
  const stillDay = await centerable();
  await click(`#days button:nth-child(${stillDay})`);
  await settled();
  // 把游标手动置于视口中心（等价相机稳态），再小幅前进 0.02 日（远小于死区）：视角必须不动
  await page.$eval('#map-scroll', node => {
    const b = document.getElementById('traveller').getBoundingClientRect();
    const r = node.getBoundingClientRect();
    node.scrollLeft += b.left + b.width / 2 - (r.left + r.width / 2);
    node.scrollTop += b.top + b.height / 2 - (r.top + r.height / 2);
  });
  const mid = await scrolls();
  await page.$eval('#seek', n => { n.value = Number(n.value) + 0.02; n.dispatchEvent(new Event('input')); });
  await frames(); await frames(); await frames(); await frames();
  assert.equal(await scrolls(), mid, 'Small movement inside the dead zone must not pan the view');
  await click('#zoom');
  return {passed: [`${days} daily cards`, 'all days located, inferred days dashed', 'day cards show distance', 'moving marker', 'pause freezes position', '0.25× and 8× measured', 'speed limits', 'previous day', 'reverse movement', 'reverse stops at start', 'forward stops at finish', 'replay', 'timeline backward seek', 'map zoom', 'zoomed view tracks distant movement', 'dead zone keeps the view still'], measuredDaysPerSecond: {slow, fast}};
}
