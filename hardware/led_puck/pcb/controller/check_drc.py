#!/usr/bin/env python3
"""Reject unsafe fabrication exports from KiCad's JSON DRC report.

Only silkscreen warnings are allowed. This is a DRC gate, not a component
qualification, mechanical-fit, thermal, or electrical-design sign-off.
"""
from collections import Counter
import json
from pathlib import Path
import sys


def main(path):
    try:
        report = json.loads(Path(path).read_text())
        violations = report['violations']
        unconnected = report['unconnected_items']
        if not isinstance(violations, list) or not isinstance(unconnected, list):
            raise ValueError('Expected DRC item lists')
        allowed = {'silk_over_copper', 'silk_edge_clearance', 'silk_overlap'}
        blocked = [item for item in violations
                   if not (item['severity'] == 'warning' and item['type'] in allowed)]
        counts = Counter(item['type'] for item in violations)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print('FAB EXPORT BLOCKED: invalid DRC report:', error)
        return 1
    print('DRC:', dict(sorted(counts.items())), 'unconnected:', len(unconnected))
    if blocked or unconnected:
        print('FAB EXPORT BLOCKED: %d violations, %d unconnected items' %
              (len(blocked), len(unconnected)))
        return 1
    print('DRC export gate passed; component qualification is still required.')
    return 0


if __name__ == '__main__':
    if len(sys.argv) != 2:
        print('Usage: check_drc.py <KiCad DRC JSON report>')
        sys.exit(1)
    sys.exit(main(sys.argv[1]))
