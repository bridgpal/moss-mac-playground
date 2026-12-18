"""Local prompt UI using only Python's standard library."""
import json, os, secrets, signal, socket, subprocess, threading, time, urllib.request, urllib.parse, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
ROOT = Path(__file__).resolve().parent
BACKEND = 'http://127.0.0.1:8190'
TOKEN = secrets.token_urlsafe(32)
LOCK = threading.Lock()
STATE = {'status': 'idle'}
def request(path, data=None):
    req = urllib.request.Request(BACKEND + path, data=None if data is None else json.dumps(data).encode(), headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req, timeout=60) as res: return json.load(res)
def generate(prompt):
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
                STATE.update(status='done', image='/outputs/'+filename)
                return
            time.sleep(2)
        raise TimeoutError('Generation timed out. Restart the app before trying again.')
    except Exception as e: STATE.update(status='error', error=str(e))
    finally: LOCK.release()
class Handler(BaseHTTPRequestHandler):
    def send(self, body, kind='application/json', status=200):
        self.send_response(status); self.send_header('Content-Type',kind)
        self.send_header('Cache-Control','no-store'); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        if self.path == '/': return self.send((ROOT/'index.html').read_text().replace('__TOKEN__',TOKEN).encode(),'text/html; charset=utf-8')
        if self.path == '/status': return self.send(json.dumps(STATE.copy()).encode())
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
        STATE.clear(); STATE.update(status='running')
        threading.Thread(target=generate,args=(prompt,),daemon=True).start()
        self.send(b'{}')
def main():
    with socket.socket() as probe:
        if probe.connect_ex(('127.0.0.1',8190)) == 0:
            raise SystemExit('Port 8190 is already in use. Stop the existing backend first.')
    server = ThreadingHTTPServer(('127.0.0.1',8188), Handler)
    comfy = ROOT/'.runtime/ComfyUI'
    env = dict(os.environ, HF_HUB_DISABLE_TELEMETRY='1', DO_NOT_TRACK='1', HF_HOME=str(ROOT/'.runtime/cache/huggingface'), TORCH_HOME=str(ROOT/'.runtime/cache/torch'), XDG_CACHE_HOME=str(ROOT/'.runtime/cache'))
    proc = subprocess.Popen([str(ROOT/'.venv/bin/python'), 'main.py','--listen','127.0.0.1','--port','8190','--preview-method','none','--use-pytorch-cross-attention','--force-fp16','--fp32-vae'],cwd=comfy,env=env)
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
