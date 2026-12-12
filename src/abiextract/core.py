'''Keccak-256 hashing and ABI signature extraction.'''

import json
from pathlib import Path

MASK = (1 << 64) - 1
RATE = 136
ROTATIONS = (
    (0, 36, 3, 41, 18),
    (1, 44, 10, 45, 2),
    (62, 6, 43, 15, 61),
    (28, 55, 25, 21, 56),
    (27, 20, 39, 8, 14),
)
ROUND_CONSTANTS = (
    0x0000000000000001, 0x0000000000008082, 0x800000000000808A,
    0x8000000080008000, 0x000000000000808B, 0x0000000080000001,
    0x8000000080008081, 0x8000000000008009, 0x000000000000008A,
    0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
    0x000000008000808B, 0x800000000000008B, 0x8000000000008089,
    0x8000000000008003, 0x8000000000008002, 0x8000000000000080,
    0x000000000000800A, 0x800000008000000A, 0x8000000080008081,
    0x8000000000008080, 0x0000000080000001, 0x8000000080008008,
)


def _rol(value, shift):
    if shift == 0:
        return value & MASK
    return ((value << shift) | (value >> (64 - shift))) & MASK


def _keccak_f(state):
    a = list(state)
    for round_constant in ROUND_CONSTANTS:
        c = [a[x] ^ a[x + 5] ^ a[x + 10] ^ a[x + 15] ^ a[x + 20] for x in range(5)]
        d = [c[(x - 1) % 5] ^ _rol(c[(x + 1) % 5], 1) for x in range(5)]
        for x in range(5):
            for y in range(5):
                a[x + 5 * y] ^= d[x]
        b = [0] * 25
        for x in range(5):
            for y in range(5):
                b[y + 5 * ((2 * x + 3 * y) % 5)] = _rol(a[x + 5 * y], ROTATIONS[x][y])
        for x in range(5):
            for y in range(5):
                a[x + 5 * y] = b[x + 5 * y] ^ ((~b[(x + 1) % 5 + 5 * y]) & b[(x + 2) % 5 + 5 * y])
        a[0] ^= round_constant
    return a


def keccak256(data):
    padded = bytearray(data)
    padded.append(0x01)
    padded.extend(b'\x00' * ((RATE - len(padded) % RATE) % RATE))
    padded[-1] ^= 0x80
    state = [0] * 25
    for offset in range(0, len(padded), RATE):
        block = padded[offset:offset + RATE]
        for index in range(RATE // 8):
            state[index] ^= int.from_bytes(block[index * 8:(index + 1) * 8], 'little')
        state = _keccak_f(state)
    output = bytearray()
    while len(output) < 32:
        for lane in state:
            output.extend(lane.to_bytes(8, 'little'))
        if len(output) < 32:
            state = _keccak_f(state)
    return bytes(output[:32])


def _canonical_type(param):
    type_name = param.get('type')
    if not isinstance(type_name, str):
        raise ValueError('ABI parameter is missing a type')
    if type_name.startswith('tuple'):
        components = param.get('components', [])
        inner = ','.join(_canonical_type(item) for item in components)
        return '(' + inner + ')' + type_name[5:]
    return type_name


def _signature(entry):
    name = entry.get('name')
    if not name:
        return None
    inputs = entry.get('inputs', [])
    types = ','.join(_canonical_type(item) for item in inputs)
    return name + '(' + types + ')'


def extract(abi):
    if not isinstance(abi, list):
        raise ValueError('ABI must be a JSON array')
    functions = []
    events = []
    for entry in abi:
        if not isinstance(entry, dict):
            continue
        signature = _signature(entry)
        if signature is None:
            continue
        digest = keccak256(signature.encode('utf-8')).hex()
        if entry.get('type') == 'function':
            functions.append({'name': entry['name'], 'signature': signature, 'selector': '0x' + digest[:8]})
        elif entry.get('type') == 'event':
            events.append({'name': entry['name'], 'signature': signature, 'topic': '0x' + digest})
    return functions, events


def load_abi(path):
    raw = Path(path).read_text(encoding='utf-8')
    abi = json.loads(raw)
    if not isinstance(abi, list):
        raise ValueError('ABI file must contain a JSON array')
    return abi
