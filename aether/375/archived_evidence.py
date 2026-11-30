"""AETHER-375: offline archived byte-evidence reconciliation, not external custody proof."""
import base64, hashlib, json, re
from datetime import datetime, timezone

HOLD = dict(operational_authority='HOLD', physical_act_allowed=False,
            physical_qualification_percent=0, independent_custody_verified=False,
            trusted_timestamp_verified=False, historical_finality_verified=False)

def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()

def digest(x):
    return hashlib.sha256(x).hexdigest()

def sha(x):
    return digest(canonical(x))

def need(cond, reason):
    if not cond:
        raise ValueError(reason)

def exact(x, keys, reason):
    need(isinstance(x, dict) and set(x) == set(keys), reason)

def h64(x):
    return isinstance(x, str) and re.fullmatch('[0-9a-f]{64}', x) is not None

def parse_time(x):
    need(isinstance(x, str) and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ', x) is not None, 'TIME_FORMAT')
    try:
        return datetime.strptime(x, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
    except ValueError as ex:
        raise ValueError('TIME_INVALID') from ex

def decode(s, limit=65536):
    need(isinstance(s, str) and len(s) <= 4 * ((limit + 2) // 3), 'BASE64_BOUND')
    try:
        b = base64.b64decode(s, validate=True)
    except (ValueError, TypeError) as ex:
        raise ValueError('BASE64_INVALID') from ex
    need(len(b) <= limit and base64.b64encode(b).decode('ascii') == s, 'BASE64_NONCANONICAL_OR_SIZE')
    return b

def verify(plan, frozen_pin, checkpoint, archive_records, challenge):
    exact(plan, {'schema', 'checkpoint_body_sha256', 'challenge_sha256', 'archives', 'max_body_bytes'}, 'PLAN_SCHEMA')
    need(plan['schema'] == 'AETHER-375/archive-v1' and h64(frozen_pin) and sha(plan) == frozen_pin, 'FROZEN_PLAN_CHANGED')
    need(type(plan['max_body_bytes']) is int and 1 <= plan['max_body_bytes'] <= 65536, 'BYTE_LIMIT')
    need(h64(plan['checkpoint_body_sha256']) and h64(plan['challenge_sha256']), 'PLAN_HASH')
    archives = plan['archives']
    need(isinstance(archives, list) and len(archives) == 3 and len(set(archives)) == 3 and
         all(isinstance(v, str) and re.fullmatch('[a-z][a-z0-9-]{2,31}', v) for v in archives), 'ARCHIVE_ROSTER')
    exact(checkpoint, {'schema', 'body_b64', 'body_sha256', 'published_utc_claim'}, 'CHECKPOINT_SCHEMA')
    need(checkpoint['schema'] == 'AETHER-375/checkpoint-v1', 'CHECKPOINT_VERSION')
    body = decode(checkpoint['body_b64'], plan['max_body_bytes'])
    need(digest(body) == checkpoint['body_sha256'] == plan['checkpoint_body_sha256'], 'CHECKPOINT_BYTES_CHANGED')
    published = parse_time(checkpoint['published_utc_claim'])
    exact(challenge, {'schema', 'event_id', 'event_utc_claim', 'checkpoint_body_sha256'}, 'CHALLENGE_SCHEMA')
    need(challenge['schema'] == 'AETHER-375/challenge-v1' and sha(challenge) == plan['challenge_sha256'], 'CHALLENGE_PIN_CHANGED')
    need(isinstance(challenge['event_id'], str) and len(challenge['event_id']) >= 4 and
         challenge['checkpoint_body_sha256'] == plan['checkpoint_body_sha256'], 'CHALLENGE_BINDING')
    event = parse_time(challenge['event_utc_claim'])
    need(published < event, 'PUBLICATION_NOT_PRE_EVENT')
    need(isinstance(archive_records, list) and len(archive_records) == 3, 'ARCHIVE_COUNT')
    seen = set()
    for rec in archive_records:
        exact(rec, {'schema', 'archive_id', 'body_b64', 'body_sha256', 'retrieved_utc_claim',
                    'receipt_sha256', 'operator_claim'}, 'ARCHIVE_SCHEMA')
        need(rec['schema'] == 'AETHER-375/archive-capture-v1', 'ARCHIVE_VERSION')
        name = rec['archive_id']
        need(name in archives and name not in seen, 'ARCHIVE_ID_REUSED_OR_UNKNOWN')
        seen.add(name)
        archive_body = decode(rec['body_b64'], plan['max_body_bytes'])
        need(archive_body == body and digest(archive_body) == rec['body_sha256'], 'ARCHIVE_BYTES_FORK')
        need(h64(rec['receipt_sha256']), 'RECEIPT_HASH_FORMAT')
        need(isinstance(rec['operator_claim'], str) and len(rec['operator_claim']) >= 4, 'OPERATOR_CLAIM')
        observation = parse_time(rec['retrieved_utc_claim'])
        need(published <= observation < event, 'ARCHIVE_NOT_PRE_EVENT')
    return {**HOLD, 'synthetic_byte_agreement': True, 'synthetic_pre_event_order': True,
            'matching_archives': 3, 'classification': 'CLAIMED_ARCHIVE_AGREEMENT_HOLD',
            'reasons': ['ARCHIVE_BYTES_SUPPLIED_BY_CALLER', 'RECEIPT_DIGESTS_UNAUTHENTICATED',
                        'CLAIMED_TIMESTAMPS_NOT_TRUSTED', 'NO_EXTERNAL_CUSTODY_PROVEN']}

def assess(*args):
    try:
        return verify(*args)
    except (ValueError, KeyError, TypeError) as ex:
        return {**HOLD, 'classification': 'QUARANTINE_HOLD', 'reason': str(ex)[:120]}
