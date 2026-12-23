const fs=require('fs')
require('pyodide').loadPyodide().then(py=>{
py.unpackArchive(new Uint8Array(fs.readFileSync('code.zip')),'zip',{extractDir:'/br'})
py.runPython(`
from pathlib import Path
import zipfile,py_compile
with zipfile.ZipFile('/engine.zip','w',zipfile.ZIP_DEFLATED) as z:
 for f in Path('/br').rglob('*.py'):
    out=str(f)+'c'
    py_compile.compile(str(f),out,doraise=True,optimize=0)
    z.write(out,str(f.relative_to('/br'))+'c')
`)
fs.writeFileSync('game/engine.zip',py.FS.readFile('/engine.zip'))
}).catch(e=>{console.error(e.message);process.exitCode=1})
