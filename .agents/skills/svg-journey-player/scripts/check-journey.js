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
  await click('#zoom');
  return {passed: [`${days} daily cards`, 'all days located, inferred days dashed', 'day cards show distance', 'moving marker', 'pause freezes position', '0.25× and 8× measured', 'speed limits', 'previous day', 'reverse movement', 'reverse stops at start', 'forward stops at finish', 'replay', 'timeline backward seek', 'map zoom'], measuredDaysPerSecond: {slow, fast}};
}
