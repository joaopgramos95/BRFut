"""Generate a local, aggregate-only dashboard using the operator's Cloudflare login."""
import argparse, datetime, json, html, os, pathlib, shutil, subprocess
HERE = pathlib.Path(__file__).resolve().parent
def queries(days):
    cutoff = f"started >= unixepoch()-{days}*86400"
    selected = f"""WITH ranked AS (
    SELECT *,row_number() OVER(PARTITION BY player ORDER BY started,sid) AS visit FROM sessions
    WHERE started >= unixepoch()-90*86400), chosen AS (SELECT * FROM ranked WHERE {cutoff}) """
    metrics = """count(distinct player) players,count(distinct case when visit>1 then player end) returning_players,
    count(*) sessions,coalesce(sum(json_array_length(clubs)),0) careers,
    coalesce(sum(live),0) live,coalesce(sum(quick),0) quick,coalesce(sum(seasons),0) seasons,
    round(avg(seconds)) duration"""
    return [
      selected+f"SELECT {metrics} FROM chosen",
      selected+f"SELECT platform,{metrics} FROM chosen GROUP BY platform ORDER BY players DESC",
      selected+"SELECT country,count(distinct player) players,count(*) sessions FROM chosen GROUP BY country ORDER BY players DESC,sessions DESC,country LIMIT 15",
      selected+"SELECT j.value club,count(*) starts,count(distinct player) players FROM chosen,json_each(chosen.clubs) j GROUP BY j.value ORDER BY starts DESC,players DESC,club LIMIT 15",
      selected+"SELECT date(started,'unixepoch') day,count(distinct player) players,count(*) sessions,sum(json_array_length(clubs)) careers,sum(live+quick) matches,sum(seasons) seasons FROM chosen GROUP BY day ORDER BY day DESC"]
def render(rows,days):
    total, platforms, countries, clubs, daily=rows
    names=json.loads((HERE/'clubs.json').read_text())
    def duration(s):
        return '—' if s is None else '%dm %02ds'%divmod(int(s),60)
    for item in clubs:
        k=item['club']
        item['club']=names[k] if 0<=k<len(names) else 'Unknown'
    for item in platforms:item['duration']=duration(item['duration'])
    def table(title,data):
        if not data:return '<section><h2>'+title+'</h2>No sessions yet</section>'
        heads=''.join('<th>'+k.replace('_',' ').title()+'</th>' for k in data[0])
        body=''.join('<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in r.values())+'</tr>' for r in data)
        return f'<section><h2>{title}</h2><table><tr>{heads}</tr>{body}</table></section>'
    t=total[0]
    cards={'Unique devices':t['players'],'Returning devices':t['returning_players'],'Sessions':t['sessions'],
           'Average active time':duration(t['duration']),'Careers started':t['careers'],'Matches played':t['live']+t['quick'],
           'Seasons completed':t['seasons']}
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%d %b %Y · %H:%M UTC')
    return """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>BRFut · Player activity</title><style>
body{background:#041c20;color:#effff6;font:16px/1.45 system-ui;margin:4vw auto;padding:0 4vw;max-width:1120px}
em{color:#63fca5}h1{font-size:32px;letter-spacing:-1px}h2{font-size:18px;margin:0 0 14px}
p{color:#afcbc6}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px}article,section{padding:18px;background:#0b3031;border:1px solid #224948;border-radius:14px;overflow:auto}
article{font-size:13px;color:#c2e1d5}strong{display:block;font-size:26px;color:#70ffb0}section{margin-top:15px}table{border-collapse:collapse;width:100%;text-align:right;font-size:14px}
th,td{padding:8px;border-top:1px solid #23504d}th{color:#ffd95c}td:first-child,th:first-child{text-align:left}
</style>""" + f'<h1><em>BR</em>Fut · Player activity</h1><p>Last {days} days · {stamp} · Opted-in players only</p><main>' + ''.join(f'<article>{k}<strong>{v}</strong></article>' for k,v in cards.items()) + '</main>'+table('Platforms',platforms)+table('Starting clubs',clubs)+table('Player countries · ISO codes',countries)+table('Daily activity · UTC',daily)+"""<p>Players are distinct browser profiles or desktop installations. Returning means a second or later session within the retained 90 days. A player may appear in several country rows. Sessions start in a career. Active time excludes hidden windows and inactivity after five minutes. Live and quick matches count at result confirmation. Seasons count at successful rollover. Run the report again to refresh.</p></html>"""
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--days',type=int,choices=range(1,91),default=30,metavar='1–90')
    a.add_argument('--out',default='brfut-report.html')
    args=a.parse_args()
    command=[os.environ.get('WRANGLER') or shutil.which('wrangler') or 'wrangler','d1','execute','brfut-analytics','--remote','--json','--command',';\n'.join(queries(args.days))]
    result=json.loads(subprocess.check_output(command,cwd=HERE))
    pathlib.Path(args.out).write_text(render([r['results'] for r in result],args.days),encoding='utf-8')
