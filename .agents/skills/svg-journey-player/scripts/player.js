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
    button.title = `第${day.day}${unit} · ${day.place}`;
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
