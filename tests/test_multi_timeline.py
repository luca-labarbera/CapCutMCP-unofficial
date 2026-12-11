import json
import tempfile
import unittest
from pathlib import Path

from multi_timeline import combine_timelines


class MultiTimelineTest(unittest.TestCase):
    def test_combines_without_modifying_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sources = []
            for name in ('one', 'two'):
                source = root / name
                (source / 'assets').mkdir(parents=True)
                (source / 'assets' / 'clip.mp4').write_bytes(b'video')
                (source / 'draft_info.json').write_text(json.dumps({'id': name, 'materials': {'videos': [{'path': str(source / 'assets' / 'clip.mp4')}]}}))
                sources.append(source)
            output = root / 'output'
            combine_timelines(sources, output, ['Primo', 'Secondo'])
            project = json.loads((output / 'Timelines' / 'project.json').read_text())
            layout = json.loads((output / 'timeline_layout.json').read_text())
            self.assertEqual([t['name'] for t in project['timelines']], ['Primo', 'Secondo'])
            self.assertEqual(layout['dockItems'][0]['timelineIds'], [t['id'] for t in project['timelines']])
            for entry in project['timelines']:
                data = json.loads((output / 'Timelines' / entry['id'] / 'draft_info.json').read_text())
                self.assertTrue(Path(data['materials']['videos'][0]['path']).is_file())
            self.assertEqual(json.loads((sources[0] / 'draft_info.json').read_text())['id'], 'one')
            with self.assertRaises(ValueError):
                combine_timelines(sources, output, ['Primo', 'Secondo'])


if __name__ == '__main__':
    unittest.main()
