import unittest
import os
import json
from pathlib import Path
from fleet import exercise, ports, wait_for


class Tests(unittest.TestCase):
    def validate(self, run):
        self.assertEqual(run['network'], 'regtest')
        events = run['events']
        self.assertEqual(len(events), 8)
        for i, snapshot in enumerate(events):
            nodes = snapshot['nodes']
            self.assertEqual([s['site'] for s in nodes], ['Atlas', 'Bale', 'Cinder'])
            self.assertEqual(nodes[1]['tip'] is None, i in (4, 5))
            live = [s for s in nodes if s['tip']]
            self.assertEqual(len({s['tip'] for s in live}), 1)
            self.assertTrue(all(len(s['tip']) == 64 for s in live))
            self.assertEqual({s['height'] for s in live}, {sum(s['generated'] for s in nodes)})
        self.assertEqual([n['generated'] for n in events[-1]['nodes']],
                         [run['batch'] * x for x in (1, 2, 2)])
        self.assertEqual(events[5]['nodes'][0]['tip'], events[6]['nodes'][1]['tip'])

    def test_recording(self):
        self.validate(json.loads(Path('site/run.json').read_text()))

    def test_limits(self):
        for n in (0, 51, -1):
            with self.assertRaises(ValueError):
                exercise(n)

    def test_ports(self):
        self.assertEqual(len(set(ports(6))), 6)

    def test_finite_wait(self):
        with self.assertRaises(TimeoutError):
            wait_for(lambda: False, seconds=0)

    @unittest.skipUnless(os.environ.get('VERVET_TEST') == '1', 'requires local Bitcoin Core binaries')
    def test_live(self):
        self.validate(exercise(2))

