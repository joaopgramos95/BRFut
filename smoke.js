(async () => {
  window.addEventListener('unhandledrejection',e=>console.error('Rejected:',String(e.reason)))
  window.addEventListener('error',e=>console.error('Error:',e.message))
  window.alert = message=>console.error('Alert:',String(message))
  const el=s=>document.querySelector(s)
  const until=async f=>{
    for(let i=0;i<1800;i++){
      if(f())return
      if(el('#why'))throw Error(el('#why').textContent)
      await new Promise(r=>setTimeout(r,100))
    }
    throw Error(document.body.innerText.slice(0,250))
  }
  await until(()=>el('#title-screen[open]'))
  el('#title-play').click()
  await until(()=>!el('#title-screen') && el('#h-new'))
  const decoder = new OfflineAudioContext(1,1,44100)
  let count = 0
  for (const [kind, takes] of Object.entries({...SND_FILES,firework:SND_BANGS,title:1})) {
    for (let i=1; i<=takes; i++) {
      const res = await fetch('/sounds/'+kind+i+'.m4a?v=4')
      if (!res.ok || !(await decoder.decodeAudioData(await res.arrayBuffer())).duration)
        throw Error('Invalid match sound: '+kind+i)
      count++
    }
  }
  if (count!==19) throw Error('Incomplete sound bank')
  sndToggle()
  if(SND.on || localStorage.getItem(SND_KEY)!=='0') throw Error('Mute failed')
  sndToggle()
  if(!SND.on || localStorage.getItem(SND_KEY)!=='1') throw Error('Unmute failed')
  console.log('Decoded all 19 match sounds and verified mute preferences')
  el('#h-download').click()
  const links = document.querySelectorAll('#downloads[open] a')
  if(links.length!==5 || [...links].some(a=>!a.href.startsWith('https://github.com/joaopgramos95/BRFut/releases/download/')))
    throw Error('Missing installer links')
  el('#downloads button').click()
  await until(()=>!el('#downloads'))
  if (localStorage.getItem('brfut.stats.v1.id')) throw Error('Identifier before consent')
  el('#usage [data-answer=yes]').click()
  el('#h-new').click()
  el('#ng-name').value='Test Manager'
  el('#ng-next').click()
  el('[data-m="rags"]').click()
  await until(()=>el('#ng-next'))
  el('#ng-next').click()
  await until(()=>el('.mp-zoom'))
  el('.mp-switch [data-v="list"]').click()
  await until(()=>el('.cp-club'))
  el('#cp-q').value='petropolis'
  el('#cp-go').click()
  const club='[data-id="/equipe/petropolis/316193"]'
  await until(()=>el(club))
  el(club).click()
  el('#cb-yes').click()
  console.log("Starting career")
  await until(()=>el('.dashboard') && el('#overlay').hidden)
  await until(()=>localStorage.getItem('brfut.stats.v1.id'))
  await until(()=>!Object.keys(localStorage).some(k=>k.startsWith('brfut.stats.v1.pending.')))
  console.log('Consent and desktop transport passed with a local test sink')
  const catalogue = await api('/api/challenges')
  const players = Object.values((await api('/api/numbers')).taken)
  const history = await api('/api/player/career?id='+encodeURIComponent(players[0].id))
  if(!catalogue.challenges.length || history.id!==players[0].id) throw Error('Career or challenges missing')
  console.log('Challenges, shirts, career',catalogue.challenges.length,players.length,history.id)
  const camp = await api('/api/camp')
  const prizes = await api('/api/awards')
  if(camp.days.length!==7 || !prizes.years.length || typeof P2D==='undefined') throw Error('Missing new screens')
  for(const lang of ['pt','es','en']){
    I18N.set(lang)
    if(I18N.t('Monday')!==({pt:'Segunda-feira',es:'Lunes',en:'Monday'})[lang]) throw Error('Weekday translation')
  }
  console.log('Verified training, prizes, 2D view and language switching')
  const fixture = (await api('/api/state')).next
  if (!fixture?.matchday || !el('.fixture-round')?.textContent.includes('Matchday ' + fixture.matchday)) throw Error('Missing matchday')
  const cup = document.createElement('div')
  cup.innerHTML = fixtureRound({phase:'Semi-finals',leg:2})
  document.body.appendChild(cup)
  for (const [lang,leg,reply] of [['pt','Volta','Somos melhores'],['es','Vuelta','Somos mejores'],['en','Second leg','We are better']]) {
    I18N.set(lang)
    if (!cup.textContent.includes(leg) || !I18N.t('“Yes. We are better, and we will show it.”').includes(reply)) throw Error('Round or press translation: '+lang)
    if (!I18N.t('João is suspended for the next 1 match in the Copa do Brasil.').includes('Copa do Brasil')) throw Error('Missing suspension competition')
  }
  cup.remove()
  console.log('Verified next match, cup leg, press answer and suspension notice')
  const month = await api('/api/calendar?month=3')
  if(month.days.length!==31 || !month.days[0].date.endsWith('-03-01')) throw Error('Calendar month missing')
  if(!el('#game-nav') || !el('[data-tab="natcall"]') || !prizeArt({n:"Ballon d'Or"}).includes('#br-aw-a')) throw Error('Navigation or prize artwork missing')
  console.log('Verified calendar, navigation and award artwork')
  const answer=window.prompt('Save name','career')
  el('dialog input').value='Smoke'
  el('dialog button.primary').click()
  if(await answer!=='Smoke')throw Error('Prompt did not return the save name')
  await api('/api/save',{name:'Smoke'})
  if(!(await api('/api/saves')).saves.some(s=>s.name==='Smoke'))throw Error('Save failed')
  await api('/api/load',{name:'Smoke'})
  const state=await api('/api/state')
  if(state.club.name!=='Petrópolis')throw Error('Wrong save')
  return 'Passed startup, new career, prompt, save and reload: '+state.club.name
})()
