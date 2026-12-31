/* JARVIS phone deck. Reuse the paired dashboard session, command queue and touchpad. */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const deck = $('deck'), grid = $('deck-grid'), nav = $('deck-pages'), sheet = $('deck-sheet');
  const paths = {
    plus:'M4 12h16M12 4v16',
    core:'M12 2a10 10 0 1 1 0 20 10 10 0 0 1 0-20 M8 6.8a6.6 6.6 0 0 1 8 0 M18.6 11a6.6 6.6 0 0 1-4.4 7.2 M9.8 18.2A6.6 6.6 0 0 1 5.4 11 M9 10h6l-3 5z',
    home:'M3 4h7v6H3zM14 4h7v6h-7zM3 14h7v6H3zM14 14h7v6h-7z',
    mic:'M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0zM5 10v2a7 7 0 0 0 14 0v-2M12 19v3M9 22h6',
    chat:'M6 3h12q3 0 3 3v9q0 3-3 3h-9l-6 4V6q0-3 3-3zM8 9h8M8 13h5',
    pad:'M4 4h16q2 0 2 2v12q0 2-2 2H4q-2 0-2-2V6q0-2 2-2zM2 15h20M12 15v5M9 8l5 3M9 8l1 4',
    keys:'M4 5h16q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V7q0-2 2-2zM6 9h.2m3.8 0h.2m3.8 0h.2m3.8 0h.2M6 12h.2m3.8 0h.2m3.8 0h.2m3.8 0h.2M9 15h6',
    cube:'M12 2l9 5v10l-9 5-9-5V7zM3 7l9 5 9-5M12 12v10M8 5l9 5',
    holo:'M12 2l9 6-9 5-9-5zM3 12l9 5 9-5M3 16l9 5 9-5',
    laptop:'M5 4h14q1 0 1 1v11H4V5q0-1 1-1zM4 16l-2 4h20l-2-4M10 16h4',
    screen:'M4 3h16q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V5q0-2 2-2zM12 17v4M8 21h8',
    player:'M3 8v8M7.5 4v16M12 10v4M16.5 6v12M21 9v6',
    folder:'M2 6q0-2 2-2h6l3 3h7q2 0 2 2v9q0 2-2 2H4q-2 0-2-2zM2 11h20',
    full:'M3 9V4h6M15 4h6v5M3 15v5h6M15 20h6v-5',
    pen:'M4 16L17 3l4 4-13 13-5 1zM14 6l4 4M13 21h8',
    check:'M4 12l5 5L20 6',
    jobs:'M8 5H5q-1 0-1 1v14q0 1 1 1h14q1 0 1-1V6q0-1-1-1h-3M8 3h8v4H8zM8 14l3 3 5-6',
    health:'M3 12h4l3-8 4 16 3-8h4',
    prev:'M5 5v14M19 5L8 12l11 7z',
    next:'M19 5v14M5 5l11 7-11 7z',
    play:'M4 5v14l10-7zM17 6v12M21 6v12',
    down:'M3 9h4l6-5v16l-6-5H3zM17 9q3 3 0 6',
    up:'M2 9h4l6-5v16l-6-5H2zM16 9q3 3 0 6M19 6q5 6 0 12',
    mute:'M2 9h4l6-5v16l-6-5H2zM16 9l6 6m0-6-6 6',
    world:'M12 2a10 10 0 1 1 0 20 10 10 0 0 1 0-20M2 12h20M12 2q-9 10 0 20 9-10 0-20',
    video:'M5 5h14q3 0 3 3v8q0 3-3 3H5q-3 0-3-3V8q0-3 3-3zM10 9l5 3-5 3z',
    copy:'M9 9h12v12H9zM5 15H3V3h12v2',
    paste:'M6 5H4v16h16V5h-2M8 3h8v4H8zM12 10v7m-3-3 3 3 3-3',
    save:'M3 3h14l4 4v14H3zM7 3v6h9V3M7 21v-8h10v8',
    back:'M9 5l-6 6 6 6M3 11h11q7 0 7 8',
    calc:'M5 2h14v20H5zM8 6h8M9 11h.1M15 11h.1M9 15h.1M15 15h.1M9 19h.1M15 19h.1',
    code:'M7 7l-5 5 5 5M17 7l5 5-5 5M14 4l-4 16',
    mail:'M3 5h18v14H3zM3 6l9 7 9-7',
    time:'M12 2a10 10 0 1 1 0 20 10 10 0 0 1 0-20M12 6v6l4 2',
    phone:'M8 2h8q2 0 2 2v16q0 2-2 2H8q-2 0-2-2V4q0-2 2-2zM11 18h2',
    devices:'M4 7q8-8 16 0M7 10q5-5 10 0M10 13q2-2 4 0M12 16v5M8 21h8',
    game:'M7 6H17q3 0 4 6l1 5q0 5-5 0l-2-2H9l-2 2q-5 5-5 0l1-5q1-6 4-6zM6 11h4M8 9v4M15 12h.2M18 10h.2',
    stop:'M5 5h14v14H5z',
    bolt:'M14 2L4 14h7l-1 8 10-12h-7z',
    arrow:'M5 4l14 9h-7l-4 7z',
    music:'M10 17a3 3 0 1 1-3-3h3V5l10-2v12a3 3 0 1 1-3-3h3M10 9l10-2',
    pages:'M4 4h12v12H4zM9 20h11V9',
    spark:'M10 3q1 8 8 9-7 1-8 9-1-8-8-9 7-1 8-9M19 2v6M16 5h6'
  };
  function icon(id) {
    return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+paths[id]+'"/></svg>';
  }
  const colors = ['85,216,255','166,151,255','74,231,183','255,188,101','255,124,146','130,173,255'];
  // Local view actions begin with @. Other entries use the desktop's existing commands.
  const pages = [
    ['Home','home', [
      ['Talk','mic',0,'@voice'], ['Touchpad','pad',0,'@pad'], ['Keyboard','keys',0,'@type'], ['Jobs','jobs',3,'@jobs'],
      ['Holo Screen','holo',1,'/holoscreen open'], ['3D Globe','world',1,'/globe'], ['Briefing','spark',1,'@briefing'], ['Notes','pen',3,'@note'],
      ['Volume −','down',2,'press volume down'], ['Play / Pause','play',2,'press play pause'], ['Volume +','up',2,'press volume up'], ['Mute','mute',4,'press volume mute']
    ]],
    ['Laptop','laptop', [
      ['Touchpad','pad',0,'@pad'], ['Keyboard','keys',0,'@type'], ['Switch app','pages',0,'press alt tab'], ['Desktop','home',0,'press windows d'],
      ['Explorer','folder',3,'press windows e'], ['Calculator','calc',3,'/open calculator'], ['Notepad','pen',3,'/open notepad'], ['Chrome','world',3,'/open chrome'],
      ['Copy','copy',2,'press control c'], ['Paste','paste',2,'press control v'], ['Undo','back',2,'press control z'], ['Save','save',2,'press control s']
    ]],
    ['Media','player', [
      ['Previous','prev',1,'/media previous'], ['Play / Pause','play',1,'press play pause'], ['Next','next',1,'/media next'], ['Stop','stop',4,'/media stop'],
      ['Volume −','down',2,'press volume down'], ['Mute','mute',4,'press volume mute'], ['Volume +','up',2,'press volume up'], ['Playing','music',2,'/media','read'],
      ['YouTube','video',4,'/site youtube'], ['Spotify','music',2,'/open spotify'], ['Discord','game',1,'/open discord'], ['Full screen','full',0,'press f11']
    ]],
    ['Work','folder', [
      ['VS Code','code',5,'/open visual studio code'], ['GitHub','pages',5,'/site github'], ['ChatGPT','spark',2,'/site chatgpt'], ['Gemini','spark',1,'/site gemini'],
      ['Gmail','mail',4,'/site gmail'], ['Drive','folder',3,'/site drive'], ['Calendar','time',3,'/calendar','read'], ['Quick note','pen',3,'@note'],
      ['Jobs','jobs',0,'@jobs'], ['Projects','folder',0,'/projects','read'], ['Priorities','bolt',0,'/predict','read'], ['Send file','arrow',2,'@file']
    ]],
    ['Devices','devices', [
      ['Device hub','devices',0,'/devices','read'], ['Phone Link','phone',0,'/phone-link'], ['PS Remote','game',5,'/playstation'], ['PC health','health',2,'/health','read'],
      ['Mouse 1','arrow',5,'move the mouse to screen one'], ['Mouse 2','arrow',5,'move the mouse to screen two'], ['HUD 2','screen',1,'/hud 2'], ['Close HUD','stop',4,'/hud close'],
      ['Whiteboard','pen',3,'/whiteboard'], ['Air mouse','pad',3,'/air mouse'], ['Stop air','stop',4,'/air stop'], ['Close holo','stop',4,'/holoscreen close']
    ]]
  ];
  const storage = 'jarvis.deck.layout.v1';
  const catalog = [];
  const defaults = pages.map(page => page[2].map(item => {
    catalog.push(item);
    return {id: catalog.length - 1};
  }));
  const macros = deckMacros($, catalog);
  function validRow(row, blank = false) {
    return Array.isArray(row) && row.length === 12 && row.every(key => key && Number.isInteger(key.id)
      && (catalog[key.id] || (key.id === -1 && typeof key.text === 'string' && key.text.trim())
          || (key.id === -2 && macros.valid(key.steps)) || (blank && key.id === -3))
      && (!key.name || typeof key.name === 'string'));
  }
  let layout = defaults.map(row => row.slice());
  try {
    const saved = JSON.parse(localStorage.getItem(storage));
    if (Array.isArray(saved) && saved.length === pages.length && saved.every(row => validRow(row))) layout = saved;
  } catch (_) {}
  let page = 0, editing = false, selected = 0, drag = null, ignoreClick = false;
  let pending = 0, selectedColor, manualUntil = 0;
  const builtins = pages.map(([name,glyph],i) => ({id:name,name,glyph,keys:layout[i]}));
  const manager = deckPages($,icon,builtins,validRow,openPage,closeSheet);
  let tabs = manager.all();
  const current = index => tabs[page].keys[index];
  const entry = key => key.id === -3 ? ['Add','plus',0] : catalog[key.id] ||
    (key.id === -2 ? ['Macro','bolt',3,null] : ['Custom','spark',3,null]);
  function haptic(ms) { if (navigator.vibrate) navigator.vibrate(ms); }
  function persist() {
    if (page >= pages.length) manager.save();
    else {
      try { localStorage.setItem(storage, JSON.stringify(layout)); }
      catch (_) { toast('Phone storage unavailable'); }
    }
    render();
  }
  function render() {
    grid.textContent = '';
    tabs[page].keys.forEach((key, index) => {
      const [name, glyph, color] = entry(key);
      const button = document.createElement('button');
      button.className = 'pad';
      button.dataset.slot = index;
      button.style.setProperty('--ink', colors[key.color] || colors[color]);
      button.dataset.icon = glyph;
      if (key.id === -2) button.dataset.steps = key.steps.length;
      button.innerHTML = icon(glyph) + '<span></span>';
      button.lastChild.textContent = key.name || name;
      button.setAttribute('aria-label',key.name || name);
      grid.appendChild(button);
    });
    Array.from(nav.children).forEach((b,i) => b.setAttribute('aria-current',i === page ? 'page' : 'false'));
    grid.setAttribute('aria-label', tabs[page].name);
    revealTab();
  }
  function revealTab() {
    nav.children[page].scrollIntoView({block:'nearest',inline:'nearest'});
  }
  function go(i,automatic = false) {
    if (!automatic) manualUntil = Date.now()+5000;
    page = (i + tabs.length) % tabs.length;
    if (!automatic) haptic(9);
    render();
    grid.classList.remove('switching');
    requestAnimationFrame(() => grid.classList.add('switching'));
  }
  function buildTabs() {
    nav.textContent = '';
    tabs.forEach(({name,glyph},i) => {
      const tab = document.createElement('button');
      tab.innerHTML = icon(glyph) + '<span></span>';
      tab.lastChild.textContent = name;
      tab.onclick = () => go(i);
      nav.appendChild(tab);
    });
  }
  function openPage(id) {
    const target = id || tabs[page].id;
    tabs = manager.all();
    buildTabs();
    page = Math.max(0,tabs.findIndex(p => p.id === target));
    if (id) { closeSheet(); go(page); }
    else render();
  }
  buildTabs();
  window.addEventListener('resize',revealTab);
  pages.forEach(([name,,items]) => {
    const group = document.createElement('optgroup');
    group.label = name;
    items.forEach(item => group.appendChild(new Option(item[0],catalog.indexOf(item))));
    $('deck-action').appendChild(group);
  });
  $('deck-action').add(new Option('Multi-step macro',-2),0);
  $('deck-action').add(new Option('Custom command…',-1),1);
  function selectColor(color) {
    selectedColor = color;
    Array.from($('deck-colors').children).forEach((child,i) => child.setAttribute('aria-pressed',String(color===i)));
  }
  colors.forEach((color,i) => {
    const swatch = document.createElement('button');
    swatch.type = 'button';
    swatch.style.setProperty('--ink',color);
    swatch.setAttribute('aria-label',['Cyan','Violet','Mint','Amber','Rose','Blue'][i]);
    swatch.onclick = () => selectColor(i);
    $('deck-colors').appendChild(swatch);
  });
  function customize(index) {
    selected = index;
    const key = current(index).id === -3 ? {id:0} : current(index);
    $('deck-reset').textContent = page >= pages.length ? 'Clear' : 'Restore';
    $('deck-label').value = key.name || entry(key)[0];
    $('deck-action').value = key.id;
    $('deck-custom').value = key.text || '';
    $('deck-custom-label').hidden = key.id !== -1;
    macros.load(key.id === -2 ? key.steps : []);
    macros.show(key.id === -2);
    $('new-macro').hidden = key.id === -2;
    selectColor(colors[key.color] ? key.color : entry(key)[2]);
    $('deck-form').hidden = false;
    $('deck-monitor').hidden = true;
    sheet.hidden = false;
    sheet.scrollTop = 0;
  }
  $('deck-action').onchange = event => {
    const id = Number(event.target.value);
    const item = entry({id});
    $('deck-custom-label').hidden = id !== -1;
    macros.show(id === -2);
    $('new-macro').hidden = id === -2;
    $('deck-label').value = id === -2 ? 'Coding' : item[0];
    selectColor(item[2]);
  };
  $('new-macro').onclick = () => {
    $('deck-action').value = '-2';
    $('deck-action').dispatchEvent(new Event('change'));
  };
  function orbit(open) {
    $('orbit-stage').hidden = !open;
    $('monitor-orbit').setAttribute('aria-pressed', String(open));
    $('monitor-orbit').textContent = open ? 'Compact' : 'Orbit';
    sheet.classList.toggle('ambient', open);
    sheet.scrollTop = 0;
  }
  $('monitor-orbit').onclick = () => orbit($('orbit-stage').hidden);
  const displayCode = $('display-code');
  let clearCode, displayRequest = 0;
  function hideCode() {
    displayRequest++;
    clearTimeout(clearCode);
    displayCode.textContent = '';
  }
  async function displayLink(action) {
    hideCode();
    const request = displayRequest;
    displayCode.textContent = 'Contacting laptop…';
    try {
      const response = await _authFetch('/api/display/'+action, {method:'POST'});
      const payload = await response.json();
      if (request !== displayRequest) return;
      if (!response.ok) throw new Error(payload.error || 'Check the laptop connection.');
      displayCode.textContent = action==='stop' ? 'Display access revoked.' :
        'On the TV or projector open '+location.origin+'/display\nCode  '+payload.code+'  ·  valid for two minutes';
      clearCode = setTimeout(hideCode, action==='stop'?5000:120000);
    } catch(error) {
      if (request === displayRequest) displayCode.textContent = error.message;
    }
    displayCode.scrollIntoView({block:'nearest'});
  }
  $('display-invite').onclick = () => displayLink('invite');
  $('display-stop').onclick = () => displayLink('stop');
  function closeSheet() {
    hideCode();
    orbit(false);
    sheet.hidden = true;
    if (!$('page-manager').hidden) {
      if (manager.finish()) { manualUntil = 0; monitor.reset(); monitor.poll(); }
    }
    else if (!$('deck-monitor').hidden) $('deck-stats').focus();
    else grid.children[selected].focus();
  }
  $('deck-stats').onclick = () => {
    $('deck-form').hidden = true;
    $('deck-monitor').hidden = false;
    sheet.hidden = false;
    sheet.scrollTop = 0;
    $('monitor-done').focus();
  };
  $('monitor-done').onclick = closeSheet;
  $('deck-cancel').onclick = closeSheet;
  $('deck-reset').onclick = () => {
    tabs[page].keys[selected] = defaults[page] ? defaults[page][selected] : {id:-3};
    persist();
    closeSheet();
  };
  $('deck-form').onsubmit = event => {
    event.preventDefault();
    const key = {id: Number($('deck-action').value), name: $('deck-label').value.trim(), color:selectedColor};
    if (!key.name) { toast('Enter a button name'); return; }
    if (key.id === -2) {
      key.steps = macros.read();
      if (!macros.valid(key.steps)) { toast('Fill in all steps and include a command'); return; }
    }
    if (key.id === -1) {
      key.text = $('deck-custom').value.trim();
      if (!key.text) { toast('Enter a command'); return; }
    }
    tabs[page].keys[selected] = key;
    persist();
    closeSheet();
  };
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && !sheet.hidden) closeSheet();
  });
  function toggleEdit() {
    editing = !editing;
    deck.classList.toggle('editing', editing);
    $('deck-edit').setAttribute('aria-pressed',String(editing));
    $('deck-edit').innerHTML = icon(editing ? 'check' : 'pen');
    toast(editing ? 'Tap to edit · Drag to swap' : 'Editing finished');
  }
  function chat(view) {
    document.body.classList.remove('in-deck');
    deck.hidden = true;
    $('deck-chat').classList.remove('unread');
    if (pointerPanel.hidden === (view === '@pad')) togglePointer();
    if ($('jobs-panel').hidden === (view === '@jobs')) toggleJobs();
    feed.scrollTop = feed.scrollHeight;
    if (view === '@voice') doMic();
    if (view === '@file') $('file-inp').click();
  }
  function showDeck() {
    if (!pointerPanel.hidden) togglePointer();
    if (!$('jobs-panel').hidden) toggleJobs();
    if (_voiceWs) _stopVoice();
    if (document.activeElement) document.activeElement.blur();
    deck.hidden = false;
    document.body.classList.add('in-deck');
    revealTab();
  }
  async function run(button) {
    if (button.disabled || macros.busy()) return;
    const key = current(Number(button.dataset.slot));
    const [name,,, action, mode] = entry(key);
    haptic(14);
    if (key.id === -2) return macros.run(key,button);
    if (['@voice','@pad','@jobs','@file'].includes(action)) { chat(action); return; }
    let command = action;
    if (key.id === -1) {
      if (!confirm('Send this command to JARVIS?\n\n' + key.text)) return;
      command = key.text;
    }
    if (action === '@type' || action === '@note' || action === '@briefing') {
      const promptText = action === '@type' ? 'Type in the focused laptop field (no Enter)' :
        action === '@note' ? 'Save a note on the laptop' : 'Briefing topic';
      const text = prompt(promptText);
      if (!text || !text.trim()) return;
      command = (action === '@type' ? '/input type exactly ' : action === '@note' ? '/note From deck | ' : '/briefing ') + text;
    }
    button.classList.add('firing');
    button.disabled = true;
    pending++;
    try {
      await submitCommand(command);
      if (mode === 'read') chat();
      else toast((key.name || name) + ' · Sent');
    } catch (error) { toast(error.message); }
    finally {
      pending--;
      button.disabled = false;
      setTimeout(() => button.classList.remove('firing'),150);
    }
  }
  const padAt = element => element && element.closest('button.pad');
  grid.addEventListener('contextmenu', e => e.preventDefault());
  grid.addEventListener('pointerdown', event => {
    const button = padAt(event.target);
    if (!button || !event.isPrimary || event.button !== 0 || drag || macros.busy()) return;
    ignoreClick = false;
    button.setPointerCapture(event.pointerId);
    drag = {button, id:event.pointerId, x:event.clientX, y:event.clientY, slot:Number(button.dataset.slot)};
    drag.timer = setTimeout(() => {
      ignoreClick = true;
      haptic(30);
      customize(drag.slot);
    }, 540);
  });
  grid.addEventListener('pointermove', e => {
    if (!drag || e.pointerId !== drag.id || !sheet.hidden) return;
    if (!ignoreClick && Math.hypot(e.clientX-drag.x,e.clientY-drag.y) < 12) return;
    ignoreClick = true;
    clearTimeout(drag.timer);
    if (!editing) return;
    if (!drag.ghost) {
      const rect = drag.button.getBoundingClientRect();
      drag.ghost = drag.button.cloneNode(true);
      drag.ghost.classList.add('ghost');
      drag.ghost.setAttribute('aria-hidden','true');
      drag.ghost.style.width = rect.width+'px';
      drag.ghost.style.height = rect.height+'px';
      deck.appendChild(drag.ghost);
      drag.button.classList.add('moving');
    }
    drag.ghost.style.left = (e.clientX-drag.ghost.offsetWidth/2)+'px';
    drag.ghost.style.top = (e.clientY-drag.ghost.offsetHeight/2)+'px';
    if (drag.over) drag.over.classList.remove('over');
    drag.over = padAt(document.elementFromPoint(e.clientX,e.clientY));
    if (drag.over) drag.over.classList.add('over');
  });
  function finish(e) {
    if (!drag || e.pointerId !== drag.id) return;
    const d = drag;
    drag = null;
    clearTimeout(d.timer);
    if (d.ghost) d.ghost.remove();
    d.button.classList.remove('moving');
    if (d.over) d.over.classList.remove('over');
    if (e.type !== 'pointerup' || !sheet.hidden) return;
    const dx = e.clientX-d.x, dy = e.clientY-d.y;
    if (!editing && Math.abs(dx) > Math.max(48, Math.abs(dy)*1.4)) {
      ignoreClick = true;
      go(page + (dx < 0 ? 1 : -1));
    } else if (editing && d.over) {
      const other = Number(d.over.dataset.slot), row = tabs[page].keys;
      [row[d.slot], row[other]] = [row[other], row[d.slot]];
      haptic(16);
      persist();
    }
  }
  for (const type of ['pointerup','pointercancel','lostpointercapture']) grid.addEventListener(type,finish);
  grid.onclick = event => {
    const button = padAt(event.target);
    if (!button || (ignoreClick && event.detail) || !sheet.hidden) return;
    if (editing || current(Number(button.dataset.slot)).id === -3) customize(Number(button.dataset.slot));
    else run(button);
  };
  $('deck-logo').insertAdjacentHTML('afterbegin',icon('core'));
  $('deck-chat').innerHTML = icon('chat');
  $('deck-chat').onclick = () => chat();
  $('deck-edit').innerHTML = icon('pen');
  $('deck-edit').onclick = toggleEdit;
  $('deck-full').innerHTML = icon('full');
  $('deck-full').onclick = async () => {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await document.documentElement.requestFullscreen();
    } catch (_) { toast('Full screen unavailable in this browser'); }
  };
  $('deck-back').hidden = false;
  $('deck-back').onclick = showDeck;
  function followPage(name) {
    // Consume focus changes during an interaction without a delayed jump after it.
    if (editing || drag || !sheet.hidden || deck.hidden || pending || macros.busy() || Date.now()<manualUntil) return;
    const index = tabs.findIndex(p => p.id === name);
    if (index !== -1 && index !== page) go(index,true);
  }
  new MutationObserver(() => {
    if (!deck.hidden && feed.lastElementChild && feed.lastElementChild.classList.contains('msg-j'))
      $('deck-chat').classList.add('unread');
  }).observe(feed,{childList:true});
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) { macros.stop(); if (_voiceWs) _stopVoice(); stopTilt(); }
    else monitor.poll();
  });
  render();
  showDeck();
  const monitor = deckMonitor($,followPage,macros.stop,manager.settings);
})();
