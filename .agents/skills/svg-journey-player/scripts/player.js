'use strict';
(() => {
  const journey = JSON.parse(document.getElementById('journey-data').textContent);
  const byId = id => document.getElementById(id);
  const seek = byId('seek'), play = byId('play'), reverse = byId('back');
  const marker = byId('traveller');
  const unit = seek.dataset.unit || '日';
  const paths = journey.map((_, i) => byId(`travel-${i}`));
  const reveals = journey.map((_, i) => byId(`reveal-${i}`));
  const lengths = paths.map(path => path ? path.getTotalLength() : 0);
  const speeds = [0.25, 0.5, 1, 2, 4, 8];
  const dayButtons = journey.map((day, i) => {
    const button = document.createElement('button');
    button.textContent = String(day.day).padStart(2, '0');
    button.title = `第${day.day}${unit} · ${day.place} · ${day.date}`;
    button.setAttribute('aria-label', button.title);
    button.addEventListener('click', () => jump(i));
    byId('days').append(button);
    return button;
  });
  let time = 0, playing = false, direction = 1, speedIndex = 2;
  let frame = null, last = null, shownDay = -1;
  function render() {
    const dayIndex = Math.min(journey.length - 1, Math.floor(time));
    for (let i = 0; i < paths.length; i++) {
      if (!paths[i] || !reveals[i]) continue;
      const fraction = Math.max(0, Math.min(1, time - i));
      reveals[i].style.strokeDasharray = `${lengths[i]} ${lengths[i]}`;
      reveals[i].style.strokeDashoffset = lengths[i] * (1 - fraction);
    }
    marker.style.visibility = paths[dayIndex] ? 'visible' : 'hidden';
    if (paths[dayIndex]) {
      const point = paths[dayIndex].getPointAtLength(lengths[dayIndex] * Math.min(1, time - dayIndex));
      marker.setAttribute('transform', `translate(${point.x} ${point.y})`);
    }
    seek.value = time;
    seek.setAttribute('aria-valuetext', `第${dayIndex + 1}${unit}，${unit}内进度${Math.round((time - dayIndex) * 100)}%`);
    if (shownDay !== dayIndex) {
      shownDay = dayIndex;
      const day = journey[dayIndex];
      byId('day-no').textContent = String(day.day).padStart(2, '0');
      byId('place').textContent = day.place;
      byId('date').textContent = day.date;
      if (day.date_kind) byId('date').dataset.kind = day.date_kind; else byId('date').removeAttribute('data-kind');
      byId('date').title = day.date_rel || '';
      byId('note').textContent = day.note;
      byId('distance').textContent = day.distance;
      byId('evidence').textContent = day.evidence;
      for (let i = 0; i < dayButtons.length; i++) dayButtons[i].setAttribute('aria-current', String(i === dayIndex));
    }
    const state = playing ? (direction === 1 ? '行进中' : '回溯行程') : (time === journey.length ? '行程结束' : '已暂停');
    byId('status').textContent = paths[dayIndex] ? state : `${state} · 位置未详`;
    play.textContent = playing ? '暂停' : '播放';
    play.setAttribute('aria-label', playing ? '暂停行程' : '播放行程');
    reverse.setAttribute('aria-pressed', String(direction === -1));
    byId('rate').textContent = `${speeds[speedIndex]}×`;
    byId('slower').disabled = speedIndex === 0;
    byId('faster').disabled = speedIndex === speeds.length - 1;
    byId('prev').disabled = time < 1;
    if (camFrame === null) camFrame = requestAnimationFrame(stepCamera);
  }
  const scroller = byId('map-scroll');
  const FOLLOW = 0.09;      // 每帧缓动系数：视角每帧向目标移动剩余距离的 9%
  const DEADZONE = 0.3;     // 游标偏离视口中心超过宽/高的 30% 才开始跟踪
  let camFrame = null, camLast = null;
  function stepCamera(now) {
    camFrame = null;
    if (!scroller.classList.contains('zoom') || marker.style.visibility !== 'visible') { camLast = null; return; }
    const r = scroller.getBoundingClientRect();
    const b = marker.getBoundingClientRect();
    const dx = (b.left + b.width / 2) - (r.left + r.width / 2);
    const dy = (b.top + b.height / 2) - (r.top + r.height / 2);
    if (Math.abs(dx) <= r.width * DEADZONE && Math.abs(dy) <= r.height * DEADZONE) { camLast = null; return; } // 已入死区，停
    // 缓动系数按帧间隔折算（16.7ms 基准），帧率无关的"缓缓跟踪"
    const k = camLast === null ? FOLLOW : 1 - Math.pow(1 - FOLLOW, Math.min(250, Math.max(0, now - camLast)) / 16.7);
    camLast = now;
    const maxX = scroller.scrollWidth - scroller.clientWidth, maxY = scroller.scrollHeight - scroller.clientHeight;
    const left = Math.max(0, Math.min(maxX, scroller.scrollLeft + dx * k));
    const top = Math.max(0, Math.min(maxY, scroller.scrollTop + dy * k));
    if (left === scroller.scrollLeft && top === scroller.scrollTop) { camLast = null; return; } // 滚动到界无路可走，停
    scroller.scrollLeft = left;
    scroller.scrollTop = top;
    camFrame = requestAnimationFrame(stepCamera);
  }
  function stop() {
    playing = false;
    if (frame !== null) cancelAnimationFrame(frame);
    frame = null;
    last = null;
  }
  function jump(value) {
    stop();
    time = Math.max(0, Math.min(journey.length, value));
    render();
  }
  function tick(now) {
    if (!playing) return;
    if (last !== null) time += (now - last) / 1000 * speeds[speedIndex] * direction / 4;
    last = now;
    time = Math.max(0, Math.min(journey.length, time));
    if ((direction === 1 && time >= journey.length) || (direction === -1 && time <= 0)) stop();
    render();
    if (playing) frame = requestAnimationFrame(tick);
  }
  play.addEventListener('click', () => {
    if (playing) stop();
    else {
      if (direction === 1 && time === journey.length) time = 0;
      if (direction === -1 && time === 0) time = journey.length;
      playing = true;
      last = null;
      frame = requestAnimationFrame(tick);
    }
    render();
  });
  reverse.addEventListener('click', () => { direction *= -1; last = null; render(); });
  byId('prev').addEventListener('click', () => jump(Math.max(0, Math.min(journey.length - 1, Math.floor(time)) - 1)));
  byId('slower').addEventListener('click', () => { speedIndex = Math.max(0, speedIndex - 1); last = null; render(); });
  byId('faster').addEventListener('click', () => { speedIndex = Math.min(speeds.length - 1, speedIndex + 1); last = null; render(); });
  seek.addEventListener('input', () => jump(Number(seek.value)));
  byId('zoom').addEventListener('click', () => {
    const zoomed = byId('map-scroll').classList.toggle('zoom');
    byId('zoom').setAttribute('aria-pressed', String(zoomed));
    byId('zoom').textContent = zoomed ? '全图视野' : '放大地图';
  });
  document.addEventListener('visibilitychange', () => { if (document.hidden) { stop(); render(); } });
  render();
})();
// Map hover tooltips: adopt every <title> (root included) to kill native browser
// tooltips; non-root titles become data-tip, the root title becomes aria-label.
// Delegate pointerover; fixed-position bubble (not clipped by .map-scroll
// overflow); hidden on scroll.
(() => {
  const svg = document.querySelector('#map-scroll svg');
  if (!svg) return;
  for (const t of [...svg.querySelectorAll('title')]) {
    if (t.parentElement === svg) {
      svg.setAttribute('aria-label', t.textContent);
      const refs = (svg.getAttribute('aria-labelledby') || '').split(/\s+/).filter(id => id && id !== t.id);
      if (refs.length) svg.setAttribute('aria-labelledby', refs.join(' '));
      else svg.removeAttribute('aria-labelledby');
    } else {
      t.parentElement.setAttribute('aria-label', t.textContent);
      t.parentElement.dataset.tip = t.textContent;
    }
    t.remove();
  }
  const tip = document.createElement('div');
  tip.id = 'map-tip';
  tip.className = 'map-tip';
  tip.hidden = true;
  document.body.append(tip);
  let current = null;
  const move = e => {
    tip.style.left = Math.min(e.clientX + 14, innerWidth - tip.offsetWidth - 8) + 'px';
    tip.style.top = Math.min(e.clientY + 16, innerHeight - tip.offsetHeight - 8) + 'px';
  };
  svg.addEventListener('pointerover', e => {
    const el = e.target.closest('[data-tip]');
    if (el) { current = el; tip.textContent = el.dataset.tip; tip.hidden = false; move(e); }
  });
  svg.addEventListener('pointermove', e => { if (current) move(e); });
  svg.addEventListener('pointerout', e => {
    if (current && !current.contains(e.relatedTarget)) { current = null; tip.hidden = true; }
  });
  addEventListener('scroll', () => { current = null; tip.hidden = true; }, true);
})();
