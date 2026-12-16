# abi-selector-extract

A small stdlib-only helper for reading an ABI JSON file and turning function and event signatures into the values Ethereum tooling expects. I wrote it while learning how 4-byte selectors and 32-byte event topics are derived.

## What it does

- Loads a JSON array in the usual ABI shape.
- Builds canonical signatures, including nested tuple types.
- Hashes each signature with a pure-Python Keccak-256 implementation.
- Prints function selectors as the first four bytes.
- Prints event topics as the full 32-byte hash.
- Saves each import to a local SQLite database.

## Usage

Run from a checkout with `PYTHONPATH=src`:

```sh
PYTHONPATH=src python -m abiextract token.abi.json --selectors
PYTHONPATH=src python -m abiextract token.abi.json --events --json
```

Sample selector output:

```text
0xa9059cbb  transfer(address,uint256)
0x70a08231  balanceOf(address)
```

## Edge cases

- Overloaded functions stay separate because the full signature is hashed.
- `anonymous` events still get a topic hash; the flag only affects log filtering.
- Tuple arrays keep their suffix, for example `tuple[]` becomes `(...)[]`.
- Duplicate ABI entries are stored per import instead of being merged.
- Invalid JSON or a non-array ABI exits with status 2.

## Storage and tests

The default database is `abiextract.sqlite3`. Use `--db PATH` to point somewhere else. Tables are `abi_files`, `selectors`, and `topics`.

```sh
python -m unittest discover -s tests -v
```

## Limitations

The Keccak code is pure Python and slower than native libraries. The tool does not call a node, verify bytecode, or decode calldata; it only extracts and stores signatures.
