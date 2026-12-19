import os, json, secrets, subprocess, threading, time
from pathlib import Path
from functools import wraps
from flask import Flask, request, redirect, url_for, session, flash, render_template_string
from werkzeug.utils import secure_filename

DATA = Path(os.getenv('DATA_DIR', './data')).expanduser(); DATA.mkdir(parents=True, exist_ok=True)
VIDEO_DIR = DATA / 'web_videos'; VIDEO_DIR.mkdir(exist_ok=True)
PLAYLIST = DATA / 'web_playlist.json'; KEY_FILE = DATA / '.web_stream_key'; META_FILE = DATA / 'web_metadata.json'; LOG_FILE = DATA / 'web_ffmpeg.log'
MAX_BYTES = 2_000_000_000
app = Flask(__name__); app.secret_key = os.getenv('WEB_SECRET', secrets.token_hex(32))
app.config['MAX_CONTENT_LENGTH'] = MAX_BYTES + 20*1024*1024
ADMIN_USER = os.getenv('WEB_ADMIN_USER', 'admin'); ADMIN_PASSWORD = os.getenv('WEB_ADMIN_PASSWORD', '')
RTMP = 'rtmp://a.rtmp.youtube.com/live2/'
lock = threading.RLock(); process = None; worker = None; stop_event = threading.Event(); status = 'Stopped'

HTML = '''<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><title>DHARMU YT LIVE</title><style>
*{box-sizing:border-box}body{margin:0;background:#0c1020;color:#f4f5ff;font:15px Arial}header{padding:22px;background:linear-gradient(120deg,#171c39,#33205c);border-bottom:1px solid #34395d}h1{margin:0;font-size:24px}small{color:#b7bddb}.wrap{max-width:850px;margin:22px auto;padding:0 14px}.card{background:#171d33;border:1px solid #303957;border-radius:15px;padding:18px;margin:14px 0}.row{display:flex;gap:10px;flex-wrap:wrap;align-items:center}.btn{border:0;border-radius:9px;padding:11px 16px;background:#6956e8;color:white;font-weight:bold;cursor:pointer}.danger{background:#c43e58}.green{background:#16875d}input,textarea{width:100%;padding:12px;border-radius:8px;border:1px solid #46506f;background:#0e1428;color:white;margin:7px 0 12px}label{font-weight:bold}.muted{color:#aeb6d5}.item{padding:10px;border-bottom:1px solid #303957}.pill{background:#283c36;color:#8bf0bd;padding:6px 10px;border-radius:20px}.warning{color:#ffd58b}a{color:#b9b1ff}</style></head><body><header><div class="wrap"><h1>⚡ SDW DHARMU · YT LIVE</h1><small>Video playlist · YouTube streaming control</small></div></header><main class="wrap">{% with messages=get_flashed_messages() %}{% for m in messages %}<div class="card">{{m}}</div>{% endfor %}{% endwith %}
<div class="card"><div class="row"><h2 style="margin:0">Dashboard</h2><span class="pill">{{status}}</span><span class="muted">{{count}} / 40 videos</span></div><p class="muted">Stream status: {{status}}</p><form method="post" action="/start" class="row"><button class="btn green">▶ START LIVE</button></form><form method="post" action="/stop" style="margin-top:9px"><button class="btn danger">■ STOP LIVE</button></form></div>
<div class="card"><h2>Upload videos</h2><p class="muted">MP4, MOV, MKV, WEBM · max 2,000 MB per file. Hosting provider limits still apply.</p><form method="post" action="/upload" enctype="multipart/form-data"><input type="file" name="videos" accept="video/*" multiple required><button class="btn">Upload to playlist</button></form></div>
<div class="card"><h2>Playlist</h2>{% for v in videos %}<div class="item">{{loop.index}}. {{v}} <form method="post" action="/delete/{{loop.index0}}" style="display:inline"><button class="btn danger" style="padding:6px 9px">Remove</button></form></div>{% else %}<p class="muted">Playlist is empty.</p>{% endfor %}<form method="post" action="/clear" style="margin-top:12px"><button class="btn danger">Clear playlist</button></form></div>
<div class="card"><h2>YouTube settings</h2><form method="post" action="/settings"><label>Stream Key</label><input type="password" name="stream_key" placeholder="Paste YouTube stream key to save"><label>Live title</label><input name="title" value="{{meta.title}}"><label>Description</label><textarea name="description" rows="4">{{meta.description}}</textarea><label>Tags (comma separated)</label><input name="tags" value="{{meta.tags}}"><button class="btn">Save settings</button></form><p class="warning">Manual Stream Key mode does not automatically update YouTube title/description/thumbnail. Set those in YouTube Studio.</p></div>
<div class="card"><h2>FFmpeg log</h2><pre style="white-space:pre-wrap;overflow-wrap:anywhere;color:#bfc8e8">{{log}}</pre><a href="/logout">Log out</a></div><p class="muted">Keep your Stream Key and admin password private.</p></main></body></html>'''
LOGIN='''<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><style>body{background:#0c1020;color:white;font:16px Arial}.box{max-width:380px;margin:18vh auto;background:#171d33;padding:25px;border-radius:15px}input,button{width:100%;padding:13px;margin:8px 0;border-radius:8px}input{background:#0e1428;color:white;border:1px solid #46506f}button{background:#6956e8;color:white;border:0;font-weight:bold}</style></head><body><div class="box"><h2>SDW DHARMU Login</h2><form method="post"><input name="username" placeholder="Admin username"><input name="password" type="password" placeholder="Password"><button>Login</button></form><p>{{error}}</p></div></body></html>'''

def auth(f):
 @wraps(f)
 def w(*a,**k):
  if not session.get('ok'): return redirect('/login')
  return f(*a,**k)
 return w

def playlist():
 try: return [x for x in json.loads(PLAYLIST.read_text()) if Path(x).is_file()]
 except Exception: return []
def save(items): PLAYLIST.write_text(json.dumps(items,indent=2))
def metadata():
 try: return json.loads(META_FILE.read_text())
 except Exception: return {'title':'DHARMU LIVE','description':'Welcome to DHARMU LIVE!','tags':''}
def run_loop(files,key):
 global process,status
 concat=DATA/'web_concat.txt'
 concat.write_text(''.join("file '"+str(Path(f).resolve()).replace("'", "'\\''")+"'\\n" for f in files))
 cmd=['ffmpeg','-hide_banner','-loglevel','warning','-re','-stream_loop','-1','-f','concat','-safe','0','-i',str(concat),'-map','0:v:0','-map','0:a:0?','-c:v','libx264','-preset','veryfast','-tune','zerolatency','-pix_fmt','yuv420p','-r','30','-g','60','-b:v','2500k','-maxrate','2500k','-bufsize','5000k','-c:a','aac','-b:a','128k','-ar','44100','-ac','2','-f','flv',RTMP+key]
 while not stop_event.is_set():
  with open(LOG_FILE,'ab') as log:
   process=subprocess.Popen(cmd,stdout=log,stderr=log)
   with lock: status='Live process running'
   while process.poll() is None and not stop_event.wait(1): pass
   if process.poll() is None: process.terminate()
   try: process.wait(timeout=8)
   except subprocess.TimeoutExpired: process.kill()
  if stop_event.is_set(): break
  time.sleep(5)
 with lock: process=None; status='Stopped'

@app.get('/login')
def login(): return render_template_string(LOGIN,error='')
@app.post('/login')
def do_login():
 if not ADMIN_PASSWORD: return render_template_string(LOGIN,error='Set WEB_ADMIN_PASSWORD in hosting Environment first.')
 if request.form.get('username')==ADMIN_USER and secrets.compare_digest(request.form.get('password',''),ADMIN_PASSWORD): session['ok']=True; return redirect('/')
 return render_template_string(LOGIN,error='Wrong username or password')
@app.get('/logout')
def logout(): session.clear(); return redirect('/login')
@app.get('/')
@auth
def home():
 meta=metadata(); return render_template_string(HTML,status=status,count=len(playlist()),videos=[Path(x).name for x in playlist()],meta=meta,log=LOG_FILE.read_text(errors='replace')[-5000:] if LOG_FILE.exists() else 'No log yet.')
@app.post('/settings')
@auth
def settings():
 key=request.form.get('stream_key','').strip()
 if key: KEY_FILE.write_text(key); KEY_FILE.chmod(0o600)
 m={'title':request.form.get('title','')[:100],'description':request.form.get('description','')[:5000],'tags':request.form.get('tags','')[:500]}; META_FILE.write_text(json.dumps(m,indent=2)); flash('Settings saved.'); return redirect('/')
@app.post('/upload')
@auth
def upload():
 files=request.files.getlist('videos'); items=playlist()
 for f in files:
  if not f or not f.filename: continue
  name=secure_filename(f.filename); ext=Path(name).suffix.lower()
  if ext not in {'.mp4','.mov','.mkv','.webm','.m4v'}: continue
  if len(items)>=40: break
  dest=VIDEO_DIR/(str(int(time.time()*1000))+'_'+name); f.save(dest)
  if dest.stat().st_size>MAX_BYTES: dest.unlink(missing_ok=True); continue
  items.append(str(dest))
 save(items); flash(f'Uploaded. Playlist: {len(items)}/40'); return redirect('/')
@app.post('/delete/<int:i>')
@auth
def delete(i):
 if status!='Stopped': flash('Stop the stream before editing playlist.'); return redirect('/')
 items=playlist()
 if 0<=i<len(items): Path(items.pop(i)).unlink(missing_ok=True); save(items)
 return redirect('/')
@app.post('/clear')
@auth
def clear():
 if status!='Stopped': flash('Stop stream first.'); return redirect('/')
 for p in playlist(): Path(p).unlink(missing_ok=True)
 save([]); return redirect('/')
@app.post('/start')
@auth
def start():
 global worker,status
 with lock:
  if worker and worker.is_alive(): flash('Stream already running.'); return redirect('/')
  files=playlist(); key=KEY_FILE.read_text().strip() if KEY_FILE.exists() else ''
  if not files or not key: flash('Add videos and save Stream Key first.'); return redirect('/')
  if not __import__('shutil').which('ffmpeg'): flash('FFmpeg is missing from hosting image.'); return redirect('/')
  stop_event.clear(); status='Starting'; worker=threading.Thread(target=run_loop,args=(files,key),daemon=True); worker.start()
 flash('Stream process started. Confirm LIVE preview in YouTube Studio.'); return redirect('/')
@app.post('/stop')
@auth
def stop():
 stop_event.set(); flash('Stop requested.'); return redirect('/')
@app.errorhandler(413)
def too_large(e): return 'Upload exceeds the configured 2GB file limit or hosting request limit.',413
if __name__=='__main__': app.run(host='0.0.0.0',port=int(os.getenv('PORT','10000')))
