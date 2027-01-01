// A shared transport for the native music bridge and the device-file player.
(() => {
  const native = typeof musicDo === "function";
  const text = (en, pt, es) => ({pt, es}[I18N.lang] || en);
  const icon = d => '<svg class="ic" aria-hidden="true" viewBox="0 0 24 24"><path d="'+d+'"/></svg>';
  const step = icon('M5 5v14l10-7ZM19 5v14');
  const bar = document.createElement("section");
  bar.id = "player-bar";
  bar.dataset.raw = "";
  bar.innerHTML = '<div class="now"><i aria-hidden="true"><b></b><b></b><b></b><b></b><b></b></i><div role="status"><strong></strong><small></small></div></div>'+
    '<button class="rew">'+step+'</button><button class="toggle"></button><button class="skip">'+step+'</button>'+
    '<button class="change" aria-haspopup="dialog">'+icon('M3 5h11M3 10h8M3 15h6M20 16V6l2 1M20 16a3.5 2.8 0 1 1-7 0 3.5 2.8 0 1 1 7 0')+'<span></span></button>';
  document.querySelector("#top").after(bar);
  const get = s => bar.querySelector(s);
  const sheet = document.createElement("dialog");
  sheet.id = "player-sheet";
  sheet.setAttribute("aria-labelledby","player-heading");
  document.body.append(sheet);
  function put(node, value) { if (node.textContent !== value) node.textContent = value; }
  function update() {
    const playing = MUSIC.status === "playing";
    const active = native ? ["playing","paused"].includes(MUSIC.status) : !!MUSIC.track;
    const change = text("Change playlist","Trocar playlist","Cambiar playlist");
    const title = MUSIC.track?.title || (MUSIC.service ? (native ? I18N.t(MUSIC_TEXT[MUSIC.status] || MUSIC_TEXT.starting) : "") : text("No song playing","Nenhuma música","Sin música"));
    const artist = MUSIC.track?.artist || "";
    put(get("strong"),title);
    put(get("small"),artist);
    get(".now").title = [title,artist].filter(Boolean).join(" · ");
    bar.classList.toggle("playing",playing);
    bar.setAttribute("aria-label",text("Music","Música","Música"));
    const toggle = get(".toggle");
    if (toggle.dataset.playing !== String(playing)) {
      toggle.dataset.playing = String(playing);
      toggle.innerHTML = ic(playing ? "pause" : "play");
    }
    for (const [selector,name] of [[".rew",text("Previous song","Música anterior","Canción anterior")],
      [".toggle",playing ? text("Pause","Pausar","Pausar") : text("Play","Reproduzir","Reproducir")],
      [".skip",text("Next song","Próxima música","Siguiente canción")],[".change",change]]) {
      const b = get(selector);
      b.title = name;
      b.setAttribute("aria-label",name);
      b.disabled = !active && selector !== ".change" && selector !== ".toggle";
    }
    put(get(".change span"),change);
  }
  async function choose() {
    const existing = document.getElementById("mu-list");
    if (existing) {
      existing.scrollIntoView({block:"center"});
      existing.querySelector("button,a")?.focus();
      return;
    }
    sheet.innerHTML = '<div class="player-heading"><h2 id="player-heading" data-raw></h2><button autofocus>'+ic("close")+'</button></div><div id="mu-list">Loading…</div>';
    sheet.querySelector("h2").textContent = get(".change").title;
    const close = sheet.querySelector("button");
    close.setAttribute("aria-label",text("Close","Fechar","Cerrar"));
    close.onclick = () => sheet.close();
    sheet.showModal();
    if (native) {
      MUSIC_EDIT = null;
      if (!MUSIC_LIST) await musicServices();
      if (sheet.open) musicDraw();
    } else await devicePlaylists(sheet.querySelector("#mu-list"), () => sheet.close());
  }
  sheet.onclose = () => { sheet.replaceChildren(); if (native) MUSIC_EDIT = null; };
  sheet.onclick = e => {
    const r = sheet.getBoundingClientRect();
    if (e.target === sheet && (e.clientX<r.left || e.clientX>r.right || e.clientY<r.top || e.clientY>r.bottom)) sheet.close();
  };
  for (const [selector,action] of [[".rew","previous"],[".toggle","toggle"],[".skip","next"],[".change","choose"]]) {
    get(selector).onclick = async () => {
      try {
        if (action === "choose" || !MUSIC.service || (native && !["playing","paused"].includes(MUSIC.status))) return await choose();
        const cmd = action === "toggle" ? MUSIC.status === "playing" ? "pause" : "play" : action;
        if (native) await musicDo(cmd); else await deviceCommand(cmd);
      } catch {
        const msg = text("Could not open the player.","Não foi possível abrir o player.","No se pudo abrir el reproductor.");
        if (sheet.open) sheet.querySelector("#mu-list").textContent = msg; else toast(msg);
      }
    };
  }
  document.addEventListener("langchange",update);
  document.addEventListener("musicchange",update);
  update();
})();
