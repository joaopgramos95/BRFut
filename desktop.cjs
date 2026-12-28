const { app, BrowserWindow, protocol, shell, net, session } = require('electron')
const path = require('node:path')
const { pathToFileURL } = require('node:url')
const fs = require('node:fs')
const origin = 'brfut://game/'
const test = !app.isPackaged && process.argv.includes('--smoke-test')
if (test) app.setPath('userData', fs.mkdtempSync(path.join(app.getPath('temp'),'brfut-test-')))
protocol.registerSchemesAsPrivileged([{scheme:'brfut', privileges:{
  standard:true, secure:true, supportFetchAPI:true, corsEnabled:true, codeCache:true
}}])

let main
async function openGame() {
  main = new BrowserWindow({
    width:1360, height:880, minWidth:800, minHeight:580, backgroundColor:'#001e20',
    title:'BRFut', autoHideMenuBar:true, show:!test,
    icon:path.join(__dirname,'game','icon.png'),
    webPreferences:{sandbox:true, contextIsolation:true, nodeIntegration:false,backgroundThrottling:!test}
  })
  main.webContents.on('will-navigate', (event,url) => {
    if(!url.startsWith(origin)) event.preventDefault()
  })
  main.webContents.setWindowOpenHandler(({url})=>{
    const link=new URL(url)
    const installer = /^https:\/\/github\.com\/joaopgramos95\/BRFut\/releases\/download\/v[0-9.]+\/BRFut-[a-zA-Z0-9_.-]+$/.test(link.href)
    if (installer || (link.protocol==='https:' && ['music.youtube.com','open.spotify.com','music.apple.com'].includes(link.hostname)))
      shell.openExternal(link.href)
    return {action:'deny'}
  })
  if(test)main.webContents.on('console-message',(event)=>console.log(event.message))
  await main.loadURL(origin)
  if(test){
    const result=await main.webContents.executeJavaScript(fs.readFileSync(path.join(__dirname,'smoke.js'),'utf8'))
    console.log(result)
    app.exit(0)
  }
}
function fail(error){console.error(error);app.exit(1)}
if(!app.requestSingleInstanceLock())app.quit()
else {
  app.on('second-instance',()=>{if(main && !main.isDestroyed()){main.restore();main.focus()}})
  app.whenReady().then(()=>{
    session.defaultSession.setPermissionRequestHandler((_wc,_permission,cb)=>cb(false))
    const root = path.join(__dirname,'game')
    protocol.handle('brfut',async req=>{
      const url=new URL(req.url)
      if(url.host==='game' && url.pathname==='/_stats' && req.method==='POST'){
        const payload=await req.text()
        if(payload.length>2048)return new Response(null,{status:413})
        // Same-origin interface for the renderer. Never forward cookies or other request headers.
        if(test)return new Response(null,{status:204})
        const response=await net.fetch('https://brfut-ae9b5ffcb669.maia-elo-analysis.workers.dev/_stats',{
          method:'POST',headers:{'Content-Type':'application/json'},credentials:'omit',
          redirect:'error',body:payload,signal:AbortSignal.timeout(10000)})
        return new Response(null,{status:response.status})
      }
      const name=url.pathname==='/'?'index.html':url.pathname.slice(1)
      if(url.host!=='game'||!/^[-A-Za-z0-9_./]+$/.test(name)||name.includes('..')||name.startsWith('/'))
        return new Response('Not found',{status:404})
      return net.fetch(pathToFileURL(path.join(root,name)).href)
    })
    return openGame()
  }).catch(fail)
  app.on('window-all-closed',()=>app.quit())
}
if(test)setTimeout(()=>fail(Error("Startup test timed out")),300000)
