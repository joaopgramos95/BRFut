import {DatabaseSync} from 'node:sqlite'
import {readFileSync} from 'node:fs'
import {runInNewContext} from 'node:vm'
import assert from 'node:assert/strict'
import worker from './worker.mjs'
const read=name=>readFileSync(new URL(name,import.meta.url),'utf8')
const db=new DatabaseSync(':memory:')
db.exec(read('schema.sql'))
const env={DB:{prepare(sql){return {bind(...values){return {run:()=>db.prepare(sql).run(...values)}},run:()=>db.exec(sql)}}}}
const send=body=>worker.fetch(new Request('https://example.org/_stats',{method:'POST',headers:{'content-type':'application/json','content-length':String(body.length)},body}),env)
const storage={getItem(k){return this[k]??null},setItem(k,v){this[k]=v},removeItem(k){delete this[k]}}
let sent=[],now=Date.now()-3600000,listener={},box={},tick
const client={localStorage:storage,crypto,location:{protocol:'https:'},navigator:{onLine:true},I18N:{lang:'en'},window:{},Date:{now:()=>now},
 document:{querySelector:()=>box,addEventListener:(k,f)=>listener[k]=f},addEventListener:(k,f)=>listener[k]=f,
 setInterval:f=>tick=f,AbortSignal,fetch:async (url,o)=>{assert.equal(url,'/_stats');sent.push(o.body);return send(o.body)}}
runInNewContext(read('../game/stats-clubs.js')+read('../game/analytics.js'),client)
const {panel,event}=client.window.brfutStats
const answer=a=>box.onclick({target:{tagName:'BUTTON',dataset:{answer:a}}})
const settle=()=>new Promise(r=>setTimeout(r,15))
panel()
event('/api/load',{}, {ok:true})
assert.equal(sent.length,0)
client.navigator.onLine=false
answer('yes')
event('/api/new',{club:'/equipe/petropolis/316193',name:'PRIVATE'},{ok:true})
event('/api/live/quick',{}, {match:{}})
event('/api/live/finish',{}, {match:{}})
event('/api/season',{}, {ok:false})
event('/api/season',{}, {ok:true})
now+=60000;tick()
assert.equal(sent.length,0)
client.navigator.onLine=true
listener.online();await settle()
assert.equal(sent.length,1)
assert.ok(!sent[0].includes('PRIVATE'))
assert.equal((await send(sent[0])).status,204)
const row=db.prepare('select * from sessions').get()
assert.equal(row.seconds,60);assert.equal(row.seasons,1);assert.equal(row.quick+row.live,2)
assert.match(JSON.parse(read('clubs.json'))[JSON.parse(row.clubs)[0]],/Petrópolis/)
now+=31*60000;listener.pointerdown();await settle()
assert.equal(db.prepare('select count(*) n from sessions').get().n,2)
assert.equal(db.prepare('select count(distinct player) n from sessions').get().n,1)
assert.equal((await send(JSON.stringify({...JSON.parse(sent[0]),name:'PRIVATE'}))).status,400)
const count=sent.length
answer('no');event('/api/load',{}, {ok:true});tick();await settle()
assert.equal(sent.length,count);assert.equal(storage['brfut.stats.v1.id'],undefined)
db.exec('update sessions set started=0')
await worker.scheduled(null,env)
assert.equal(db.prepare('select count(*) n from sessions').get().n,0)
console.log('Passed consent, offline recovery, counters, retries, return visit, opt-out and retention')
