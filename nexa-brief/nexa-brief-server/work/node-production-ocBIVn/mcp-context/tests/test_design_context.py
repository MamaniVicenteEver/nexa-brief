"""Run with PYTHONPATH pointing at the server snapshot, using its venv."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / 'src/core/agent/design_context.py'
spec = importlib.util.spec_from_file_location('design_context_candidate', MODULE)
dc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dc)


class Discovery(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        src = Path(self.tmp.name) / 'src'
        self.templates = src / 'templates'
        self.templates.mkdir(parents=True)
        self.pkg = src / 'designs/nodeaction/vida-en-escena'
        (self.pkg / 'agent-flow/prompts').mkdir(parents=True)
        (self.pkg / 'showcase').mkdir()
        (self.pkg / 'design.json').write_text(json.dumps({'id': 'vida-en-escena', 'agent_scene_schema': 'episode-v1'}))
        flow = {'version':1, 'scene_schema':'episode-v1','review_formats':['16x9'],
                'fixed_duration_seconds':[128,128],'research_limits':{},'media_limits':{},
                'stages':[{'id':'research','prompt':'research.md'},{'id':'media','prompt':'media.md'}]}
        (self.pkg / 'agent-flow/flow.json').write_text(json.dumps(flow))
        (self.pkg / 'agent-flow/prompts/media.md').write_text('Use resource IDs.')
        self.catalog = self.pkg / 'showcase/catalog.json'
        self.write_catalog([{'id':'actions.walk', 'label':'Walk', 'summary':'Motion', 'kind':'component',
                             'preview_url':'/private', 'example':{'file':'/secret'},
                             'params':{'speed':{'type':'number','default':1},'asset':{'default':'/secret'}}},
                            {'id':'actions.run','label':'Run','summary':'Fast','kind':'component'}])

    def tearDown(self): self.tmp.cleanup()

    def write_catalog(self, entries):
        self.catalog.write_text(json.dumps({'design_id':'vida-en-escena','entries':entries}))

    def test_prompt_and_page_and_detail(self):
        self.assertEqual(dc.stage(self.templates,'vida-en-escena','media')['instructions'],'Use resource IDs.')
        page = dc.components(self.templates,'vida-en-escena',limit=1)
        self.assertEqual((page['total'], page['next_offset']), (2,1))
        detail = dc.component(self.templates,'vida-en-escena','actions.walk')
        serialized = json.dumps(detail)
        self.assertNotIn('/secret', serialized)
        self.assertNotIn('/private', serialized)
        self.assertEqual(detail['component']['params']['speed']['default'],1)
        self.assertFalse(detail['creation_supported'])

    def test_untrusted_inputs_and_symlinks(self):
        for ident in ('../x','other'):
            with self.assertRaises(LookupError): dc.stage(self.templates,ident,'media')
        with self.assertRaises(LookupError): dc.stage(self.templates,'vida-en-escena','../../secret')
        for query in ('/secret','../private'):
            with self.assertRaises(ValueError): dc.components(self.templates,'vida-en-escena',query)
        with self.assertRaises(ValueError): dc.components(self.templates,'vida-en-escena',limit=True)
        self.catalog.unlink()
        self.catalog.symlink_to(self.pkg / 'design.json')
        with self.assertRaises(ValueError): dc.components(self.templates,'vida-en-escena')


if __name__ == '__main__': unittest.main()
