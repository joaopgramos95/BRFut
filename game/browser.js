const engineWorker = new Worker('/runtime.js?v=4448490aaa60')
const requests = new Map()
let seq=0,clubBadges={}
const bootBadge=fetch('/badges.json?v=6fdb47b7e142').then(r=>r.json()).then(map=>clubBadges=map)
function clubBadge(id){return clubBadges[id]||'/blank.svg'}
function launchFailed(e){
 closeSplash();console.error(e)
 document.querySelector('#overlay').hidden=true
 const v=document.querySelector('#view')
 v.innerHTML='<div class="card"><h2>BRFut couldn’t start</h2><p id="why"></p><button class="primary" onclick="location.reload()">Try again</button></div>'
 document.querySelector('#why').textContent=e.message||'Try a recent version of Safari or Chrome with website storage enabled.'
}
function closeSplash(){
 window.brfutSplash?.close()
 document.getElementById('view')?.removeAttribute('inert')
}
let broken=false
function halt(reason){
 if(broken)return
 broken=true
 engineWorker.terminate()
 const req=[...requests.values()].find(r=>r.backup)
 const text=reason+(req?' Open Load game and choose “'+req.backup+'” to resume in December.':' Reopen the game to load your last save.')
 for(const r of requests.values()){clearTimeout(r.timer);r.reject(new Error(text))}
 requests.clear()
 launchFailed(new Error(text))
}
engineWorker.onerror=()=>halt("The game engine stopped.")
engineWorker.onmessageerror=()=>halt("The game engine lost contact with this tab.")
function armTimer(cb){
 clearTimeout(cb.timer)
 cb.timer=setTimeout(()=>{
   if(document.hidden){armTimer(cb);return}
   if(cb.path==='/api/season'&&cb.backup)halt("Season setup stopped responding.")
   else if(cb.path==='/api/saves'&&document.getElementById('kickoff'))halt("Loading took too long.")
   else {
     const el=document.getElementById("overlay-text")
     if(el&&!document.getElementById('overlay').hidden){
       el.textContent="The game is taking longer than usual. You can keep waiting or reopen your last save."
       const back=document.createElement('button')
       back.textContent='Reload game'
       back.onclick=()=>{if(confirm("Reload and discard unsaved changes?"))location.reload()}
       el.append(back)
     }
   }
 },120000)
}
engineWorker.onmessage=({data})=>{
 if(data.stage){
  if(data.load)window.brfutSplash?.set(data.load)
  const label=document.getElementById('launch')
  if(label)label.textContent=data.stage
  return
 }
 if(data.day){
  const cb=requests.values().next().value
  if(!cb)return
  armTimer(cb)
  showSimulation(cb,data)
  return
 }
 const cb=requests.get(data.id)
 if(!cb)return
 if(data.phase){
  if(data.backup)cb.backup=data.backup
  armTimer(cb)
  showSimulation(cb,data)
  return
 }
 clearTimeout(cb.timer)
 requests.delete(data.id)
 if(data.error)cb.reject(new Error(data.error))
 else cb.resolve(data.result)
}
function sendRequest(path,body){
 return new Promise((resolve,reject)=>{
  if(broken)return reject(new Error("Reload the game to continue."))
  const id=++seq
  const cb=Object.assign(simulation(path,body,()=>engineWorker.postMessage({path:'pause-calendar',id})),{id,resolve,reject})
  requests.set(id,cb)
  armTimer(cb)
  engineWorker.postMessage({id,path,body})
 })
}

const playerPhotos=new Map()
async function portrait(key){
 if(playerPhotos.has(key))return playerPhotos.get(key)
 const [n,offset,length]=key.slice(10).split(',').map((v,i)=>i?Number(v):v)
 try{
   const r=await fetch('/f/'+n+'.bin')
   if(!r.ok)throw Error()
   const bytes=await r.blob()
   const url=URL.createObjectURL(bytes.slice(offset,offset+length,'image/webp'))
   playerPhotos.set(key,url)
   if(playerPhotos.size>150){const old=playerPhotos.keys().next().value;URL.revokeObjectURL(playerPhotos.get(old));playerPhotos.delete(old)}
   return url
 }catch{return '/blank.svg'}
}
async function api(path,body=null){
 await bootBadge
 const showWait=path==='/api/save'||(path.startsWith('/api/browse')&&!document.querySelector('.cp-club'))
 let timer,own=false
 const overlay=document.querySelector('#overlay')
 if(showWait)timer=setTimeout(()=>{if(overlay.hidden){own=true;overlay.hidden=false;document.querySelector('#overlay-text').textContent=path==='/api/save'?'Saving on this device…':'Preparing the squads…'}},200)
 try{
  const d=await sendRequest(path,body)
  window.brfutStats?.event(path,body,d)
  if(path==='/api/load'||path==='/api/save')dirty=false
  else if(body&&path.startsWith('/api/')&&!path.startsWith('/api/editor/'))dirty=true
  if(typeof d?.face==="string"&&d.face.startsWith('/portrait/'))d.face=await portrait(d.face)
  if(d?.saves)for(const s of d.saves)if(s.badge)s.badge=clubBadge(s.club_id)
  return d
 }catch(e){
   if(path==='/api/save')alert("Couldn't save this career. "+e.message)
   throw e
 }finally{clearTimeout(timer);if(own)overlay.hidden=true}
}

// A browser may suspend a background tab immediately. Save periodically as well.
let dirty=false, saving=false;
async function autoSave(){
 if(!dirty||saving||broken||!S?.game||S.live)return
 // The worker serializes reads and writes. An inbox refresh can finish first,
 // but never let an old save request cross into a different career.
 if([...requests.values()].some(r=>['/api/load','/api/new','/api/save'].includes(r.path)))return
 dirty=false; saving=true
 try{await sendRequest('/api/autosave',{})}
 catch{dirty=true; if(typeof toast==='function')toast('Autosave failed. Use Save to keep your progress.')}
 finally{saving=false}
}
setInterval(autoSave,180000)
document.addEventListener('visibilitychange',()=>{if(document.hidden)autoSave()})
