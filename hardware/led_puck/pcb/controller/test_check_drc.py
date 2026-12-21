"""Fabrication gate regression tests; no KiCad installation required."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

GATE = Path(__file__).with_name('check_drc.py')


class FabricationGateTests(unittest.TestCase):
    def run_gate(self, data):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / 'drc.json'
            report.write_text(json.dumps(data))
            return subprocess.run([sys.executable, str(GATE), str(report)],
                                  capture_output=True, text=True)

    def test_clean_report_passes(self):
        result = self.run_gate(dict(violations=[], unconnected_items=[]))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_silkscreen_warnings_are_reported_but_allowed(self):
        result = self.run_gate(dict(violations=[dict(type='silk_over_copper', severity='warning')],
                                    unconnected_items=[]))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('silk_over_copper', result.stdout)

    def test_errors_and_dangling_tracks_block_export(self):
        for kind, severity in [('courtyards_overlap', 'error'), ('track_dangling', 'warning'),
                               ('shorting_items', 'error'), ('tracks_crossing', 'error'),
                               ('copper_edge_clearance', 'warning')]:
            with self.subTest(kind=kind):
                result = self.run_gate(dict(violations=[dict(type=kind, severity=severity)],
                                            unconnected_items=[]))
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn('BLOCKED', result.stdout)

    def test_unconnected_items_block_export(self):
        result = self.run_gate(dict(violations=[], unconnected_items=[dict(type='unconnected_items')]))
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn('BLOCKED', result.stdout)

    def test_incomplete_report_is_not_a_pass(self):
        result = self.run_gate({})
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn('BLOCKED', result.stdout)


if __name__ == '__main__':
    unittest.main()
