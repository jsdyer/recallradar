// Keep typed searches on this page. The server only receives a fixed snapshot request.
const $ = id => document.getElementById(id);
const clean = text => text.toLowerCase().normalize('NFKD').replace(/[\p{M}'’]/gu, '').replace(/[^\p{L}\d]+/gu, ' ').trim();
const number = n => n.toLocaleString('en-CA');
const batch = 12;
let issue = '', limit = batch, rows;

function element(tag, text) {
  const el = document.createElement(tag);
  el.textContent = text;
  return el;
}

function drawIssues(filtered) {
  const counts = new Map();
  for (const row of filtered) for (const key of row.issues) {
    counts.set(key, (counts.get(key) || 0) + 1);
  }
  const top = [...counts].sort((a,b) => b[1] - a[1] || a[0].localeCompare(b[0])).slice(0,4);
  $('issues').replaceChildren();
  for (const [key,count] of top) {
    const button = element('button', '');
    button.dataset.issue = key;
    button.setAttribute('aria-pressed', String(key === issue));
    const bar = document.createElement('span');
    bar.className = 'issue-bar';
    bar.style.width = (100 * count / filtered.length) + '%';
    button.append(element('span',key), element('strong',number(count)),bar);
    $('issues').append(button);
  }
  $('issues').closest('details').hidden = !top.length;
}

function render() {
  const matches = rows.filter(row => !issue || row.issues.has(issue));
  const shown = matches.slice(0,limit);
  const selected = [$('updated-year').value,$('archived').checked && 'Archives included'].filter(Boolean);
  $('topic-filter-note').textContent = selected.length ? ' · ' + selected.join(' · ') : '';
  $('clear').hidden = !($('term').value || selected.length || issue);
  $('matches').textContent = (issue ? issue + ' · ' : '') +
    (shown.length ? 'Showing ' + number(shown.length) + ' of ' + number(matches.length) + ' notices by last update.'
      : 'No matches in this selection. Try all years, fewer words, archived notices or the federal database.');
  $('notices').replaceChildren(...shown.map(row => {
    const item = element('li','');
    item.className = 'topic-item';
    const link = element('a',row.title);
    link.href = row.url;
    link.className = 'topic-source';
    const facts = element('p','');
    facts.className = 'notice-facts';
    if (row.archived) facts.append(element('strong','Archived'));
    if (row.issue) facts.append(element('strong',row.issue));
    if (row.updated) facts.append(element('span','Updated ' + row.updated));
    if (row.id) {
      const record = element('a','Details');
      record.className = 'record-link';
      record.href = $('notices').dataset.base + '#notice-' + encodeURIComponent(row.id);
      record.setAttribute('aria-label','Details for ' + row.title);
      facts.append(record);
    }
    item.append(link, facts);
    if (row.product && clean(row.product) !== clean(row.title)) item.append(element('p',row.product));
    return item;
  }));
  $('more').hidden = shown.length === matches.length;
}

async function start() {
  const response = await fetch('./notices.json');
  if (!response.ok) throw Error('Snapshot unavailable');
  const all = (await response.json()).map(row => ({
    ...row, text:clean([row.title,row.issue,row.product,row.category].join(' ')),
    issues:new Set(row.issue.split(' - ').map(v => v.trim()).filter(Boolean))
  }));
  const yearOf = row => /^\d{4}/.exec(row.updated || '')?.[0] || '';
  const year = $('updated-year');
  for (const value of [...new Set(all.map(yearOf))].filter(Boolean).sort().reverse()) {
    year.add(new Option(value,value));
  }
  function filter() {
    const words = clean($('term').value).split(' ').filter(Boolean);
    rows = all.filter(row => (!year.value || yearOf(row) === year.value) && ($('archived').checked || !row.archived) && words.every(w => row.text.includes(w)));
    issue = '';
    limit = batch;
    drawIssues(rows);
    render();
  }
  $('term').oninput = $('archived').onchange = year.onchange = filter;
  $('topic-search').onsubmit = event => {
    event.preventDefault();
    $('term').blur();
    $('topic-filters').open = $('issue-chart').open = false;
    limit = batch;
    render();
  };
  $('clear').onclick = () => {
    $('term').value = '';
    year.value = '';
    $('archived').checked = false;
    filter();
    $('term').focus();
  };
  $('issues').onclick = event => {
    const button = event.target.closest('button');
    if (!button) return;
    issue = issue === button.dataset.issue ? '' : button.dataset.issue;
    for (const b of $('issues').children) b.setAttribute('aria-pressed',String(b.dataset.issue === issue));
    limit = batch;
    render();
  };
  $('more').onclick = () => {
    const first = limit;
    limit += batch;
    render();
    $('notices').children[first].querySelector('a').focus();
  };
  filter();
  $('scope').hidden = true;
  $('topic-controls').hidden = false;
}
start().catch(() => {
  $('matches').textContent = 'Filtering is unavailable. Use the links below or search the federal database.';
});
