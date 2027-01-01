import gzip,json,re,pickle,gc
import voice,base64
from pathlib import Path
from urllib.parse import parse_qs,urlsplit,unquote
from fm.web import server
from fm import world,editor,search,commercial,faces,legends,genlogo
from fm.season import Game
from fm import academy,stylefit,positions
def clear_caches():
    academy._POOLS.clear()
    stylefit._CACHE.clear()
    positions._FIT_CACHE.clear()
    search.fold.cache_clear()
    u20._CACHE.clear()
    butterfly._CACHE.clear()

aliases,sponsors,makers=json.loads(Path('/br/extras.json').read_bytes())
badges=json.loads(Path('/br/badges.json').read_bytes())
portraits=json.loads(Path('/br/portraits.json').read_bytes())
search._alias_table=lambda:aliases
def logo(self,name):
    name=commercial.clean_partner(name) or name
    return makers.get(name.lower().replace(' ','_').replace('/','_')) or (partners.get(name) or [sponsors.get(name)])[0]
commercial.Market.logo=logo
partners=json.loads(Path('/br/partners.json').read_bytes())
def versions(self,name):
    name=commercial.clean_partner(name) or name
    return partners.get(name) or ([logo(self,name)] if logo(self,name) else [])
commercial.Market.logo_versions=versions
faces.has_photo=lambda p:p.id in portraits
def base(ledger=None, women=False):
    if women:
        with gzip.open("/br/women.bin","rb") as f:
            return pickle.load(f)
    with gzip.open('/br/start.bin','rb') as f:
        w=pickle.load(f)
    editor.apply(w)
    return w
world.load=base
server.App._reload_base=lambda self:None
app=server.App(None)
def image(m):
    mode,key=m.groups()
    key=unquote(re.sub(r'&n=\d+$','',key))
    if mode=='badge?club':return badges.get(key,'/blank.svg')
    if mode=='brand?name':
        asset=logo(None,key)
        if asset:
            files=versions(None,key)
            return asset+('?n='+str(len(files))+'&alts='+','.join(files) if len(files)>1 else '')
        if app.game and genlogo.is_generic(app.game.market,key):
            return 'data:image/svg+xml;base64,'+base64.b64encode(genlogo.svg(key).encode()).decode()
        return '/blank.svg'
    return '/portrait/'+','.join(map(str,portraits[key])) if key in portraits else '/blank.svg'
pattern=re.compile(r'"/img/(badge\?club|brand\?name|face\?player)=([^"]*)"')
def action(raw):
    path,body=json.loads(raw)
    if path=="/api/music/services":
        from fm.music import SERVICES
        return json.dumps([{k:s[k] for k in ("name","url","playlist","by")} for s in SERVICES.values()])
    if path=="/voice/next": return json.dumps(voice.next_prompt())
    if path=="/voice/check": return json.dumps(voice.check(body))
    u=urlsplit(path)
    if body is not None:
        if u.path in ['/api/save','/api/load']:
            name=body.get('name') or 'career'
            if '/' in name or '\\' in name or len(name.encode())>140 or not name.strip(): raise ValueError("Use a short save name without slashes.")
        if u.path in ['/api/new','/api/load']:
            if u.path=='/api/load' and not (server.SAVES/(name+'.fm.gz')).exists():raise ValueError("Save not found in this browser.")
            voice.pending.clear()
            app.game=app.world=app.last_match=None
            if u.path=='/api/load': app.base=None
            clear_caches()
            gc.collect()
        result=app.post(u.path,body)
    else:
        result=app.get(u.path,parse_qs(u.query))
    return encode_result(result)

def encode_result(result):
    return pattern.sub(lambda m:json.dumps(image(m)),json.dumps(result,default=str,ensure_ascii=False))

def mobile_estimator(women=False):
    if academy._ESTIMATOR is None:
        academy._ESTIMATOR={}
    if women not in academy._ESTIMATOR:
        from fm import attributes
        a=attributes.Estimator({},women=women)
        filename='women-donors.bin' if women else 'donors.bin'
        with gzip.open('/br/'+filename,'rb') as f:
            a.donors,a.ages,a.ovr_range=pickle.load(f)
        academy._ESTIMATOR[women]=a
    return academy._ESTIMATOR[women]
academy._estimator=mobile_estimator
legends._estimator=mobile_estimator

# Run each mobile operation to a safe boundary before yielding to the browser.
from fm import u20,butterfly

def prepare_break():
    g=app.g()
    if not server.season_break(g) or getattr(g,'replay',None) or getattr(g,'live',None):
        raise ValueError("Finish the remaining matches first.")
    # The editor may have left a second, pristine 42,000-player world open.
    app.base=None
    stylefit._CACHE.clear()
    positions._FIT_CACHE.clear()
    u20._CACHE.clear()
    butterfly._CACHE.clear()
    gc.collect()
    return g.year

def year_steps():
    yield from server.year_steps(app.g())


def calendar_steps(raw):
    g = app.g()
    body = json.loads(raw)
    if getattr(g, 'live', None) or getattr(g, 'replay', None):
        yield action(json.dumps(['/api/advance', body]))
        return
    for item in server.calendar_steps(g, body):
        yield encode_result(item) if isinstance(item, dict) else ''
