// External services open in their own apps. Device audio stays in this window.
const MUSIC = {service:"", status:"off", track:null};
const deviceAudio = new Audio();
let deviceFiles = [], deviceIndex = 0, deviceURL = "", deviceHeld = false;
const deviceText = (en,pt,es) => ({pt,es}[I18N.lang] || en);
function deviceUpdate() {
  MUSIC.service = deviceFiles.length ? "device" : "";
  MUSIC.status = deviceAudio.paused ? "paused" : "playing";
  const file = deviceFiles[deviceIndex];
  const name = file?.name.replace(/\.[^.]+$/,"") || "";
  const parts = name.split(/\s+[-–—]\s+/);
  MUSIC.track = file ? {title:parts.length > 1 ? parts.slice(1).join(" – ") : name,artist:parts.length > 1 ? parts[0] : ""} : null;
  document.querySelectorAll(".local-queue button").forEach((b,i)=>b.classList.toggle("current",i===deviceIndex));
  document.dispatchEvent(new Event("musicchange"));
}
async function devicePlay() {
  try { await deviceAudio.play(); }
  catch (err) {
    if (err.name !== "AbortError") toast(deviceText("Cannot play this file. Try another track.","Não foi possível tocar este arquivo. Tente outra faixa.","No se puede reproducir este archivo. Prueba otra pista."));
  }
  deviceUpdate();
}
function deviceSelect(index) {
  deviceAudio.pause();
  if (deviceURL) URL.revokeObjectURL(deviceURL);
  deviceIndex = (index+deviceFiles.length)%deviceFiles.length;
  deviceURL = URL.createObjectURL(deviceFiles[deviceIndex]);
  deviceAudio.src = deviceURL;
  deviceHeld = false;
  deviceUpdate();
  return devicePlay();
}
function deviceCommand(cmd) {
  if (!deviceFiles.length) return;
  deviceHeld = false;
  if (cmd === "pause") return deviceAudio.pause();
  if (cmd === "play") return devicePlay();
  return deviceSelect(deviceIndex + (cmd === "previous" ? -1 : 1));
}
deviceAudio.onplay = deviceAudio.onpause = deviceUpdate;
deviceAudio.onended = () => deviceCommand("next");
function musicHold() {
  if (!deviceAudio.paused) {deviceHeld=true;deviceAudio.pause();}
}
function musicRelease() {
  if (deviceHeld && !(CELEB_ON && SND.on)) deviceCommand("next");
}
async function devicePlaylists(box,close) {
  box.innerHTML = '<div class="mu-row" data-raw><div class="mu-what"><b></b><span class="small muted"></span></div><button class="primary"></button><input type="file" accept="audio/*" multiple hidden></div><div class="local-queue" data-raw></div><div class="external-playlists"></div>';
  box.querySelector("b").textContent = deviceText("Music on this device","Músicas deste dispositivo","Música de este dispositivo");
  box.querySelector(".muted").textContent = deviceText("Choose audio files for this session. They stay on your device. External playlists use their own controls.","Escolha arquivos de áudio para esta sessão. Eles ficam no seu dispositivo. Playlists externas usam os controles do próprio serviço.","Elige archivos de audio para esta sesión. Permanecen en tu dispositivo. Las listas externas usan sus propios controles.");
  const input=box.querySelector("input"), pick=box.querySelector("button"), queue=box.querySelector(".local-queue");
  pick.textContent = deviceText("Choose files","Escolher arquivos","Elegir archivos");
  pick.onclick = () => input.click();
  function list(){
    queue.replaceChildren();
    deviceFiles.forEach((file,i)=>{
      const b=document.createElement("button");
      b.textContent=file.name;
      b.classList.toggle("current",i===deviceIndex);
      b.onclick=()=>{deviceSelect(i);close?.();};
      queue.append(b);
    });
  }
  list();
  input.onchange = () => {
    if (!input.files.length) return;
    deviceFiles=Array.from(input.files);
    input.value="";
    deviceSelect(0);list();close?.();
  };
  const links=box.querySelector(".external-playlists");
  const services = await api("/api/music/services");
  links.innerHTML = services.map(s => `<div class="mu-row"><div class="mu-what">
    <b data-raw>${esc(s.name)}</b>
    <div class="small"><span class="muted">Playlist</span>
    <a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer" data-raw>${esc(s.playlist)} ↗</a>
    <span class="muted" data-raw> · ${esc(s.by)}</span></div>
    </div></div>`).join("");
}
async function musicView() {
  atHome(true);
  view.innerHTML = '<div class="card ng-card">' + backHome + '<h2>Music</h2><div id="mu-list"></div></div>';
  await devicePlaylists(document.getElementById("mu-list"));
}
