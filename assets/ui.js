(() => {
  'use strict';

  const TOPICS = [
    {href:'topics/ao.html',        ic:'🌀', t:'북극진동과 한파',        d:'북극진동 지수를 바꾸며 제트기류와 찬 공기의 남하를 관찰합니다.', sub:'과학 · 날씨와 기후', lat:70, lon:100},
    {href:'topics/plates.html',    ic:'🧩', t:'대륙 이동과 판 구조론',  d:'2억 년 전부터 지금까지 대륙이 움직인 모습과 판의 경계를 봅니다.', sub:'과학 · 지구계', lat:0, lon:160},
    {href:'topics/seasons.html',   ic:'☀️', t:'계절이 생기는 이유',     d:'지구 자전축의 기울기와 공전 위치에 따라 낮 길이와 태양 고도가 어떻게 바뀌는지 봅니다.', sub:'과학 · 태양계', lat:23, lon:127},
    {href:'topics/timezones.html', ic:'🕒', t:'시차와 날짜변경선',      d:'경도와 시간의 관계, 날짜변경선을 넘을 때 날짜가 바뀌는 원리를 봅니다.', sub:'사회 · 지리', lat:10, lon:180},
    {href:'topics/routes.html',    ic:'🚢', t:'북극항로와 수에즈 항로', d:'부산에서 유럽까지 두 항로의 길이와 지나는 곳을 비교합니다.', sub:'사회 · 지리', lat:60, lon:70},
    {href:'topics/population.html',ic:'🏙️', t:'세계 인구와 도시 분포',  d:'밤의 불빛과 대도시 인구로 사람들이 어디에 모여 사는지 봅니다.', sub:'사회 · 지리', lat:25, lon:90},
    {href:'topics/sealevel.html',  ic:'🌊', t:'해수면 상승과 빙하 감소', d:'해수면이 오르면 어느 해안이 잠기는지, 빙하가 얼마나 녹으면 그렇게 되는지 봅니다.', sub:'과학 · 기후 변화', lat:25, lon:95}
  ];

  const narrow = matchMedia('(max-width: 820px)');
  let frameBounds;

  function frame(camera, width, height, offsetX) {
    const view = frameBounds;
    camera.zoom = view?.zoom ?? 1;
    camera.setViewOffset(width, height, view?.x ?? (narrow.matches ? 0 : width * offsetX),
      view?.y ?? 0, width, height);
  }

  window.GlobeUI = { topics: TOPICS, frame };

  function read(key) {
    try { return localStorage.getItem(key); } catch { return null; }
  }

  function write(key, value) {
    try { localStorage.setItem(key, value); } catch { /* Storage can be disabled for local files. */ }
  }

  function element(tag, className, text) {
    const node = document.createElement(tag);
    node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  function button(text, className = '') {
    const node = element('button', className, text);
    node.type = 'button';
    return node;
  }

  function init() {
    const root = document.documentElement;
    const body = document.body;
    const canvas = document.getElementById('gl');
    const title = document.getElementById('title');
    const home = document.querySelector('.intro');
    const toolbar = element('div', 'ui-toolbar');
    toolbar.setAttribute('role', 'group');
    toolbar.setAttribute('aria-label', '화면 도구');
    const spin = document.querySelector('.g-spin');
    if (spin) toolbar.append(spin);
    const spinObserver = new MutationObserver(records => {
      for (const record of records) syncSpinButton(record.target);
    });
    for (const control of document.querySelectorAll('button#spin, button.g-spin')) {
      syncSpinButton(control);
      spinObserver.observe(control, { attributes: true, attributeFilter: ['class'] });
    }

    const textSize = button('A+');
    textSize.setAttribute('aria-label', '글자 크게');
    textSize.title = '글자 크게';
    function setTextSize(large) {
      root.classList.toggle('large-text', large);
      textSize.setAttribute('aria-pressed', String(large));
    }
    setTextSize(read('globe-ui:text') === 'large');
    textSize.onclick = () => {
      const large = !root.classList.contains('large-text');
      setTextSize(large);
      write('globe-ui:text', large ? 'large' : 'normal');
    };
    toolbar.append(textSize);
    body.append(toolbar);
    const copyright = element('div', 'ui-copyright', 'ⓒ 해냄에듀');
    if (home) {
      home.querySelector('.wrap').append(copyright);
      initHome(home, toolbar);
    }
    if (title) initTopic(title, toolbar, canvas, copyright);
  }

  function syncSpinButton(control) {
    const enabled = control.classList.contains('on');
    const value = String(enabled);
    if (control.getAttribute('aria-pressed') !== value) control.setAttribute('aria-pressed', value);
    if (control.id === 'spin') {
      const label = enabled ? '⏸ 회전 멈추기' : '▶ 자동 회전';
      if (control.textContent !== label) control.textContent = label;
    }
  }

  function viewportFrame(top, bottom) {
    const available = Math.max(1, bottom - top);
    return {
      x: 0,
      y: (innerHeight - top - bottom) / 2,
      zoom: Math.min(1, available / innerHeight * 1.1, innerWidth / innerHeight * 1.15)
    };
  }

  function updateFrame(bounds) {
    if (frameBounds?.x === bounds?.x && frameBounds?.y === bounds?.y &&
        frameBounds?.zoom === bounds?.zoom) return;
    frameBounds = bounds;
    window.dispatchEvent(new Event('globe-layout'));
  }

  function initHome(home, toolbar) {
    function layout() {
      const previewHeight = home.getBoundingClientRect().top;
      updateFrame(narrow.matches ? viewportFrame(toolbar.getBoundingClientRect().bottom + 6, previewHeight - 12) : undefined);
    }
    const observer = new ResizeObserver(layout);
    observer.observe(home);
    observer.observe(toolbar);
    window.addEventListener('resize', layout);
    layout();
  }

  function initTopic(title, toolbar, canvas, copyright) {
    const page = location.pathname.split('/').pop();
    const prefix = 'globe-ui:' + page + ':';
    const body = document.body;
    const modal = document.getElementById('modal');
    const ctrl = document.getElementById('ctrl');
    const info = document.getElementById('info');
    const dock = element('div', 'ui-dock');
    dock.append(makePanel(ctrl, '조작판'), makePanel(info, '설명'));
    body.append(dock);
    ctrl.setAttribute('aria-label', '조작판 내용');
    info.setAttribute('aria-label', '설명 내용');
    for (const content of [ctrl, info]) {
      content.setAttribute('role', 'region');
      content.tabIndex = 0;
    }

    const size = button('↕', 'ui-sheet-size');
    dock.append(size, copyright);
    size.onclick = () => {
      const tall = dock.classList.toggle('ui-dock-tall');
      syncSheetSize(tall);
      write(prefix + 'sheet-tall', tall ? '1' : '0');
    };
    function syncSheetSize(tall) {
      dock.classList.toggle('ui-dock-tall', tall);
      const label = tall ? '아래 패널 높이 줄이기' : '아래 패널 높이 늘리기';
      size.setAttribute('aria-label', label);
      size.title = label;
    }
    syncSheetSize(read(prefix + 'sheet-tall') === '1');

    const ctrlToggle = dock.querySelector('[aria-controls="ctrl"]');
    const infoToggle = dock.querySelector('[aria-controls="info"]');
    const heading = title.querySelector('h1');
    const why = document.getElementById('why');
    const titleText = title.querySelector('p');
    titleText.id = 'ui-title-text';
    const titleToggle = button('', 'ui-title-toggle');
    titleToggle.setAttribute('aria-controls', titleText.id);
    why.removeAttribute('style');
    why.classList.add('primary');
    why.setAttribute('aria-haspopup', 'dialog');
    why.setAttribute('aria-controls', modal.id);
    title.insertBefore(titleToggle, heading);

    const topics = element('select', 'ui-topics');
    topics.setAttribute('aria-label', '다른 주제로 이동');
    topics.append(new Option('다른 주제', '', true, true));
    for (const topic of TOPICS) {
      const option = new Option(topic.t, '../' + topic.href);
      option.disabled = topic.href.endsWith('/' + page);
      topics.append(option);
    }
    topics.onchange = () => { if (topics.value) location.href = topics.value; };
    window.addEventListener('pageshow', () => { topics.selectedIndex = 0; });
    toolbar.prepend(topics);

    const help = button('?');
    help.setAttribute('aria-label', '지구본 조작 안내');
    help.title = '지구본 조작 안내';
    const guide = element('aside', 'ui-guide panel');
    guide.id = 'ui-guide';
    guide.hidden = true;
    guide.setAttribute('role', 'status');
    guide.append(element('strong', '', '지구본 조작 안내'),
      element('p', '', '끌어서 돌리기 · 휠 또는 두 손가락으로 확대·축소 · 더블클릭으로 원래 크기 · 위쪽 버튼으로 회전 멈추기'));
    help.setAttribute('aria-controls', guide.id);
    help.setAttribute('aria-expanded', 'false');
    body.append(guide);
    let guideTimer;
    function showGuide(show) {
      clearTimeout(guideTimer);
      guide.hidden = !show;
      help.setAttribute('aria-expanded', String(show));
      if (show) guideTimer = setTimeout(() => showGuide(false), 8500);
    }
    help.onclick = () => showGuide(guide.hidden);
    for (const event of ['pointerdown', 'wheel', 'dblclick']) {
      canvas.addEventListener(event, () => showGuide(false), { passive: true });
    }
    toolbar.querySelector('.g-spin')?.addEventListener('click', () => showGuide(false));
    if (!read(prefix + 'visited')) {
      write(prefix + 'visited', '1');
      showGuide(true);
    }

    const present = button('⛶', 'ui-present');
    const presentLabel = element('span', '', '화면 넓게');
    present.append(presentLabel);
    present.title = '화면 넓게 (발표 모드, P)';
    present.setAttribute('aria-label', '화면 넓게 (발표 모드)');
    present.setAttribute('aria-pressed', 'false');
    present.setAttribute('aria-keyshortcuts', 'P Escape');
    toolbar.append(help, present);
    let presenting = false;
    let previousFocus;
    function setPresentation(active) {
      if (active) previousFocus = document.activeElement;
      presenting = active;
      showGuide(false);
      body.classList.toggle('ui-presenting', active);
      present.setAttribute('aria-pressed', String(active));
      presentLabel.textContent = active ? '발표 모드 끝내기' : '화면 넓게';
      present.title = active ? '발표 모드 끝내기 (Esc)' : '화면 넓게 (발표 모드, P)';
      renderPanels();
      if (active) present.focus();
      else if (previousFocus instanceof HTMLElement && previousFocus.getClientRects().length) previousFocus.focus();
    }
    present.onclick = () => setPresentation(!presenting);

    const desktop = {
      title: read(prefix + 'title') !== '0',
      ctrl: read(prefix + 'ctrl') !== '0',
      info: read(prefix + 'info') !== '0'
    };
    let mobileTitle = read(prefix + 'mobile-title') === '1';
    let sheet = read(prefix + 'sheet') ?? 'ctrl';

    function togglePanel(content, control, open) {
      content.hidden = !open;
      control.setAttribute('aria-expanded', String(open));
      control.parentElement.classList.toggle('ui-panel-open', open);
    }

    function renderPanels() {
      const mobile = narrow.matches;
      const titleOpen = mobile ? mobileTitle : desktop.title;
      title.classList.toggle('ui-title-folded', !mobile && !titleOpen);
      titleText.hidden = !titleOpen;
      titleToggle.textContent = titleOpen ? '−' : '+';
      titleToggle.title = titleOpen ? '제목 설명 접기' : '제목 설명 펼치기';
      titleToggle.setAttribute('aria-label', titleToggle.title);
      titleToggle.setAttribute('aria-expanded', String(titleOpen));
      togglePanel(ctrl, ctrlToggle, mobile ? sheet === 'ctrl' : desktop.ctrl);
      togglePanel(info, infoToggle, mobile ? sheet === 'info' : desktop.info);
      size.hidden = !mobile || sheet === 'closed';
      const currentTitleToggle = mobile ? toolbar : title;
      if (titleToggle.parentElement !== currentTitleToggle) {
        if (mobile) toolbar.insertBefore(titleToggle, toolbar.querySelector('[aria-label="글자 크게"]'));
        else title.insertBefore(titleToggle, heading);
      }
      layout();
    }

    titleToggle.onclick = () => {
      if (narrow.matches) {
        mobileTitle = !mobileTitle;
        write(prefix + 'mobile-title', mobileTitle ? '1' : '0');
      } else {
        desktop.title = !desktop.title;
        write(prefix + 'title', desktop.title ? '1' : '0');
      }
      renderPanels();
    };

    function setPanel(id, forceOpen = false) {
      if (narrow.matches) {
        sheet = sheet === id && !forceOpen ? 'closed' : id;
        write(prefix + 'sheet', sheet);
      } else {
        desktop[id] = forceOpen || !desktop[id];
        write(prefix + id, desktop[id] ? '1' : '0');
      }
      renderPanels();
    }
    ctrlToggle.onclick = () => setPanel('ctrl');
    infoToggle.onclick = () => setPanel('info');
    makeSections(ctrl, page);
    installControls(ctrl, modal, toolbar, page);
    installRows(ctrl);
    installModal(modal, why);
    if (page === 'routes.html') {
      document.getElementById('mFlatBtn').addEventListener('click', () => {
        setPanel('ctrl', true);
        document.getElementById('mini').closest('details').open = true;
      }, true);
    }

    document.addEventListener('keydown', event => {
      if (modal.classList.contains('open')) return;
      if (event.key === 'Escape' && presenting) setPresentation(false);
      if (event.key === 'Escape' && !guide.hidden) showGuide(false);
      if (event.key.toLowerCase() !== 'p' || event.repeat || event.altKey || event.ctrlKey || event.metaKey ||
          event.target.closest('input,select,textarea,[contenteditable]')) return;
      event.preventDefault();
      setPresentation(!presenting);
    }, true);

    function layout() {
      body.style.setProperty('--ui-title-bottom', title.getBoundingClientRect().bottom + 'px');
      const top = toolbar.getBoundingClientRect().bottom;
      body.style.setProperty('--ui-toolbar-bottom', top + 'px');
      if (presenting) {
        updateFrame({ x: 0, y: 0, zoom: Math.min(1.18, innerWidth / innerHeight * 1.18) });
      } else if (narrow.matches) {
        updateFrame(viewportFrame(top + 8, dock.getBoundingClientRect().top - 8));
      } else if (desktop.ctrl) {
        const right = ctrl.parentElement.getBoundingClientRect().left;
        updateFrame({ x: (innerWidth - right) / 2, y: 0, zoom: 1 });
      } else {
        updateFrame({ x: 0, y: 0, zoom: 1 });
      }
    }
    const observer = new ResizeObserver(layout);
    for (const node of [title, toolbar, dock, ctrl.parentElement]) observer.observe(node);
    narrow.addEventListener('change', renderPanels);
    window.addEventListener('resize', layout);
    renderPanels();
  }

  function makePanel(content, label) {
    const panel = element('section', 'panel ui-side');
    panel.id = content.id + '-panel';
    const toggle = button(label, 'ui-panel-toggle');
    toggle.setAttribute('aria-controls', content.id);
    content.classList.remove('panel');
    panel.append(toggle, content);
    return panel;
  }

  function makeSections(ctrl, page) {
    const openSections = {
      'population.html': [1],
      'routes.html': [1],
      'timezones.html': [1]
    };
    Array.from(ctrl.querySelectorAll(':scope > h2')).forEach((heading, index) => {
      const section = element('details', 'ui-section');
      const summary = element('summary', '');
      const content = element('div', 'ui-section-body');
      section.open = index === 0 || (openSections[page] ?? []).includes(index);
      heading.before(section);
      let sibling = heading.nextSibling;
      while (sibling && sibling.nodeName !== 'H2') {
        const next = sibling.nextSibling;
        content.append(sibling);
        sibling = next;
      }
      summary.append(heading);
      section.append(summary, content);
    });
  }

  function installControls(ctrl, modal, toolbar, page) {
    const toggleSelectors = [
      '#auto', '#altBtn', '#play', '#playF', '#playB', '#dayPlay',
      '#follow', '#med', '[data-follow]', '[data-s]', '[data-k]'
    ];
    if (page === 'ao.html') toggleSelectors.push('#time');
    if (page !== 'plates.html') toggleSelectors.push('[data-t]');
    if (page === '_template.html') toggleSelectors.push('#ctrl .row button:not(#spin,.g-spin)');
    const toggleSelector = toggleSelectors.join(',');
    const selections = 'button[data-rate],button[data-m],button[data-y],button[data-mm],#dayBtn,#nightBtn';

    function styleControl(control) {
      if (control.matches(toggleSelector)) {
        if (!control.classList.contains('ui-toggle')) control.classList.add('ui-toggle');
        const value = String(control.classList.contains('on'));
        if (control.getAttribute('aria-pressed') !== value) control.setAttribute('aria-pressed', value);
      } else if (!control.classList.contains('ui-choice') && (
        (page !== 'sealevel.html' && control.matches(selections)) ||
        (page === 'plates.html' && control.matches('[data-t],[data-v]')) ||
        (page === 'seasons.html' && control.matches('[data-tilt]'))
      )) {
        control.classList.add('ui-choice');
      }
    }

    const observer = new MutationObserver(records => {
      for (const record of records) {
        if (record.target instanceof HTMLButtonElement) styleControl(record.target);
      }
    });
    for (const node of [ctrl, modal, toolbar]) {
      node.querySelectorAll('button').forEach(styleControl);
      observer.observe(node, { attributes: true, subtree: true, attributeFilter: ['class'] });
    }

    const labels = {
      ao: '북극진동 지수', hScale: '인구 막대 높이', lScale: '밤 불빛 밝기', kn: '배의 속력(노트)',
      rise: '해수면 상승량', mG: '그린란드 빙상 녹은 비율', mA: '남극 빙상 녹은 비율',
      mM: '산악 빙하 녹은 비율', doy: '날짜', kst: '한국 시각', tilt: '자전축 기울기',
      date: 'UTC 날짜', slider: '세계 표준시 시각', ca: '시차 계산 기준 도시',
      cb: '시차 계산 비교 도시', ch: '기준 도시 시각'
    };
    ctrl.querySelectorAll('input,select').forEach(control => {
      const label = labels[control.id] || control.title;
      if (label && !control.hasAttribute('aria-label')) control.setAttribute('aria-label', label);
    });
  }

  function installRows(ctrl) {
    const selector = 'tr.click, #temps tr[data-i]';
    let lastRow;
    const focusTracker = event => {
      const row = event.target.closest(selector);
      const host = row?.closest('#cityT,#topTbl,#contTbl,#cityTbl,#tbl,#marks,#cities,#lat,#temps');
      lastRow = host ? { row, host, index: row.sectionRowIndex } : null;
    };
    document.addEventListener('focusin', focusTracker);
    ctrl.addEventListener('keydown', event => {
      if (event.key !== 'Enter' || !event.target.matches(selector)) return;
      event.preventDefault();
      if (!event.repeat) event.target.click();
    });

    function prepareRows(container) {
      container.querySelectorAll(selector).forEach(row => {
        row.tabIndex = 0;
        row.setAttribute('aria-keyshortcuts', 'Enter');
      });
    }
    prepareRows(ctrl);
    const observer = new MutationObserver(records => {
      for (const record of records) prepareRows(record.target);
      if (!lastRow || lastRow.row.isConnected || document.activeElement !== document.body || ctrl.hidden) return;
      const { row, host, index } = lastRow;
      const replacement = [...host.querySelectorAll(selector)].find(candidate =>
        candidate.sectionRowIndex === index && Object.keys(row.dataset).every(key => row.dataset[key] === candidate.dataset[key]));
      replacement?.focus({ preventScroll: true });
    });
    for (const host of ctrl.querySelectorAll('#cityT,#topTbl,#contTbl,#cityTbl,#tbl,#marks,#cities,#lat,#temps')) {
      observer.observe(host, { childList: true });
    }
  }

  function installModal(modal, trigger) {
    const dialog = modal.querySelector('.mbox');
    const title = dialog.querySelector('h2');
    title.id = 'ui-modal-title';
    dialog.setAttribute('role', 'dialog');
    dialog.setAttribute('aria-modal', 'true');
    dialog.setAttribute('aria-labelledby', title.id);
    const close = document.getElementById('mclose');
    const background = document.querySelectorAll('#title,.ui-toolbar,.ui-dock');
    let previous = false;
    new MutationObserver(() => {
      const open = modal.classList.contains('open');
      if (open === previous) return;
      previous = open;
      for (const panel of background) panel.inert = open;
      if (open) close.focus();
      else trigger.focus({ preventScroll: true });
    }).observe(modal, { attributes: true, attributeFilter: ['class'] });
    modal.addEventListener('keydown', event => {
      if (event.key !== 'Tab') return;
      const items = [...dialog.querySelectorAll('button,a[href],summary,select,input')].filter(node =>
        !node.disabled && node.getClientRects().length);
      const edge = event.shiftKey ? items[0] : items.at(-1);
      if (event.target !== edge) return;
      event.preventDefault();
      (event.shiftKey ? items.at(-1) : items[0])?.focus();
    });
  }

  document.addEventListener('DOMContentLoaded', init);
})();
