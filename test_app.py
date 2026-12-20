import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import app

class GenerationTests(unittest.TestCase):
    def test_success_saves_image_and_workflow(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/'workflow.json').write_text((app.ROOT/'workflow.json').read_text())
            replies=[{'prompt_id':'test'}, {'test':{'status':{'status_str':'success'},'outputs':{'18':{'images':[{'filename':'test.png','type':'output','subfolder':''}]}}}}]
            class Response:
                def __enter__(self): return self
                def __exit__(self,*args): pass
                def read(self): return b'PNG-test'
            app.LOCK.acquire()
            with patch.object(app,'ROOT',root), patch.object(app,'request',side_effect=replies) as req, patch.object(app.urllib.request,'urlopen',return_value=Response()):
                app.generate('A watercolor fox')
            self.assertEqual(app.STATE['status'],'done')
            self.assertEqual((root/'outputs/test.png').read_bytes(),b'PNG-test')
            graph=json.loads((root/'outputs/test.json').read_text())
            self.assertEqual(graph['4']['inputs']['text'],'A watercolor fox')
            self.assertEqual(graph['6']['inputs']['width'],832)
            self.assertFalse(app.LOCK.locked())
    def test_backend_error_releases_generation_lock(self):
        app.LOCK.acquire()
        with patch.object(app,'request',side_effect=RuntimeError('backend unavailable')):
            app.generate('A watercolor fox')
        self.assertEqual(app.STATE['status'],'error')
        self.assertFalse(app.LOCK.locked())
    def test_progress_line_parsing(self):
        with app.STATE_LOCK:
            app.LOGS.clear()
            app.STATE.clear()
            app.STATE.update(status='running', stage='Starting generation…')
        app.parse_progress_line('[INFO] Requested to load MOSSImageTEModel_')
        self.assertEqual(app.STATE['stage'], 'Loading text encoder…')
        app.parse_progress_line('[INFO] Requested to load MOSSImage')
        self.assertEqual(app.STATE['stage'], 'Loading diffusion model…')
        app.parse_progress_line(' 45%|███████████████████▎ | 9/20 [00:58<01:11,  6.52s/it]')
        self.assertEqual(app.STATE['stage'], 'Sampling image…')
        self.assertEqual(app.STATE['step'], 9)
        self.assertEqual(app.STATE['total'], 20)
        self.assertEqual(app.STATE['percent'], 45)
        self.assertEqual(app.STATE['eta'], '01:11')
        self.assertEqual(app.STATE['rate'], '6.52s/it')
        app.parse_progress_line('100%|████████████████████| 20/20 [02:08<00:00,  6.40s/it]')
        self.assertEqual(app.STATE['stage'], 'Decoding image…')
    def test_list_history_returns_newest_first_with_prompts(self):
        import os
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            out = root / 'outputs'
            out.mkdir()
            (out / 'first.png').write_bytes(b'PNG1')
            (out / 'first.json').write_text(json.dumps({'4': {'inputs': {'text': 'A watercolor fox'}}}))
            os.utime(out / 'first.png', (1700000000, 1700000000))
            (out / 'second.png').write_bytes(b'PNG2')
            (out / 'second.json').write_text(json.dumps({'4': {'inputs': {'text': 'A calm mountain lake'}}}))
            os.utime(out / 'second.png', (1700000100, 1700000100))
            with patch.object(app, 'ROOT', root):
                items = app.list_history()
            self.assertEqual([i['id'] for i in items], ['second', 'first'])
            self.assertEqual(items[0]['prompt'], 'A calm mountain lake')
            self.assertEqual(items[1]['prompt'], 'A watercolor fox')

if __name__=='__main__': unittest.main()
