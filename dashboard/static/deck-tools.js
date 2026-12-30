/* Per-phone macros and laptop status. Only the current macro step reaches the desktop. */
'use strict';

function deckMacros($, catalog) {
  const list = $('macro-steps'), panel = $('macro-builder'), progress = $('deck-progress');
  const presets = {
    coding: ['Coding', '/open visual studio code', '/site github', '/site chatgpt'],
    study: ['Study', '/open notepad', '/site drive', '/calendar'],
    music: ['Music', '/open spotify', 'wait:3', '/media play']
  };
  const options = new Map();
  for (const [label,,,command] of catalog) {
    if (!command.startsWith('@')) options.set(command,label);
  }
  options.set('/media play','Play media');
  for (const delay of [1,2,3,5,10]) options.set('wait:'+delay,'Wait '+delay+'s');
  let active = null;
  function valid(steps) {
    return Array.isArray(steps) && steps.length >= 2 && steps.length <= 8 &&
      steps.every(s => typeof s === 'string' && s.trim() && s.length <= 240 &&
        (!s.startsWith('wait:') || options.has(s))) && steps.some(s => !s.startsWith('wait:'));
  }
  function update() {
    const rows = Array.from(list.children);
    rows.forEach((row,i) => {
      row.querySelector('.raise').disabled = i === 0;
      row.querySelector('.remove').disabled = rows.length <= 2;
      row.querySelector('select').setAttribute('aria-label','Step '+(i+1));
    });
    $('add-step').disabled = rows.length >= 8;
  }
  function add(value) {
    const row = document.createElement('li');
    row.innerHTML = '<select></select><button type="button" class="raise" aria-label="Move step up">↑</button>' +
      '<button type="button" class="remove" aria-label="Remove step">×</button>' +
      '<input maxlength="240" autocomplete="off" aria-label="Step command" placeholder="Enter a JARVIS command">';
    const select = row.querySelector('select'), input = row.querySelector('input');
    select.add(new Option('Custom command…',''));
    for (const [command,label] of options) select.add(new Option(label,command));
    select.value = options.has(value) ? value : '';
    if (!select.value) input.value = value;
    select.onchange = () => { input.hidden = !!select.value; };
    select.onchange();
    row.querySelector('.raise').onclick = () => {
      if (row.previousElementSibling) list.insertBefore(row,row.previousElementSibling);
      update();
    };
    row.querySelector('.remove').onclick = () => { row.remove(); update(); };
    list.appendChild(row);
    update();
  }
  function load(steps) {
    list.textContent = '';
    $('macro-preset').value = '';
    steps.forEach(add);
  }
  $('add-step').onclick = () => add('');
  $('macro-preset').onchange = e => {
    if (!e.target.value) return;
    const [name,...steps] = presets[e.target.value];
    $('deck-label').value = name;
    load(steps);
  };
  function read() {
    return Array.from(list.children, row => row.querySelector('select').value || row.querySelector('input').value.trim());
  }
  function stop() {
    if (!active) return;
    active.cancelled = true;
    active.wake();
    progress.querySelector('span').textContent = 'Stopping after current step…';
  }
  progress.querySelector('button').onclick = stop;
  async function run(key,button) {
    if (active || !valid(key.steps)) return;
    if (!ws || ws.readyState !== WebSocket.OPEN) { toast('Laptop disconnected'); return; }
    const steps = key.steps;
    // Per-tap confirmation for free text, keyboard shortcuts and clipboard operations.
    if (steps.some(s => !options.has(s) || s.startsWith('press ')) &&
        !confirm('Run '+key.name+'?\n\n'+steps.map((s,i) => (i+1)+'. '+(options.get(s) || s)).join('\n'))) return;
    const task = {cancelled:false, wake:()=>{}};
    active = task;
    progress.hidden = false;
    button.classList.add('firing');
    $('deck').classList.add('running');
    let sent = 0;
    try {
      for (const [i,command] of steps.entries()) {
        if (task.cancelled || document.hidden || !ws || ws.readyState !== WebSocket.OPEN) break;
        progress.querySelector('span').textContent = (i+1)+' / '+steps.length+'   '+(options.get(command) || 'Custom command');
        if (command.startsWith('wait:')) {
          await new Promise(resolve => {
            const timer = setTimeout(resolve,Number(command.slice(5))*1000);
            task.wake = () => { clearTimeout(timer); resolve(); };
          });
        } else {
          await submitCommand(command,true);
          sent++;
        }
      }
      toast((task.cancelled ? 'Stopped' : key.name)+' · '+sent+' sent');
    } catch (err) {
      toast('Macro stopped · '+err.message);
    } finally {
      active = null;
      progress.hidden = true;
      $('deck').classList.remove('running');
      button.classList.remove('firing');
    }
  }
  return {valid,load,read,run,stop,busy:()=>!!active,
    show(visible) { panel.hidden = !visible; if (visible && !list.children.length) load(presets.coding.slice(1)); }};
}

function deckMonitor($, onPage, onDisconnect, settings) {
  const metrics = $('deck-metrics'), status = $('monitor-state'), auto = $('deck-auto');
  const setting = 'jarvis.deck.follow.v1';
  const series = {};
  let enabled = true, polling = false, lastPage, candidate, count = 0, online = false;
  try { enabled = localStorage.getItem(setting) !== 'off'; } catch (_) {}
  const labels = {cpu:'Processor',ram:'Memory',down:'Download',up:'Upload',disk:'System drive',battery:'Battery'};
  for (const [id,name] of Object.entries(labels)) {
    const card = document.createElement('article');
    card.id = 'metric-'+id;
    card.innerHTML = '<span>'+name+'</span><b>—</b><small></small>' +
      '<svg viewBox="0 0 180 30" preserveAspectRatio="none" aria-hidden="true"><polygon/><polyline/></svg>';
    metrics.appendChild(card);
    series[id] = [];
  }
  function speed(n) {
    if (n == null) return '—';
    return n >= 1048576 ? (n/1048576).toFixed(1)+' MB/s' : Math.round(n/1024)+' KB/s';
  }
  function update(values) {
    for (const [id,history] of Object.entries(series)) {
      const value = values[id], card = $('metric-'+id);
      const network = id === 'up' || id === 'down';
      const text = value == null ? '—' : network ? speed(value) : value+'%';
      card.querySelector('b').textContent = text;
      if (id === 'cpu' || id === 'ram') {
        const number = $('deck-'+id);
        number.textContent = text;
        number.nextElementSibling.style.setProperty('--load',(value || 0)+'%');
      }
      if (value == null) {
        history.length = 0;
        card.querySelector('polyline').removeAttribute('points');
        card.querySelector('polygon').removeAttribute('points');
        continue;
      }
      history.push(value);
      if (history.length > 30) history.shift();
      const peak = network ? Math.max(1024,...history) : 100;
      const data = history.length === 1 ? [value,value] : history;
      const points = data.map((v,i) =>
        (i*180/(data.length-1)).toFixed(1)+','+(28-26*v/peak).toFixed(1)).join(' ');
      card.querySelector('polyline').setAttribute('points',points);
      card.querySelector('polygon').setAttribute('points','0,30 '+points+' 180,30');
    }
    $('metric-battery').querySelector('small').textContent = values.battery == null ? '' : values.plugged ? 'Plugged in' : 'On battery';
    $('metric-disk').querySelector('small').textContent = values.free_gb == null ? '' : values.free_gb+' GB free';
    $('metric-ram').querySelector('small').textContent = values.memory_gb == null ? '' : values.memory_gb+' GB total';
    $('deck-power').hidden = values.battery == null;
    $('deck-power').style.setProperty('--charge',(values.battery || 0)+'%');
    $('deck-power').textContent = values.battery == null ? '' : values.battery+'%';
    $('orbit-stage').style.setProperty('--cpu', (values.cpu || 0) * 3.6 + 'deg');
    $('orbit-stage').style.setProperty('--ram', (values.ram || 0) * 3.6 + 'deg');
    const seconds = values.uptime || 0;
    status.textContent = values.cpu == null ? 'Waiting for laptop…' :
      'Uptime '+Math.floor(seconds/3600)+'h '+Math.floor(seconds/60)%60+'m  ·  Refreshes every 2s';
  }
  let revision = 0;
  function mode() {
    revision++;
    auto.setAttribute('aria-pressed',String(enabled));
    auto.textContent = enabled ? 'Auto' : 'Manual';
    lastPage = candidate = undefined;
    count = 0;
  }
  function follow(page) {
    if (!enabled) return;
    if (candidate !== page) { candidate = page; count = 1; return; }
    if (++count < 2 || lastPage === page) return;
    if (page) onPage(page);
    lastPage = page;
  }
  async function poll() {
    if (document.hidden || polling || !online || $('deck').hidden) return;
    polling = true;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(),5500);
    const {rules,only} = settings();
    const watching = enabled && (!only || rules.length > 0), started = revision;
    const options = {signal:controller.signal};
    if (watching && rules.length) {
      options.method = 'POST';
      options.headers = {'Content-Type':'application/json'};
      options.body = JSON.stringify(rules.map(rule => rule.app));
    }
    try {
      const r = await _authFetch('/api/deck/status'+(watching ? '?follow=true' : ''), options);
      if (r.status === 401) { location.replace('/login'); return; }
      if (!r.ok) throw Error('Offline');
      const values = await r.json();
      if (!online || document.hidden) return;
      update(values);
      if (watching && enabled && started === revision) {
        const page = values.page;
        follow(Number.isInteger(page) ? rules[page].target : (only ? null : page));
      }
    } catch (_) { update({}); }
    finally { clearTimeout(timer); polling = false; }
  }
  function link() {
    online = !!ws && ws.readyState === WebSocket.OPEN;
    $('deck-link').classList.toggle('online',online);
    $('deck-link').textContent = online ? 'Online' : 'Linking';
    if (!online) {
      $('orbit-voice').textContent = 'OFFLINE';
      $('orbit-watch').textContent = '';
      update({});
      onDisconnect();
    }
    else poll();
  }
  auto.onclick = () => {
    enabled = !enabled;
    try { localStorage.setItem(setting,enabled ? 'on' : 'off'); } catch (_) {}
    mode();
    toast(enabled ? 'Following laptop apps' : 'Manual page selection');
    poll();
  };
  new MutationObserver(link).observe(stTxt,{childList:true});
  mode();
  link();
  setInterval(poll,2000);
  return {poll, reset:mode};
}
