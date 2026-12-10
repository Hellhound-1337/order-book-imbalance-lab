"""Portable Q01 study recipes, not raw market-data archives or signed attestations."""
from hashlib import sha256
import json

from forge_ui import DEFAULT

SCHEMA = 'q01-portable-study-v2'
LEGACY = 'q01-portable-study-v1'
KEYS = tuple(k for k in DEFAULT if k != 'csv')
MAX_BYTES = 4000


def seal(fields, result):
    recipe = {k: fields[k] for k in KEYS}
    # Demo retains seed; submitted data retains only an exact form-text digest.
    imported = fields['source'] == 'operator'
    if imported:
        recipe['seed'] = DEFAULT['seed']
    else:
        for k in ('asset_class', 'feed', 'symbol', 'continuity'):
            recipe[k] = DEFAULT[k]
    return dict(schema=LEGACY if result['schema']=='q01-forge-book-replay-1' else SCHEMA, recipe=recipe,
                submitted_text_sha256=sha256(fields['csv'].encode()).hexdigest() if imported else None,
                visible_book_sha256=result['visible_book_sha256'],
                study_result_sha256=sha256(json.dumps(result, sort_keys=True, separators=(',', ':'),
                                                       ensure_ascii=False, allow_nan=False).encode()).hexdigest())


def unique(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError('Duplicate key in study receipt.')
        result[k] = v
    return result


def parse_receipt(raw):
    if not raw or len(raw.encode()) > MAX_BYTES:
        raise ValueError('Open a valid study receipt under 4,000 UTF-8 bytes.')
    try:
        receipt = json.loads(raw, object_pairs_hook=unique)
    except (json.JSONDecodeError, RecursionError):
        raise ValueError('Study receipt is not valid JSON.') from None
    if (type(receipt) is not dict or set(receipt) != {'schema', 'recipe', 'submitted_text_sha256',
            'visible_book_sha256', 'study_result_sha256'} or receipt['schema'] not in (SCHEMA,LEGACY)
            or type(receipt['recipe']) is not dict or set(receipt['recipe']) != set(KEYS)
            or any(type(v) is not str or len(v.encode()) > 32 for v in receipt['recipe'].values())):
        raise ValueError('Unrecognized study receipt schema.')
    return receipt


def reopen(raw, fields, evaluate):
    receipt = parse_receipt(raw)
    locked = {**receipt['recipe'], 'csv': fields['csv']}
    if locked['source'] == 'operator' and not locked['csv']:
        raise ValueError('Reselect the original authorized CSV before reopening this imported study.')
    if locked['source'] == 'operator' and sha256(locked['csv'].encode()).hexdigest() != receipt['submitted_text_sha256']:
        raise ValueError('Original submitted CSV does not match this study receipt.')
    result = evaluate(locked, legacy=True) if receipt['schema']==LEGACY else evaluate(locked)
    if seal(locked, result) != receipt:
        raise ValueError('Replay fingerprints do not reproduce the saved study.')
    return locked, result


def reopen_local_file(raw, text, evaluate):
    """Recreate the exact submitted form text without relaxing the receipt's SHA."""
    receipt=parse_receipt(raw)
    if receipt['recipe']['source']=='demo':
        if text is not None:
            raise ValueError('A seeded fictional receipt does not take a CSV.')
        submitted=''
    else:
        if text is None or not text:
            raise ValueError('Supply the original authorized CSV for this saved study.')
        # The desktop browser normalizes textarea line endings to CRLF in the
        # form body. Also allow literal UTF-8 bytes for older direct POST clients.
        form=text.replace('\r\n','\n').replace('\r','\n').replace('\n','\r\n')
        submitted=next((candidate for candidate in (text,form) if
                        sha256(candidate.encode()).hexdigest()==receipt['submitted_text_sha256']),None)
        if submitted is None:
            raise ValueError('Original CSV does not match this receipt, either literally or with browser form line endings.')
    return reopen(raw,{'csv':submitted},evaluate)
