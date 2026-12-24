// Browsers cannot drive the Mac music apps. Open the same playlists in their players.
const MUSIC = { service: "" };
// The match page and the state refresh call these (music.js); a browser cannot stop or start those players.
function musicHold() {}
function musicRelease() {}
async function musicView() {
  atHome(true);
  view.innerHTML = '<div class="card ng-card">' + backHome + '<h2>Music</h2><div id="mu-list">Loading…</div></div>';
  const box = document.getElementById("mu-list");
  const services = await api("/api/music/services");
  box.innerHTML = services.map(s => `<div class="mu-row"><div class="mu-what">
    <b data-raw>${esc(s.name)}</b>
    <div class="small"><span class="muted">Playlist</span>
    <a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer" data-raw>${esc(s.playlist)} ↗</a>
    <span class="muted" data-raw> · ${esc(s.by)}</span></div>
    </div></div>`).join("");
}
