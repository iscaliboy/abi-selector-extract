'''Tests for ABI extraction, hashing, storage, and CLI output.'''

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from abiextract.cli import main
from abiextract.core import extract, keccak256
from abiextract.store import AbiStore

SAMPLE_ABI = [
    {
        'type': 'function',
        'name': 'transfer',
        'inputs': [{'name': 'to', 'type': 'address'}, {'name': 'amount', 'type': 'uint256'}],
        'outputs': [{'name': 'ok', 'type': 'bool'}],
    },
    {
        'type': 'event',
        'name': 'Transfer',
        'inputs': [
            {'indexed': True, 'name': 'from', 'type': 'address'},
            {'indexed': True, 'name': 'to', 'type': 'address'},
            {'indexed': False, 'name': 'amount', 'type': 'uint256'},
        ],
        'anonymous': False,
    },
    {'type': 'function', 'name': 'balanceOf', 'inputs': [{'name': 'owner', 'type': 'address'}], 'outputs': [{'name': 'balance', 'type': 'uint256'}]},
]


class KeccakTest(unittest.TestCase):
    def test_transfer_selector(self):
        digest = keccak256(b'transfer(address,uint256)').hex()
        self.assertEqual(digest[:8], 'a9059cbb')

    def test_transfer_event_topic(self):
        digest = keccak256(b'Transfer(address,address,uint256)').hex()
        self.assertEqual(digest, 'ddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef')


class ExtractTest(unittest.TestCase):
    def test_functions_and_events(self):
        functions, events = extract(SAMPLE_ABI)
        self.assertEqual([item['selector'] for item in functions], ['0xa9059cbb', '0x70a08231'])
        self.assertEqual(events[0]['topic'], '0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef')

    def test_tuple_signature(self):
        abi = [{'type': 'function', 'name': 'submit', 'inputs': [{'name': 'order', 'type': 'tuple', 'components': [{'name': 'price', 'type': 'uint256'}, {'name': 'qty', 'type': 'uint256'}]}]}]
        functions, _ = extract(abi)
        self.assertEqual(functions[0]['signature'], 'submit((uint256,uint256))')


class StoreTest(unittest.TestCase):
    def test_counts_after_save(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = AbiStore(Path(tmp) / 'abi.sqlite3')
            store.init()
            functions, events = extract(SAMPLE_ABI)
            abi_id = store.save('token.json', SAMPLE_ABI, functions, events)
            self.assertEqual(store.count_selectors(abi_id), 2)
            self.assertEqual(store.count_topics(abi_id), 1)


class CliTest(unittest.TestCase):
    def test_json_report_writes_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            abi_path = Path(tmp) / 'token.json'
            abi_path.write_text(json.dumps(SAMPLE_ABI), encoding='utf-8')
            db_path = Path(tmp) / 'abi.sqlite3'
            output = io.StringIO()
            with redirect_stdout(output):
                code = main([str(abi_path), '--json', '--db', str(db_path)])
            self.assertEqual(code, 0)
            report = json.loads(output.getvalue())
            self.assertEqual(report['selectors'][0]['selector'], '0xa9059cbb')
            self.assertTrue(db_path.exists())


if __name__ == '__main__':
    unittest.main()
