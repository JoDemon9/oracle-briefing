/* The independent Wire can be late even when a new edition has arrived. */
(() => {
  'use strict';
  const byId = id => document.getElementById(id);
  const drawer = byId('wireDrawerModal');
  const ticker = byId('liveWireTicker');
  const list = byId('wireDrawerContent');
  const initial = byId('initialWireData');
  const zone = new Intl.DateTimeFormat('el-GR', {
    timeZone:'Asia/Nicosia', day:'2-digit', month:'2-digit', year:'numeric',
    hour:'2-digit', minute:'2-digit', hourCycle:'h23'
  });
  const raw = 'https://raw.githubusercontent.com/JoDemon9/oracle-briefing/main/docs/';
  let items = [], index = 0, health, saved = true, attempted = 0, pending = false;
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  const pause = byId('wirePause');
  let paused = false;
  pause.addEventListener('click', () => {
    paused = !paused;
    pause.textContent = paused ? 'Συνέχεια εναλλαγής' : 'Παύση εναλλαγής';
  });
  const showPause = () => { pause.hidden = motion.matches || items.length < 2; };
  motion.addEventListener('change',showPause);
  let invoker;

  function status() {
    const when = Date.parse(health?.last_success_at);
    let text = 'Ροή · Άγνωστη ώρα συλλογής';
    if (Number.isFinite(when) && when <= Date.now() + 300000) {
      text = 'Τελευταία επιτυχής συλλογή ' + zone.format(when) + ' Κύπρου';
      if (Date.now() - when > 90 * 60000) text += ' · καθυστερημένη ενημέρωση';
      if (health.status === 'failed') text += ' · η τελευταία προσπάθεια απέτυχε';
      else if (health.status === 'degraded') text += ' · μερική κάλυψη';
    }
    if (!items.length) text += ' · μη διαθέσιμοι τίτλοι';
    else if (saved) text += ' · αποθηκευμένοι τίτλοι';
    for (const id of ['wireHealth','drawerStatus']) {
      const node = byId(id);
      if (node.textContent !== text) node.textContent = text;
    }
  }

  function link(item) {
    const a = document.createElement('a');
    a.href = item.link;
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
    a.textContent = item.title;
    a.className = 'font-bold hover:underline block leading-snug';
    return a;
  }

  function credit(item) {
    const at = Date.parse(item.published_at);
    const date = Number.isFinite(at) ? zone.format(at) + ' Κύπρου' : item.time_str || 'Άγνωστη ώρα';
    return (item.source || 'Πηγή') + ' · ' + date;
  }

  function renderTicker() {
    const item = items[index];
    if (!item) {
      ticker.textContent = 'Δεν υπάρχουν διαθέσιμοι τίτλοι.';
      return;
    }
    ticker.replaceChildren(credit(item), link(item));
  }

  function renderList() {
    list.replaceChildren();
    for (const item of items) {
      const row = document.createElement('div');
      row.className = 'border rounded-lg text-xs';
      const summary = document.createElement('p');
      summary.textContent = item.snippet || '';
      row.append(credit(item),link(item),summary);
      list.append(row);
    }
  }

  function use(data, fallback) {
    if (!Array.isArray(data)) return false;
    const valid = data.filter(item => {
      if (!item || typeof item.title !== 'string' || !item.title.trim()) return false;
      try {
        const url = new URL(item.link);
        return ['http:', 'https:'].includes(url.protocol) && !url.username && !url.password;
      } catch { return false; }
    });
    if (!valid.length) return false;
    // Older saved feeds may include multiple headlines for one publisher URL.
    const seen = new Set();
    const published = item => Date.parse(item.published_at) || 0;
    const collected = item => Date.parse(item.retrieved_at) || 0;
    items = valid.sort((a,b) => published(b)-published(a) || collected(b)-collected(a)).filter(item => {
      const key = JSON.stringify([item.source,item.link]);
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
    showPause();
    saved = fallback;
    index = 0;
    if (!ticker.contains(document.activeElement)) renderTicker();
    if (!drawer.open || !list.contains(document.activeElement)) renderList();
    return true;
  }

  for (const id of ['openWireDrawerBtn','openWireDrawerBtnNav']) {
    const button = byId(id);
    button.setAttribute('aria-haspopup','dialog');
    button.setAttribute('aria-controls',drawer.id);
    button.addEventListener('click', () => {
      invoker = button;
      renderList();
      drawer.showModal();
      byId('closeWireDrawerBtn').focus();
    });
  }
  byId('closeWireDrawerBtn').addEventListener('click', () => drawer.close());
  drawer.addEventListener('close', () => invoker?.focus());
  drawer.addEventListener('click', e => {
    if (e.target === drawer && e.clientX < drawer.getBoundingClientRect().left) drawer.close();
  });
  setInterval(() => {
    if (paused || document.hidden || motion.matches || drawer.open || items.length < 2 ||
        ticker.matches(':hover,:focus-within')) return;
    index = (index + 1) % Math.min(items.length, 15);
    renderTicker();
  }, 6000);

  async function get(url) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 6000);
    try {
      const result = await fetch(url, {cache:'no-store',signal:controller.signal});
      if (result.ok) return await result.json();
    } catch { /* Leave the last readable view intact. */ }
    finally { clearTimeout(timeout); }
  }

  async function refresh() {
    if (document.hidden || pending || Date.now() - attempted < 30 * 60000) return;
    attempted = Date.now();
    pending = true;
    try {
      const [report, news] = await Promise.all([get(raw+'wire-health.json'),get(raw+'live-wire.json')]);
      health = report;
      if (!use(news, false) && !use(await get('live-wire.json'), true)) saved = true;
      status();
    } finally { pending = false; }
  }

  try { use(JSON.parse(initial.textContent), true); } catch { /* Empty archive. */ }
  renderTicker();
  status();
  refresh();
  function revisit() {
    if (!document.hidden) { status(); refresh(); }
  }
  document.addEventListener('visibilitychange',revisit);
  setInterval(revisit,60000);
})();
