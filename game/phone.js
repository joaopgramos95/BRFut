// Phone navigation uses the game's own tab controls and their eligibility, badge and language state.
(() => {
  const screen = matchMedia('(max-width: 700px), (max-width: 960px) and (max-height: 520px) and (pointer: coarse)');
  I18N.add("Saved in this browser. Use Save before closing the game.", {
    pt:"A carreira fica neste navegador. Toque em Salvar antes de sair.",
    es:"Tu partida se guarda en este navegador. Pulsa Guardar antes de salir."
  });
  const tabs = document.querySelector('#tabs'), page = document.querySelector('#view');
  const el = (tag, cls, parent) => {
    const node = document.createElement(tag);
    node.className = cls;
    parent.append(node);
    return node;
  };
  const label = (en, pt, es) => ({pt, es}[I18N.lang] || en);
  const tab = id => tabs.querySelector('[data-tab="'+id+'"]');
  const paths = {
    club:'M3 11 12 3 21 11V21H15V14H9V21H3Z',
    inbox:'M3 5H21V19H3Z M3 6 12 13 21 6',
    calendar:'M3 6H21V21H3Z M7 3V8M17 3V8M3 11H21M8 15H10M14 15H16',
    more:'M3 3H10V10H3ZM14 3H21V10H14ZM3 14H10V21H3ZM14 14H21V21H14Z'
  };
  const dock = el('div','phone-dock',document.body);
  const sheet = el('dialog','phone-sheet',document.body);
  dock.setAttribute('data-raw','');
  sheet.setAttribute('data-raw','');
  const shortcuts = ['club','lineup','inbox','calendar','more'];
  const buttons = shortcuts.map(id => {
    const b = el('button','',dock);
    b.innerHTML = id === 'lineup' ? ic('pitch') : '<svg aria-hidden="true" class="ic" viewBox="0 0 24 24"><path d="'+paths[id]+'"/></svg>';
    el('span','',b);
    b.onclick = () => id === 'more' ? openMenu() : visit(tab(id));
    return b;
  });
  buttons[4].setAttribute('aria-haspopup','dialog');
  const liveMenu = el('button','phone-live-menu',document.querySelector('#top'));
  liveMenu.onclick = openMenu;
  function visit(target) {
    if (sheet.open) sheet.close();
    if (!target || target.disabled) return;
    if (document.body.classList.contains('inlive') && S) S.live = true;
    target.click();
    window.scrollTo(0,0);
  }
  function openMenu() {
    if (document.body.classList.contains("inlive")) pause();
    const title = label('All sections','Todas as seções','Todas las secciones');
    sheet.replaceChildren();
    sheet.setAttribute('aria-label',title);
    const header = el('div','phone-title',sheet);
    el('strong','',header).textContent = title;
    const close = el('button','',header);
    close.innerHTML = ic('close');
    close.setAttribute('aria-label',label('Close','Fechar','Cerrar'));
    close.onclick = () => sheet.close();
    if (!document.body.classList.contains('inlive')) {
      const actions = el('div','phone-group phone-actions',sheet);
      const save = el('button','',actions);
      save.textContent = label('Save game','Salvar jogo','Guardar partida');
      save.onclick = () => { sheet.close(); saveGame(); };
      const main = el('button','',actions);
      main.textContent = label('Main menu','Menu principal','Menú principal');
      main.onclick = () => { sheet.close(); document.querySelector('#btn-menu').click(); window.scrollTo(0,0); };
    }
    for (const g of ['office','pitch','mgmt','youth','world']) {
      const links = [...tabs.querySelectorAll('[data-g="'+g+'"]:enabled')].filter(t =>
        t.dataset.tab !== 'challenge' || document.body.classList.contains('haschallenge'));
      if (!links.length) continue;
      el('h3','',sheet).textContent = document.querySelector('[data-group="'+g+'"]').textContent;
      const group = el('div','phone-group',sheet);
      for (const t of links) {
        const row = el('button',t.classList.contains('on') ? 'current' : '',group);
        row.innerHTML = t.innerHTML;
        row.onclick = () => visit(t);
      }
    }
    sheet.showModal();
    sheet.scrollTop = 0;
  }
  sheet.onclick = e => { if (e.target === sheet && e.clientY < sheet.getBoundingClientRect().top) sheet.close(); };
  function sync() {
    if (!screen.matches || document.body.classList.contains('athome')) {
      if (sheet.open) sheet.close();
      return;
    }
    const active = tabs.querySelector('.on')?.dataset.tab;
    const names = [label('Home','Início','Inicio'),label('Lineup','Escalação','Once'),label('Inbox','Mensagens','Buzón'),label('Calendar','Agenda','Agenda'),label('More','Mais','Más')];
    liveMenu.textContent = names[4];
    buttons.forEach((b,i) => {
      const id = shortcuts[i], t = tab(id);
      b.disabled = !!t?.disabled;
      b.querySelector('span').textContent = names[i];
      b.classList.toggle('current', id === active || (i === 4 && !!active && !shortcuts.includes(active)));
      b.toggleAttribute('data-alert', i === 4 && !!tabs.querySelector('button:not([data-tab=inbox]) .badge'));
      const count = t?.querySelector('.badge')?.textContent;
      if (count) b.dataset.count = count;
      else delete b.dataset.count;
    });
  }
  const nav = new MutationObserver(sync);
  nav.observe(tabs,{subtree:true,attributes:true,attributeFilter:['class','disabled'],childList:true,characterData:true});
  nav.observe(document.body,{attributes:true,attributeFilter:['class']});
  nav.observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
  screen.addEventListener('change',sync);
  sync();

  // Keep the drop targets mounted while moving between the pitch and the roster.
  function lineup() {
    const field = page.querySelector('.lineup .pitchcard');
    if (!screen.matches || !field || field.querySelector('.phone-jump')) return;
    const jump = el('div','phone-jump',field);
    field.prepend(jump);
    for (const [text, selector] of [['Formation','#lu-form'],['Set pieces','.takers'],['Squad','.squadlist']]) {
      const dest = field.closest('.lineup').querySelector(selector);
      if (!dest || dest.style.display === 'none') continue;
      const b = el('button','',jump);
      b.textContent = text;
      b.onclick = () => (dest.closest('.row') || dest).scrollIntoView({block:'start'});
    }
    const note = el('small','phone-hint',field);
    note.textContent = 'Tap two shirts to swap players. Drag to reposition.';
    field.querySelector('.pitchwrap').before(note);
  }
  I18N.add('Tap two shirts to swap players. Drag to reposition.',{
    pt:'Toque em duas camisas para trocar jogadores. Arraste para reposicionar.',
    es:'Toca dos camisetas para intercambiar jugadores. Arrastra para cambiar su posición.'
  });
  document.addEventListener('lineupdrawn',() => { lineup(); measure(); });
  screen.addEventListener('change',lineup);
  // A long thread opens at the message, with a way back to the selected row.
  function message() {
    const reader = page.querySelector('.msg-read:has(.msg-head)');
    if (!reader || !screen.matches || reader.querySelector('.phone-return')) return;
    const list = page.querySelector('.msg-wrap .msg-list');
    const back = el('button','phone-return',reader);
    back.textContent = '‹ ' + label('All messages','Todas as mensagens','Todos los mensajes');
    back.setAttribute('data-raw','');
    reader.prepend(back);
    back.onclick = () => {
      reader.classList.add('phone-closed');
      const row = list.querySelector('.on') || list;
      row.focus({preventScroll:true});
      row.scrollIntoView({block:'nearest'});
    };
    reader.scrollIntoView({block:'start'});
  }
  function layout() {
    if (!screen.matches) return;
    page.querySelectorAll(':is(.card,.scrollx,.scroll) > table').forEach(table => {
      const box = table.parentElement;
      box.classList.toggle('phone-wide',table.offsetWidth > box.clientWidth);
    });
  }
  function modes() {
    const select = document.querySelector('#lv-view2');
    if (!select) return;
    const names = {key:label('Highlights','Lances','Jugadas'),all:label('Full','Inteiro','Entero'),off:label('No 2D','Sem 2D','Sin 2D')};
    for (const o of select.options) {
      if (!o.dataset.full) o.dataset.full = o.textContent;
      o.toggleAttribute('data-raw',screen.matches);
      o.textContent = screen.matches ? names[o.value] : I18N.t(o.dataset.full);
    }
  }
  let frame;
  function measure() {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(layout);
  }
  new MutationObserver(() => { if (screen.matches) {measure(); modes(); message();} }).observe(page,{childList:true});
  addEventListener('resize',measure);
  document.addEventListener('langchange',() => {measure(); modes();});
  screen.addEventListener('change',modes);
  measure();
})();
