// Public write-only endpoint. The report runs separately with the owner's D1 credentials.
const uuid = /^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/
const within = (x, min, max) => Number.isSafeInteger(x) && x >= min && x <= max
const platforms = ['Web','Mac','Windows','Linux']
const reply = status => new Response(null,{status,headers:{'Cache-Control':'no-store'}})
export default {
 async fetch(req, env) {
  const url = new URL(req.url)
  if (url.pathname !== '/_stats') return reply(404)
  if (req.method !== 'POST') return reply(405)
  const origin = req.headers.get('origin')
  if (origin && origin !== url.origin) return reply(403)
  if (req.headers.get('content-type') !== 'application/json') return reply(415)
  if (!within(Number(req.headers.get('content-length')),1,2048)) return reply(413)
  // Transient rate limit only. No addresses are written to the analytics database.
  if (env.LIMIT && !(await env.LIMIT.limit({key:req.headers.get('cf-connecting-ip') || 'unknown'})).success) return reply(429)
  const data = await req.json().catch(()=>null)
  if (!data || Object.keys(data).sort().join() !== 'clubs,live,platform,player,quick,revision,seasons,seconds,sid,started') return reply(400)
  const {sid,player,platform,started,seconds,clubs,live,quick,seasons,revision} = data
  const now = Math.floor(Date.now()/1000)
  if (![sid,player].every(x=>typeof x==='string' && uuid.test(x)) || !platforms.includes(platform)
   || !within(started,now-7*86400,now+300) || !within(seconds,0,Math.min(86400,now-started+300))
   || !within(live,0,1000) || !within(quick,0,1000) || !within(seasons,0,100) || !within(revision,1,100000)
   || !Array.isArray(clubs) || clubs.length>100 || !clubs.every(x=>within(x,0,99999))) return reply(400)
  const country = /^[A-Z]{2}$/.test(req.cf?.country) ? req.cf.country : 'XX'
  await env.DB.prepare(`INSERT INTO sessions VALUES (?,?,?,?,?,?,?,?,?,?,?)
    ON CONFLICT(sid) DO UPDATE SET seconds=excluded.seconds,clubs=excluded.clubs,
    live=excluded.live,quick=excluded.quick,seasons=excluded.seasons,revision=excluded.revision
    WHERE sessions.player=excluded.player AND excluded.revision>sessions.revision`)
   .bind(sid,player,platform,country,started,seconds,JSON.stringify(clubs),live,quick,seasons,revision).run()
  return reply(204)
 },
 async scheduled(event,env) {
  await env.DB.prepare("DELETE FROM sessions WHERE started < unixepoch()-90*86400").run()
 }
}
