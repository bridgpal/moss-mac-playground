import json, urllib.request
from pathlib import Path
control = Path(__file__).resolve().parent/'.runtime/control.json'
if not control.exists():
    print('Playground is not running.'); raise SystemExit(0)
try:
    token = json.loads(control.read_text())['token']
    req = urllib.request.Request('http://127.0.0.1:8188/stop', data=b'{}', headers={'X-Token':token})
    urllib.request.urlopen(req, timeout=10).close()
    print('Stopping playground and model server.')
except OSError as e:
    raise SystemExit(f'Could not reach playground: {e}. Check its terminal.')
