// No requests or analytics identifiers before consent. Careers and saves are never serialized here.
(() => {
 const key='brfut.stats.v1.', choice=key+'choice', queue=key+'pending.'
 const desktop=location.protocol==='brfut:' || typeof desktopRequest==='function'
 const platform=!desktop?'Web':/Win/.test(navigator.platform)?'Windows':/Mac/.test(navigator.platform)?'Mac':'Linux'
 const now=()=>Date.now()
 const blocked=()=>navigator.globalPrivacyControl===true
 const enabled=()=>!blocked() && localStorage.getItem(choice)==='yes'
 const safe=fn=>(...args)=>{try{return fn(...args)}catch{/* Storage restrictions must never stop play. */}}
 const language=()=>I18N.lang
 const copy={
  en:['Optional gameplay analytics','Share play time, career starts, starting clubs, matches, seasons, platform and country with BRFut. A random ID recognizes repeat visits on this device. No names or saves. Records last 90 days. Offline reports retry for up to 7 days.','Allow','Decline','On','Off','Change','Privacy signal detected. Analytics disabled.'],
  pt:['Estatísticas opcionais','Compartilhe com o BRFut tempo de jogo, carreiras iniciadas, clubes iniciais, partidas, temporadas, plataforma e país. Um código aleatório identifica retornos neste dispositivo. Sem nomes ou arquivos salvos. Os dados duram 90 dias. Envios pendentes expiram em 7 dias.','Permitir','Recusar','Ativadas','Desativadas','Alterar','Sinal de privacidade detectado. Estatísticas desativadas.'],
  es:['Estadísticas opcionales','Comparte con BRFut el tiempo de juego, las carreras iniciadas, los clubes iniciales, los partidos, las temporadas, la plataforma y el país. Un código aleatorio reconoce las visitas repetidas en este dispositivo. Sin nombres ni partidas guardadas. Los datos se conservan 90 días. Los envíos pendientes caducan en 7 días.','Permitir','Rechazar','Activadas','Desactivadas','Cambiar','Señal de privacidad detectada. Estadísticas desactivadas.']
 }
 let visible=!document.hidden, session=null, playing=false, last=now(), input=last, elapsed=0, sending=false
 function pending(){return Object.keys(localStorage).filter(k=>k.startsWith(queue))}
 function reset(){
  session=null; elapsed=0
  for(const k of [...pending(),key+'id']) localStorage.removeItem(k)
 }
 function panel(edit=false){
  const box=document.querySelector('#usage')
  if(!box)return
  const [title,info,yes,no,on,off,change,block]=copy[language()]||copy.en
  const decided=!edit && localStorage.getItem(choice)
  box.innerHTML='<strong>'+title+'</strong> '+(blocked()?block:decided?
    (enabled()?on:off)+' <button>'+change+'</button>':
    '<p>'+info+'</p><button data-answer="yes">'+yes+'</button> <button data-answer="no">'+no+'</button>')
  box.onclick=safe(e=>{
   if(e.target.tagName!=='BUTTON')return
   const answer=e.target.dataset.answer
   if(!answer)return panel(true)
   localStorage.setItem(choice,answer)
   if(answer==='no')reset()
   else {last=input=now(); if(playing)record()}
   panel()
  })
 }
 function open(t){
  let player=localStorage.getItem(key+'id')
  if(!player){player=crypto.randomUUID();localStorage.setItem(key+'id',player)}
  session={sid:crypto.randomUUID(),player,platform,started:Math.floor(t/1000),seconds:0,live:0,quick:0,seasons:0,clubs:[],revision:0}
  last=input=t;elapsed=0
 }
 function clock(t){
  if(!session)return
  if(document.hidden && !visible){last=t;return}
  elapsed+=Math.max(0,Math.min(t,input+300000)-last)
  last=t
  session.seconds=Math.min(86400,Math.floor(elapsed/1000))
 }
 function store(){
  session.revision++
  localStorage.setItem(queue+session.sid,JSON.stringify(session))
 }
 async function flush(){
  if(sending||navigator.onLine===false)return
  sending=true
  try{
   for(const k of pending()){
    if(!enabled())break
    const body=localStorage.getItem(k)
    if(!body)continue
    if(now()/1000-JSON.parse(body).started>604800){localStorage.removeItem(k);continue}
    const r=await fetch('/_stats',{method:'POST',credentials:'omit',referrerPolicy:'no-referrer',keepalive:true,
      headers:{'Content-Type':'application/json'},body,signal:AbortSignal.timeout(12000)})
    if(r.status!==204 && r.status!==400)break
    if(localStorage.getItem(k)===body)localStorage.removeItem(k)
   }
  }catch{/* Retry only while opted in. */}finally{sending=false}
 }
 function record(kind,club){
  if(!playing||!enabled())return
  const t=now()
  clock(t)
  if(session && (t-input>=1800000 || t/1000-session.started>=86400 || session.clubs.length>=100)){
   store();session=null
  }
  if(!session)open(t)
  if(kind)input=t
  if(kind==='career')session.clubs.push(Object.hasOwn(BRFUT_CLUBS,club)?BRFUT_CLUBS[club]:0)
  else if(kind)session[kind]++
  store();flush()
 }
 function event(path,body,d){
  if(!d||d.error)return
  if(!playing && path==='/api/state' && d.game){playing=true;record()}
  if((path==='/api/new'||path==='/api/load')&&d.ok){
   playing=true
   record(path==='/api/new'?'career':null,body?.club)
  }else if(path==='/api/live/finish'&&d.match)record('live')
  else if(path==='/api/live/quick'&&d.match)record('quick')
  else if(path==='/api/season'&&d.ok)record('seasons')
 }
 function touch(){
  if(!playing||document.hidden||!enabled())return
  const t=now()
  if(!session||t-input>=1800000)record()
  clock(t);input=t
 }
 function checkpoint(){
  if(!enabled())return
  if(session && !document.hidden && now()-input<300000)record()
  else {if(session && !document.hidden && last<input+300000){clock(now());store()}flush()}
 }
 for(const name of ['pointerdown','keydown','wheel'])addEventListener(name,safe(touch),{passive:true})
 document.addEventListener('visibilitychange',safe(()=>{
  if(document.hidden){if(session&&enabled()){clock(now());store();flush()}}
  else {last=now();touch()}
  visible=!document.hidden
 }))
 addEventListener('pagehide',safe(()=>{if(session&&enabled()){if(!document.hidden)clock(now());store();flush()}}))
 addEventListener('online',safe(checkpoint))
 addEventListener('storage',safe(e=>{if(e.key===choice||!e.key){if(!enabled())reset();panel()}}))
 document.addEventListener('langchange',safe(()=>panel()))
 setInterval(safe(checkpoint),60000)
 window.brfutStats={event:safe(event),panel:safe(panel)}
 safe(()=>{if(blocked())reset();else if(enabled())flush()})()
})()
