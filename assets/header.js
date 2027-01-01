/* 공통 상단 메뉴: 휴대폰 메뉴 열고 닫기 */
(() => {
  const btn = document.querySelector('.mh-btn'), nav = document.querySelector('.mh-nav');
  if (!btn || !nav) return;
  const set = (open) => { btn.setAttribute('aria-expanded', String(open)); btn.setAttribute('aria-label', open ? '메뉴 닫기' : '메뉴 열기'); nav.classList.toggle('open', open); };
  btn.addEventListener('click', () => set(btn.getAttribute('aria-expanded') !== 'true'));
  nav.addEventListener('click', e => { if (e.target.closest('a')) set(false); });
  document.addEventListener('click', e => { if (!e.target.closest('.mh')) set(false); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') set(false); });
})();

/* 브라우저가 저장해 둔 예전 화면이면 새 화면으로 한 번만 다시 불러온다. 값은 publish.py가 페이지마다 넣는다 */
(async () => {
  const mine = document.querySelector('.mh[data-build]')?.dataset.build;
  if (!mine || !/^https?:$/.test(location.protocol)) return;
  let touched = false;
  for (const t of ['keydown', 'pointerdown']) addEventListener(t, () => { touched = true; }, { once: true });
  try {
    const r = await fetch(location.href.split('#')[0], { cache: 'no-cache' });
    if (!r.ok) return;
    const now = ((await r.text()).match(/class="mh" data-build="(\w+)"/) || [])[1];
    if (!now || now === mine || touched || sessionStorage.getItem('mh-build') === location.pathname + now) return;
    sessionStorage.setItem('mh-build', location.pathname + now);
    location.reload();
  } catch { /* 확인하지 못하면 그대로 둔다 */ }
})();
