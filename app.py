"""Local prompt UI using only Python's standard library."""
import collections, json, os, re, secrets, signal, socket, subprocess, sys, threading, time, urllib.request, urllib.parse, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
ROOT = Path(__file__).resolve().parent
BACKEND = 'http://127.0.0.1:8190'
TOKEN = secrets.token_urlsafe(32)
LOCK = threading.Lock()
STATE_LOCK = threading.Lock()
STATE = {'status': 'idle'}
LOGS = collections.deque(maxlen=40)
TQDM_RE = re.compile(r'(\d+)%\|[^|]*\|\s*(\d+)/(\d+)\s*\[([^\]<]+)(?:<([^,\]]+))?(?:,\s*([^\]]+))?\]')

def parse_progress_line(line):
    clean = line.strip()
    if not clean:
        return
    m = TQDM_RE.search(clean)
    with STATE_LOCK:
        if m:
            pct, step, total = int(m.group(1)), int(m.group(2)), int(m.group(3))
            elapsed = (m.group(4) or '').strip()
            eta = (m.group(5) or '').strip()
            rate = (m.group(6) or '').strip()
            if LOGS and TQDM_RE.search(LOGS[-1]):
                LOGS[-1] = clean
            else:
                LOGS.append(clean)
            if STATE.get('status') == 'running':
                stage = 'Decoding image…' if step >= total and total > 0 else 'Sampling image…'
                STATE.update(
                    stage=stage,
                    step=step,
                    total=total,
                    percent=pct,
                    elapsed=elapsed,
                    eta='' if eta == '?' else eta,
                    rate='' if '?' in rate else rate,
                    logs=list(LOGS),
                )
            return
        LOGS.append(clean)
        if STATE.get('status') != 'running':
            return
        if 'got prompt' in clean:
            STATE['stage'] = 'Encoding prompt…'
        elif 'VAE load device:' in clean:
            STATE['stage'] = 'Loading VAE…'
        elif 'Requested to load MOSSImageTEModel' in clean:
            STATE['stage'] = 'Loading text encoder…'
        elif 'CLIP/text encoder model load device:' in clean:
            STATE['stage'] = 'Encoding prompt…'
        elif 'Requested to load MOSSImage' in clean:
            STATE['stage'] = 'Loading diffusion model…'
        elif 'loaded completely' in clean and STATE.get('stage') == 'Loading diffusion model…':
            STATE['stage'] = 'Starting sampling…'
        elif 'Requested to load AutoencoderKL' in clean:
            STATE['stage'] = 'Decoding image…'
        elif 'Prompt executed in' in clean:
            STATE['stage'] = 'Saving image…'
        STATE['logs'] = list(LOGS)

def watch_backend(stream):
    buf = []
    while True:
        chunk = stream.read(1)
        if not chunk:
            break
        try:
            sys.stdout.buffer.write(chunk)
            sys.stdout.buffer.flush()
        except Exception:
            pass
        if chunk in (b'\r', b'\n'):
            if buf:
                parse_progress_line(b''.join(buf).decode('utf-8', errors='replace'))
                buf.clear()
        else:
            buf.append(chunk)
    if buf:
        parse_progress_line(b''.join(buf).decode('utf-8', errors='replace'))

def list_history():
    out = ROOT / 'outputs'
    if not out.is_dir():
        return []
    items = []
    pngs = [p for p in out.iterdir() if p.is_file() and p.suffix == '.png']
    pngs.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    for p in pngs:
        prompt = ''
        meta = p.with_suffix('.json')
        if meta.is_file():
            try:
                graph = json.loads(meta.read_text())
                prompt = str(graph.get('4', {}).get('inputs', {}).get('text', ''))
            except Exception:
                prompt = ''
        items.append({
            'id': p.stem,
            'image': '/outputs/' + p.name,
            'prompt': prompt,
            'created': int(p.stat().st_mtime),
        })
    return items

def request(path, data=None):
    req = urllib.request.Request(BACKEND + path, data=None if data is None else json.dumps(data).encode(), headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req, timeout=60) as res: return json.load(res)

def generate(prompt):
    started = time.time()
    try:
        graph = json.loads((ROOT/'workflow.json').read_text())
        graph['4']['inputs']['text'] = prompt
        graph['16']['inputs']['seed'] = secrets.randbits(63)
        job = request('/prompt', {'prompt':graph})['prompt_id']
        deadline = time.monotonic() + 3600
        while time.monotonic() < deadline:
            result = request('/history/' + job).get(job)
            if result:
                if result['status']['status_str'] != 'success': raise RuntimeError('Generation failed. See the terminal for model errors.')
                item = result['outputs']['18']['images'][0]
                query = urllib.parse.urlencode(item)
                filename = job + '.png'
                out = ROOT/'outputs'; out.mkdir(exist_ok=True)
                with urllib.request.urlopen(BACKEND + '/view?' + query, timeout=60) as res:
                    (out/filename).write_bytes(res.read())
                (out/(job+'.json')).write_text(json.dumps(graph, indent=2))
                duration = round(time.time() - started, 1)
                with STATE_LOCK:
                    STATE.update(status='done', image='/outputs/'+filename, prompt=prompt, duration=duration, stage='Done', percent=100, logs=list(LOGS))
                return
            time.sleep(2)
        raise TimeoutError('Generation timed out. Restart the app before trying again.')
    except Exception as e:
        with STATE_LOCK:
            STATE.update(status='error', error=str(e), logs=list(LOGS))
    finally: LOCK.release()

class Handler(BaseHTTPRequestHandler):
    def send(self, body, kind='application/json', status=200):
        self.send_response(status); self.send_header('Content-Type',kind)
        self.send_header('Cache-Control','no-store'); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        if self.path == '/': return self.send((ROOT/'index.html').read_text().replace('__TOKEN__',TOKEN).encode(),'text/html; charset=utf-8')
        if self.path == '/status':
            with STATE_LOCK:
                payload = STATE.copy()
            return self.send(json.dumps(payload).encode())
        if self.path == '/history':
            return self.send(json.dumps(list_history()).encode())
        if self.path.startswith('/outputs/'):
            name = self.path.removeprefix('/outputs/')
            if '/' not in name and name.endswith('.png'):
                p = ROOT/'outputs'/name
                if p.is_file(): return self.send(p.read_bytes(),'image/png')
        self.send(b'{}',status=404)
    def do_POST(self):
        if self.path not in ('/generate','/stop') or self.headers.get('X-Token') != TOKEN:
            return self.send(b'{}',status=403)
        if self.path == '/stop':
            self.send(b'{}')
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        try:
            length = int(self.headers.get('Content-Length','0'))
            if not 0 < length <= 20000: raise ValueError('Invalid request size')
            prompt = json.loads(self.rfile.read(length))['prompt']
            if not isinstance(prompt,str) or not prompt.strip() or len(prompt)>10000: raise ValueError('Enter a prompt of 1–10,000 characters')
        except (ValueError,KeyError,TypeError) as e: return self.send(json.dumps({'error':str(e)}).encode(),status=400)
        if not LOCK.acquire(False): return self.send(b'{"error":"Already generating"}',status=409)
        with STATE_LOCK:
            LOGS.clear()
            STATE.clear()
            STATE.update(status='running', stage='Starting generation…', started_at=time.time(), prompt=prompt, logs=[])
        threading.Thread(target=generate,args=(prompt,),daemon=True).start()
        self.send(b'{}')

def main():
    with socket.socket() as probe:
        if probe.connect_ex(('127.0.0.1',8190)) == 0:
            raise SystemExit('Port 8190 is already in use. Stop the existing backend first.')
    server = ThreadingHTTPServer(('127.0.0.1',8188), Handler)
    comfy = ROOT/'.runtime/ComfyUI'
    env = dict(os.environ, PYTHONUNBUFFERED='1', HF_HUB_DISABLE_TELEMETRY='1', DO_NOT_TRACK='1', HF_HOME=str(ROOT/'.runtime/cache/huggingface'), TORCH_HOME=str(ROOT/'.runtime/cache/torch'), XDG_CACHE_HOME=str(ROOT/'.runtime/cache'))
    proc = subprocess.Popen([str(ROOT/'.venv/bin/python'), 'main.py','--listen','127.0.0.1','--port','8190','--preview-method','none','--use-pytorch-cross-attention','--force-fp16','--fp32-vae'],cwd=comfy,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,bufsize=0)
    threading.Thread(target=watch_backend,args=(proc.stdout,),daemon=True).start()
    control = ROOT/'.runtime/control.json'
    control.write_text(json.dumps({'token':TOKEN}))
    control.chmod(0o600)
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    try:
        for _ in range(180):
            if proc.poll() is not None: raise RuntimeError('ComfyUI failed to start; check terminal output.')
            try: request('/system_stats'); break
            except Exception: time.sleep(1)
        else: raise RuntimeError('ComfyUI startup timed out.')
        print('Open http://127.0.0.1:8188 — Ctrl+C stops both servers.',flush=True)
        webbrowser.open('http://127.0.0.1:8188')
        server.serve_forever()
    except KeyboardInterrupt: pass
    finally:
        control.unlink(missing_ok=True)
        server.server_close(); proc.terminate()
        try: proc.wait(timeout=15)
        except subprocess.TimeoutExpired: proc.kill(); proc.wait()
if __name__ == '__main__': main()
