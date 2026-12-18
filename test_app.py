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

if __name__=='__main__': unittest.main()
