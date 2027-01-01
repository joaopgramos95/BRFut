'use strict';
importScripts('/rt/pyodide.js');
let db, engine, call, calendar;
const saves='/br/game/saves/', edits='/br/data/edits/';
const stage=(text,load)=>postMessage({stage:text,load});
function database(){
 return new Promise((resolve,reject)=>{
  const req=indexedDB.open("brfut-local",1);
  req.onupgradeneeded=()=>{for(const name of ["slots","data"])req.result.createObjectStore(name)};
  req.onsuccess=()=>resolve(req.result);
  req.onerror=()=>reject(req.error)
 });
}
function read(store,name,all=false){
 return new Promise((resolve,reject)=>{
  const t=db.transaction(store).objectStore(store),req=all?t.getAll():t.get(name);
  req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error)
 })
}
function write(data,key,meta){
 return new Promise((resolve,reject)=>{
  const t=db.transaction(['slots','data'],'readwrite')
  if(meta)t.objectStore('slots').put(meta,key);
  t.objectStore('data').put(data,key);
  t.oncomplete=resolve;t.onabort=()=>reject(t.error || Error('Could not write to browser storage.'))
 })
}
async function file(path){
 const r=await fetch('/'+path);
 if(!r.ok)throw Error("Could not load "+path+". Check your connection and retry.");
 return new Uint8Array(await r.arrayBuffer())
}
// Challenge honours belong to the whole browser profile, across career slots.
const trophyFile=saves+'challenge_trophies.json'
let trophyShelf
async function storeTrophies(){
 const fs=engine.FS
 if(!fs.analyzePath(trophyFile).exists)return
 const latest=fs.readFile(trophyFile,{encoding:'utf8'})
 if(latest===trophyShelf)return
 await write(latest,'challenge_trophies')
 trophyShelf=latest
}
async function boot(){
 stage('Loading the game engine…',22);
 const [py,store,code,data]=await Promise.all([loadPyodide({indexURL:new URL('/rt/',location.href).href}),database(),file("engine.zip?v=195e2817f802"),file("data.zip?v=5aece981e1cc")])
 db=store;engine=py;
 stage('Opening your local saves…',77);
 py.unpackArchive(code,"zip",{extractDir:'/br'});
 py.unpackArchive(data,"zip",{extractDir:'/br'});
 py.FS.mkdirTree(saves);py.FS.mkdirTree(edits);
 trophyShelf=await read('data','challenge_trophies')
 if(trophyShelf)py.FS.writeFile(trophyFile,trophyShelf)
 const narration=await read('data','narration')
 if(narration)py.FS.writeFile(saves+'narration.json',narration,{canOwn:true})
 const changes=await read('data','editor');
 if(changes)py.FS.writeFile(edits+'clubs.json',changes);
 py.runPython("import sys;sys.path[:0]=['/br','/br/game'];from bridge import action,prepare_break,year_steps,calendar_steps")
 // Let the phone show which day is being simulated while the engine is busy.
 py.globals.set('dayStatus', day=>postMessage({day}))
 py.runPython(`
from fm.season import Game
advance = Game.advance_day
def advance_with_status(game):
    dayStatus(game.date.isoformat())
    return advance(game)
Game.advance_day=advance_with_status
`)
 calendar=py.globals.get('calendar_steps');call=py.globals.get('action');stage('Opening BRFut…',94);
}
let ready,worldReady=false;
// Only the worker owns the career. Never run a second request against a half-built season.
// Keep the calendar interruptible without relying on throttled background timers.
const turns = new MessageChannel()
function yieldTurn(){
 return new Promise(resolve=>{
  turns.port1.onmessage=()=>{turns.port1.onmessage=null;resolve()}
  turns.port2.postMessage(null)
 })
}
let advancing=null
async function advanceCalendar(id,body){
 const operation=advancing={id,stop:false}
 const steps=calendar(JSON.stringify(body))
 try{
  for(;;){
   const item=steps.next()
   if(item.done)throw Error('Calendar stopped unexpectedly.')
   if(item.value)return JSON.parse(item.value)
   await yieldTurn()
   if(operation.stop)return {ok:true,reason:'paused',paused:true}
  }
 }finally{steps.destroy();advancing=null}
}
async function recoveryName(rotation='year-end',label='Season backup'){
 const slots=await read('slots',null,true)
 const previous=slots.find(slot=>slot.rotation===rotation)
 if(previous)return previous.name
 const taken=new Set(slots.map(slot=>slot.name))
 let name=label
 for(let n=2;taken.has(name);n++)name=label+' '+n
 return name
}
async function changeYear(id){
 const phase=(text,number,backup)=>postMessage({id,phase:text,number,backup})
 phase('Preparing the season break',1)
 const year=engine.runPython('prepare_break()')
 const name=await recoveryName()
 phase('Saving a recovery copy on this device',2)
 // Commit the December snapshot before the first irreversible change to the world.
 await handle('/api/save',{name},id,true)
 let steps
 try{
  steps=engine.runPython('year_steps()')
  let step=2
  while(true){
   const item=steps.next()
   if(item.done)break
   // postMessage delivers progress on the independent UI thread.
   phase(item.value,++step,name)
  }
  return {ok:true,year:year+1}
 }catch(e){
  if(steps){steps.destroy();steps=null}
  phase('Restoring the December save',0,name)
  try{await handle('/api/load',{name},id)}
  catch(restoreError){throw Error('Reopen BRFut and choose Load game → '+name+'.')}
  throw Error('Your December career was restored. '+e.message.trim().split('\n').pop())
 }finally{if(steps)steps.destroy()}
}

async function handle(path,body,id,recovery=false){
 if(!ready)ready=boot()
 await ready;
 const fs=engine.FS;
 if(path==='/api/autosave'){
   if(!engine.runPython("bool(__import__('bridge').app.game)"))return {}
   return handle('/api/save',{name:await recoveryName('automatic','app-autosave')},id,'automatic')
 }
 if(path==='/api/season')return changeYear(id)
 if(path==='/api/advance')return advanceCalendar(id,body)

 if(path==='/api/saves'){
  const slots=await read('slots',null,true)
  slots.sort((a,b)=>b.time-a.time)
  return {...JSON.parse(call(JSON.stringify([path,null]))),saves:slots,resume:slots[0],
          deviceNote:'Saved in this browser. Use Save before closing the game.'}
 }
 // Loading an older save may need the expanded league database for migration.
 const fresh=path==='/api/women'||path==='/api/new'||path==='/api/load'||path==='/api/legends'||path.startsWith('/api/challenges/clubs')||path.startsWith('/api/editor/')
 const browse=path.startsWith('/api/map?')||path.startsWith('/api/browse')||path.startsWith('/api/clubs?')
 if(!worldReady && (fresh || (browse && (path.includes('fresh=')||!engine.runPython("bool(__import__('bridge').app.game)"))))){
  stage('Loading clubs and players…')
  fs.writeFile('/br/start.bin',await file('start.bin?v=97236b5e4845'),{canOwn:true});worldReady=true;
 }
 const slot=path==='/api/load'||path==='/api/save'
 const name=slot?(body.name||'career'):'',key='slot/'+name;
 const filename=saves+name+'.fm.gz',label=saves+name+'.meta.json';
 if(slot&&(/[\/\\\0]/.test(name)||!name.trim()||new TextEncoder().encode(name).length>140))throw Error("Enter a shorter name without slashes.")
 if(path==='/api/load'){
  const data=await read('data',key)
  if(!data)throw Error("This save isn't available on this device.")
  fs.writeFile(filename,data,{canOwn:true})
 }
 try{
  const res=JSON.parse(call(JSON.stringify([path,body])))
  if(path==='/voice/check'&&res.ok)await write(fs.readFile(saves+'narration.json'),'narration')
  if(res?.error)throw Error(res.error);
  if(path==='/api/save'){
   const data=fs.readFile(filename)
   const meta=JSON.parse(fs.readFile(label,{encoding:'utf8'}))
   await write(data,key,{...meta,name,rotation:recovery===true?'year-end':recovery||null,time:Date.now()/1000,mb:Math.round(data.length/1e5)/10})
  }
  if(/^\/api\/editor\/(move|save|reset)$/.test(path)&&fs.analyzePath(edits+'clubs.json').exists)await write(fs.readFile(edits+'clubs.json'),'editor')
  return res
 } finally{
  if(slot)for(const item of [filename,label,filename+'.part'])if(fs.analyzePath(item).exists)fs.unlink(item)
 }
}
let queue=Promise.resolve();
onmessage=({data:{id,path,body}})=>{
 if(path==='pause-calendar'){
  if(advancing?.id===id)advancing.stop=true
  return
 }
 queue=queue.then(async()=>{
  try{
   const result=await handle(path,body,id)
   if(['/api/challenges','/api/saves','/api/state'].includes(path))await storeTrophies()
   postMessage({id,result})
  }
  catch(e){console.error(e);postMessage({id,error:String(e.message||e).trim().split('\n').pop()})}
 })
}
