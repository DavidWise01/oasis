"""R41: synthetic signed checkpoint succession; read-only, no authority."""
import hashlib, json, re
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature

ROOT = '822153ca94170a82e34b99905bd94b10bd2065c6f80ac8420b47a3c121353e2c'
STORE = 'synthetic-r41'
ZERO = '0'*64

def enc(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode('ascii')

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def seal(key, seq, prev, events):
    body = dict(domain='OASIS/R41', root=ROOT, store=STORE, seq=seq, prev=prev, events=events)
    return enc(dict(body=body, signature=key.sign(enc(body)).hex()))

def review(chain, pin, public):
    try:
        if type(chain) is not list or not chain or sha(chain[-1]) != pin:
            return 'HOLD'
        prev, events = ZERO, []
        for i, raw in enumerate(chain, 1):
            if type(raw) is not bytes: return 'HOLD'
            obj = json.loads(raw)
            if type(obj) is not dict or set(obj) != {'body','signature'} or enc(obj) != raw: return 'HOLD'
            b, sig = obj['body'], obj['signature']
            if type(b) is not dict or set(b) != {'domain','root','store','seq','prev','events'}: return 'HOLD'
            if type(sig) is not str or not re.fullmatch('[0-9a-f]{128}',sig): return 'HOLD'
            public.verify(bytes.fromhex(sig),enc(b))
            if (b['domain'],b['root'],b['store'],b['prev']) != ('OASIS/R41',ROOT,STORE,prev): return 'HOLD'
            if type(b['seq']) is not int or b['seq'] != i: return 'HOLD'
            new = b['events']
            if type(new) is not list or len(new) != i or new[:-1] != events: return 'HOLD'
            if not all(type(e) is str and re.fullmatch('[0-9a-f]{64}',e) for e in new): return 'HOLD'
            if len(set(new)) != i: return 'HOLD'
            prev, events = sha(raw), new
        return 'MATCH'
    except (InvalidSignature, ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError):
        return 'HOLD'

def run():
    key, other = Ed25519PrivateKey.generate(), Ed25519PrivateKey.generate()
    public = key.public_key()
    events = [sha(enc(i)) for i in range(1,5)]
    chain = []
    for i in range(1,5):
        chain.append(seal(key,i,sha(chain[-1]) if chain else ZERO,events[:i]))
    pin = sha(chain[-1]); before = chain[:]; outcomes = {}
    def check(name, records, expected, p=pin, pub=public):
        saved = records[:] if type(records) is list else records
        got = review(records,p,pub)
        assert got == expected,(name,got,expected)
        assert records == saved
        outcomes[name] = got
    check('complete_chain',chain,'MATCH')
    check('repeat_read_only',chain,'MATCH')
    check('old_prefix_current_pin',chain[:3],'HOLD')
    check('old_prefix_old_pin',chain[:3],'MATCH',sha(chain[2]))
    check('missing_genesis',chain[1:],'HOLD')
    check('missing_middle',[chain[0],chain[2],chain[3]],'HOLD')
    check('wrong_order',[chain[1],chain[0],*chain[2:]],'HOLD')
    check('duplicate_checkpoint',[chain[0],*chain],'HOLD')
    check('empty',[],'HOLD')
    check('wrong_key',chain,'HOLD',pub=other.public_key())
    check('wrong_pin',chain,'HOLD',ZERO)
    for name,seq,prev,ev in [
        ('sequence_gap',5,sha(chain[2]),events),
        ('predecessor_mismatch',4,ZERO,events),
        ('prefix_mismatch',4,sha(chain[2]),[events[1],events[0],*events[2:]]),
        ('duplicate_event',4,sha(chain[2]),events[:3]+[events[0]]),
        ('missing_event',4,sha(chain[2]),events[:3]),
        ('extra_event',4,sha(chain[2]),events+[sha(b'extra')]),
    ]:
        tail = seal(key,seq,prev,ev)
        check(name,chain[:3]+[tail],'HOLD',sha(tail))
    bad = b'{}'; check('malformed_tail',chain[:3]+[bad],'HOLD',sha(bad))
    assert chain == before
    return dict(checks=len(outcomes),match=list(outcomes.values()).count('MATCH'),hold=list(outcomes.values()).count('HOLD'),mismatches=0,expected_limitations=1,authority='HOLD',outcomes=outcomes)

if __name__ == '__main__':
    print(json.dumps(run(),indent=2,sort_keys=True))
