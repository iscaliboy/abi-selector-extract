'''Command line interface for ABI extraction.'''

import argparse
import json
import sys
from pathlib import Path

from .core import extract, load_abi
from .store import AbiStore


def build_parser():
    parser = argparse.ArgumentParser(prog='abiextract', description='Extract selectors and event topics from an ABI JSON file.')
    parser.add_argument('abi', type=Path, help='Path to an ABI JSON array')
    parser.add_argument('--selectors', action='store_true', help='Print function selectors')
    parser.add_argument('--events', action='store_true', help='Print event topics')
    parser.add_argument('--db', type=Path, default=Path('abiextract.sqlite3'), help='SQLite database path')
    parser.add_argument('--json', action='store_true', help='Print a JSON report')
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        abi = load_abi(args.abi)
        functions, events = extract(abi)
        store = AbiStore(args.db)
        store.init()
        abi_id = store.save(args.abi, abi, functions, events)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print('abiextract: ' + str(error), file=sys.stderr)
        return 2
    if args.json:
        report = {'abi_id': abi_id, 'selectors': functions, 'events': events}
        print(json.dumps(report, indent=2))
        return 0
    show_selectors = args.selectors or not args.events
    show_events = args.events or not args.selectors
    if show_selectors:
        for item in functions:
            print(item['selector'] + '  ' + item['signature'])
    if show_events:
        for item in events:
            print(item['topic'] + '  ' + item['signature'])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
