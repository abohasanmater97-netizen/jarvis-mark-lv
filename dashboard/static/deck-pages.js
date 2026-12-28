/* Each phone keeps its own pages and app rules. Page IDs survive renames. */
'use strict';

function deckPages($, icon, builtins, validRow, openPage, close) {
  const storage = 'jarvis.deck.pages.v1';
  const glyphs = ['bolt','game','code','music','video','pen','spark','folder','screen','jobs','time','mic'];
  const panel = $('page-manager'), name = $('page-name'), source = $('page-source');
  const app = $('rule-app'), target = $('rule-page'), detect = $('rule-detect');
  const only = $('rules-only');
  let custom = [], rules = [], editing, glyph, changed = false, request = 0;
  const all = () => builtins.concat(custom);
  const find = id => all().find(p => p.id === id);
  const normalize = value => value.trim().toLowerCase().replace(/\.exe$/, '').trim();
  const validApp = value => typeof value === 'string' && value.length <= 255 &&
    normalize(value) && !/[\x00-\x1f\x7f-\x9f/\\:]/.test(value);

  try {
    const data = JSON.parse(localStorage.getItem(storage)) || {};
    only.checked = data.only === true;
    for (const p of data.pages || []) {
      if (p && typeof p.id === 'string' && /^p-[a-z0-9]+$/.test(p.id) && !find(p.id) &&
          typeof p.name === 'string' && p.name.trim() && p.name.length <= 18 &&
          glyphs.includes(p.glyph) && validRow(p.keys, true)) custom.push(p);
    }
    for (const r of data.rules || []) {
      if (r && validApp(r.app) && (r.target === '' || find(r.target)) &&
          rules.length < 100 && !rules.some(other => other.app === normalize(r.app)))
        rules.push({app:normalize(r.app),target:r.target});
    }
  } catch (_) {}

  function save() {
    try { localStorage.setItem(storage, JSON.stringify({pages:custom,rules,only:only.checked})); }
    catch (_) { toast('Phone storage unavailable · Changes are temporary'); }
  }
  function button(label, action, svg) {
    const b = document.createElement('button');
    b.type = 'button';
    b.onclick = action;
    if (svg) b.innerHTML = icon(svg);
    const span = document.createElement('span');
    span.textContent = label;
    b.appendChild(span);
    return b;
  }
  function selectIcon(value) {
    glyph = value;
    Array.from($('page-icons').children).forEach((b,i) =>
      b.setAttribute('aria-pressed',String(glyphs[i] === value)));
  }
  glyphs.forEach(g => {
    const b = button('',() => selectIcon(g),g);
    b.setAttribute('aria-label',g+' icon');
    $('page-icons').appendChild(b);
  });
  function edit(p) {
    editing = p;
    name.value = p ? p.name : '';
    selectIcon(p ? p.glyph : glyphs[0]);
    $('page-template').hidden = !!p;
    $('page-cancel').hidden = !p;
    $('page-save').textContent = p ? 'Save page' : 'Create page';
    $('deck-sheet').scrollTop = 0;
  }
  function row(list,label,action,remove,svg) {
    const item = document.createElement('div');
    item.className = 'manager-row';
    item.appendChild(button(label,action,svg));
    if (remove) {
      const del = button('×',remove);
      del.setAttribute('aria-label','Remove '+label);
      item.appendChild(del);
    }
    list.appendChild(item);
    return item;
  }
  function update() {
    const pages = $('page-list'), mappings = $('rule-list');
    pages.textContent = mappings.textContent = '';
    source.length = target.length = 0;
    source.add(new Option('Blank · 12 empty buttons',''));
    target.add(new Option('Keep current page',''));
    for (const p of all()) {
      source.add(new Option('Copy '+p.name,p.id));
      target.add(new Option('Open '+p.name,p.id));
    }
    for (const p of custom) {
      const item = row(pages,p.name,() => openPage(p.id),() => {
        const links = rules.filter(r => r.target === p.id).length;
        if (!confirm('Delete “'+p.name+'” and its buttons'+(links?' and '+links+' app rule(s)':'')+'?')) return;
        custom = custom.filter(other => other !== p);
        rules = rules.filter(r => r.target !== p.id);
        changed = changed || !!links;
        save();
        openPage(null);
        edit();
        update();
      },p.glyph);
      item.insertBefore(button('Edit',() => edit(p)),item.lastChild);
    }
    for (const r of rules) {
      const label = r.app+' → '+(r.target ? find(r.target).name : 'Keep current page');
      row(mappings,label,() => {
        chooseApp(r.app);
        $('deck-sheet').scrollTop = 0;
      },() => {
        rules = rules.filter(other => other !== r);
        save();
        changed = true;
        update();
      });
    }
    chooseApp('');
  }
  function showRules(visible) {
    request++;
    detect.disabled = false;
    $('my-pages').hidden = visible;
    $('app-rules').hidden = !visible;
    $('pages-tab').setAttribute('aria-pressed',String(!visible));
    $('rules-tab').setAttribute('aria-pressed',String(visible));
    $('deck-sheet').scrollTop = 0;
    $('rule-status').textContent = $('deck-auto').getAttribute('aria-pressed') === 'true'
      ? 'Auto is on. Focus an app on the laptop, then tap Use active app or type its executable name.'
      : 'Manual is on. Save rules now and tap Manual on the deck to enable Auto when ready.';
  }
  $('manage-pages').insertAdjacentHTML('afterbegin',icon('pages'));
  $('manage-pages').onclick = () => {
    $('deck-monitor').hidden = $('deck-form').hidden = true;
    panel.hidden = $('deck-sheet').hidden = false;
    update();
    edit();
    showRules(false);
    $('pages-done').focus();
  };
  $('pages-tab').onclick = () => showRules(false);
  $('rules-tab').onclick = () => showRules(true);
  $('pages-done').onclick = close;
  $('page-cancel').onclick = () => edit();
  $('page-form').onsubmit = event => {
    event.preventDefault();
    const label = name.value.trim();
    if (!label || all().some(p => p !== editing && p.name.toLowerCase() === label.toLowerCase())) {
      toast('Choose a unique page name');
      return;
    }
    if (!editing) {
      const template = find(source.value);
      const keys = template ? JSON.parse(JSON.stringify(template.keys)) : Array.from({length:12},() => ({id:-3}));
      editing = {id:'p-'+Date.now().toString(36),keys};
      custom.push(editing);
    }
    Object.assign(editing,{name:label,glyph});
    save();
    openPage(editing.id);
  };
  function chooseApp(value) {
    request++;
    detect.disabled = false;
    app.value = value;
    const match = rules.find(r => r.app === normalize(value));
    target.value = match ? match.target : '';
    $('rule-save').textContent = match ? 'Update rule' : 'Save rule';
  }
  only.onchange = () => { changed = true; save(); };
  app.oninput = () => chooseApp(app.value);
  detect.onclick = async () => {
    const ticket = ++request;
    detect.disabled = true;
    try {
      const response = await _authFetch('/api/deck/active-app',{cache:'no-store'});
      const data = response.ok && await response.json();
      if (ticket !== request) return;
      if (!validApp(data.app)) throw Error();
      chooseApp(data.app);
    } catch (_) {
      if (ticket === request) toast('Focus an app on the unlocked laptop or type its name');
    } finally {
      if (ticket === request) detect.disabled = false;
    }
  };
  $('rule-form').onsubmit = event => {
    event.preventDefault();
    if (!validApp(app.value)) { toast('Enter a program name without its path'); return; }
    const key = normalize(app.value);
    const index = rules.findIndex(r => r.app === key);
    if (index < 0 && rules.length >= 100) { toast('Remove a rule before adding another'); return; }
    rules[index < 0 ? rules.length : index] = {app:key,target:target.value};
    changed = true;
    save();
    update();
  };
  function finish() {
    request++;
    panel.hidden = true;
    $('manage-pages').focus();
    const reset = changed;
    changed = false;
    return reset;
  }
  return {all,save,finish,settings:() => ({rules,only:only.checked})};
}
