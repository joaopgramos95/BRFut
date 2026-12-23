(async () => {
  const el=s=>document.querySelector(s)
  const until=async f=>{
    for(let i=0;i<900;i++){
      if(f())return
      if(el('#why'))throw Error(el('#why').textContent)
      await new Promise(r=>setTimeout(r,100))
    }
    throw Error(document.body.innerText.slice(0,250))
  }
  await until(()=>el('#title-screen[open]'))
  el('#title-play').click()
  await until(()=>!el('#title-screen') && el('#h-new'))
  el('#h-new').click()
  el('#ng-name').value='Test Manager'
  el('#ng-next').click()
  el('[data-m="rags"]').click()
  await until(()=>el('.cp-club'))
  el('#cp-q').value='petropolis'
  el('#cp-go').click()
  const club='[data-id="/equipe/petropolis/316193"]'
  await until(()=>el(club))
  el(club).click()
  el('#cb-yes').click()
  await until(()=>el('.dashboard') && el('#overlay').hidden)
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
