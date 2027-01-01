/* 무역정보(blog/index.html), 공지사항(blog/notice.html), 수출입 사례(blog/cases.html), 제품 정보(blog/products.html) 목록 — blog/posts.json 하나만 읽어 그립니다. */
(() => {
  'use strict';
  // 페이지별 [탭 이름, 탭에 넣을 분류]. 첫 번째 탭이 처음 열리고, 탭이 하나면 탭 줄을 숨깁니다.
  const PAGES = {
    info: { file: 'index.html', tabs: [['무역정보', ['무역정보']]] },
    notice: { file: 'notice.html', tabs: [['공지사항', ['공지']]] },
    cases: { file: 'cases.html', tabs: [['전체', ['수출 사례', '수입 사례']], ['수출 사례', ['수출 사례']], ['수입 사례', ['수입 사례']]] },
    products: { file: 'products.html', tabs: [['전체', ['제품 정보']], ...['분말·특수소재', '재봉사·부자재', '가죽·신발', '배관·설비', '생활·포장재'].map(g => [g, ['제품 정보'], g])] }   // 세 번째 값은 품목 묶음(원고 머리말의 group)
  };
  const TABS = PAGES[document.body.dataset.section].tabs;
  const inTab = (p, t) => t[1].includes(p.category) && (!t[2] || p.group === t[2]);
  const catsOf = (tabs) => [...new Set(tabs.flatMap(t => t[1]))];
  const CATEGORIES = catsOf(Object.values(PAGES).flatMap(p => p.tabs)), HERE = catsOf(TABS);
  const LEGACY = { '무역 실무': '무역정보', '무역 정보': '무역정보', '제품 공급': '제품 정보' };          // 이전 분류명 자동 변환
  const PAGE = 20;                                      // 한 번에 보여줄 개수

  const blogRoot = new URL('./', document.currentScript.src.replace(/assets\/insight\.js.*$/, 'blog/'));
  const $ = (s) => document.querySelector(s);
  const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };
  const arrowSvg = () => { const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); s.setAttribute('viewBox', '0 0 24 24'); s.setAttribute('class', 'ins-arrow'); s.setAttribute('aria-hidden', 'true'); s.innerHTML = '<path d="M7 17 17 7M8 7h9v9"/>'; return s; };

  const state = { posts: [], cat: TABS[0][0], q: '', shown: PAGE };

  function safeUrl(v) {
    const raw = String(v || '').trim(); if (!raw) return null;
    try { const u = new URL(raw.replace(/^blog\//, ''), blogRoot); return /^https?:$/.test(u.protocol) ? u.href : null; } catch { return null; }
  }
  function order(d) { const m = String(d || '').match(/^(\d{4})[.\/-](\d{1,2})[.\/-](\d{1,2})/); return m ? Date.UTC(+m[1], +m[2] - 1, +m[3]) : 0; }
  function normCat(c) { c = String(c || '').trim(); c = LEGACY[c] || c; return CATEGORIES.includes(c) ? c : '무역정보'; }

  function thumb(post) {
    const box = el('span', 'ins-thumb');
    const src = safeUrl(post.thumbnail);
    const fallback = () => { box.className = 'ins-thumb placeholder'; box.replaceChildren(); const t = el('span'); t.append(el('b', '', 'METAS'), document.createTextNode(post.category)); box.append(t); };
    if (!src) { fallback(); return box; }
    const img = el('img'); img.alt = ''; img.loading = 'lazy'; img.decoding = 'async';
    img.addEventListener('error', fallback, { once: true }); img.src = src; box.append(img); return box;
  }
  function meta(post) { const m = el('div'); m.append(el('span', 'ins-cat', post.category)); if (post.date) m.append(el('span', 'ins-date', post.dateText || post.date)); return m; }

  /* 2. 주요 글: featured:true 글 우선, 없으면 최신순으로 최대 3개 */
  function renderFeatured() {
    const box = $('#insFeatured'); const sec = $('#insFeaturedSection'); if (!sec) return;
    const first3 = state.posts.filter(p => TABS[0][1].includes(p.category));
    const picks = [...first3.filter(p => p.featured), ...first3.filter(p => !p.featured)].slice(0, 3);
    if (!picks.length) { sec.hidden = true; return; }
    sec.hidden = false;
    const [first, ...rest] = picks;
    const main = el('a', 'ins-feat-main'); main.href = first.href;
    const body = el('div'); body.append(meta(first), el('h3', '', first.title));
    if (first.excerpt) body.append(el('p', '', first.excerpt));
    body.append(el('span', 'ins-go', '자세히 보기 →'));
    main.append(body, thumb(first));
    const nodes = [main];
    if (rest.length) {
      const side = el('div', 'ins-feat-side');
      rest.forEach(p => { const a = el('a', 'ins-feat-sub'); a.href = p.href; const b = el('div'); b.append(meta(p), el('h3', '', p.title)); if (p.excerpt) b.append(el('p', '', p.excerpt)); a.append(thumb(p), b); side.append(a); });
      nodes.push(side);
    }
    box.classList.toggle('single', !rest.length);
    box.replaceChildren(...nodes);
  }

  /* 3. 전체 게시글 */
  function renderTabs() {
    const tabs = $('#insTabs'); tabs.replaceChildren(); tabs.hidden = TABS.length < 2; if (tabs.hidden) return;
    TABS.forEach((t) => {
      const c = t[0], n = state.posts.filter(p => inTab(p, t)).length;
      if (!n) return;                                   // 글이 없는 탭은 숨긴다
      const li = el('li'); const b = el('button', '', c); b.type = 'button'; b.setAttribute('role', 'tab');
      b.setAttribute('aria-selected', String(state.cat === c)); b.append(el('small', '', String(n)));
      b.addEventListener('click', () => { state.cat = c; state.shown = PAGE; syncUrl(); renderTabs(); renderList(); });
      li.append(b); tabs.append(li);
    });
  }
  function filtered() {
    const q = state.q.trim().toLowerCase();
    // 검색할 때는 탭과 상관없이 두 페이지의 모든 글에서 찾는다
    if (q) return state.posts.filter(p => [p.title, p.excerpt, p.category, ...(p.tags || [])].join(' ').toLowerCase().includes(q));
    const tab = TABS.find(t => t[0] === state.cat);
    return state.posts.filter(p => inTab(p, tab));
  }
  function renderList() {
    const list = $('#insList'); const items = filtered(); const pager = $('#insPager');
    $('#insResultCount').textContent = items.length + '개';
    if (!items.length) {
      const msg = el('li', 'ins-empty');
      if (state.q) msg.textContent = `'${state.q}'에 해당하는 글이 없습니다.`;
      else { msg.append(document.createTextNode(`${state.cat} 카테고리에 아직 등록된 글이 없습니다. `)); const a = el('a', '', '거래 문의하기'); a.href = '../inquiry.html'; msg.append(a); }
      list.replaceChildren(msg); pager.hidden = true; return;
    }
    list.replaceChildren(...items.slice(0, state.shown).map(p => {
      const li = el('li', 'ins-row'); const a = el('a'); a.href = p.href;
      const b = el('div'); b.append(meta(p), el('h3', '', p.title)); if (p.excerpt) b.append(el('p', '', p.excerpt));
      a.append(thumb(p), b, arrowSvg()); li.append(a); return li;
    }));
    pager.hidden = items.length <= state.shown;
  }
  function syncUrl() {
    const u = new URL(location.href);
    state.cat === TABS[0][0] ? u.searchParams.delete('c') : u.searchParams.set('c', state.cat);
    history.replaceState(null, '', u);
  }

  // 예전 주소(index.html?c=수입 사례 등)로 들어오면 그 분류가 있는 페이지로 보낸다
  let wanted = new URL(location.href).searchParams.get('c'); wanted = LEGACY[wanted] || wanted;
  if (wanted && CATEGORIES.includes(wanted) && !HERE.includes(wanted)) {
    const page = Object.values(PAGES).find(p => catsOf(p.tabs).includes(wanted));
    location.replace(new URL(page.file + '?c=' + encodeURIComponent(wanted), blogRoot)); return;
  }

  async function load() {
    try {
      const r = await fetch(new URL('posts.json', blogRoot), { cache: 'no-store' });
      if (!r.ok) throw new Error('HTTP ' + r.status);
      const data = await r.json(); const seen = new Set();
      state.posts = (Array.isArray(data) ? data : [])
        .filter(p => p && typeof p.title === 'string' && p.title.trim() && p.published !== false && !p.draft)
        .map(p => ({ ...p, category: normCat(p.category), href: safeUrl(p.url) }))
        .filter(p => p.href && !seen.has(p.href) && seen.add(p.href))
        .sort((a, b) => order(b.date) - order(a.date) || (b.category === '공지') - (a.category === '공지') || !!b.featured - !!a.featured);
    } catch (e) {
      $('#insList').replaceChildren(el('li', 'ins-empty', '게시글을 불러오지 못했습니다. 잠시 후 다시 확인해 주세요.'));
      return;
    }
    const here = state.posts.filter(p => HERE.includes(p.category)).length;
    $('#insTotal').textContent = here;
    $('#insAllCount').textContent = here + '개';
    if (wanted) { const t = TABS.find(x => x[0] === wanted) || TABS.find(x => x[1].includes(wanted)); if (t) state.cat = t[0]; }
    renderFeatured(); renderTabs(); renderList();
  }

  $('#insSearch').addEventListener('input', e => { state.q = e.target.value; state.shown = PAGE; renderList(); });
  $('#insMore').addEventListener('click', () => { state.shown += PAGE; renderList(); });
  load();
})();
