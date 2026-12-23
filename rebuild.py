from pathlib import Path
import zipfile, subprocess
with zipfile.ZipFile('code.zip','w',zipfile.ZIP_DEFLATED) as z:
    for p in sorted(Path('engine').rglob('*.py')):
        z.write(p,p.relative_to('engine').as_posix())
subprocess.run(['node','compile.cjs'],check=True)
