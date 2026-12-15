"""R42: bounded synthetic history reconstruction; no durable authority."""
import hashlib, json, re
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature

ROOT = '822153ca94170a82e34b99905bd94b10bd2065c6f80ac8420b47a3c121353e2c'
ZERO = '0'*64
LIMIT, RECORD_LIMIT, PAYLOAD_LIMIT = 128, 2048, 256

def enc(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode('ascii')

def sha(x):
    return hashlib.sha256(x).hexdigest()

def step(old, event):
    return sha(b'OASIS/R42/step\0'+bytes.fromhex(old)+bytes.fromhex(event))

def seal(key, n, prev, old, payload):
    event = sha(payload)
    body = dict(domain='OASIS/R42',root=ROOT,store='synthetic-r42',seq=n,prev=prev,event=event,commitment=step(old,event))
    return enc(dict(body=body,signature=key.sign(enc(body)).hex()))

def review(records, payloads, pin, public):
    try:
        if type(records) is not list or type(payloads) is not list or not 1 <= len(records) <= LIMIT or len(records)!=len(payloads): return 'HOLD'
        if not all(type(r) is bytes and 0<len(r)<=RECORD_LIMIT for r in records): return 'HOLD'
        if not all(type(p) is bytes and 0<len(p)<=PAYLOAD_LIMIT for p in payloads): return 'HOLD'
        if sha(records[-1])!=pin: return 'HOLD'
        prev, running, seen = ZERO, ZERO, set()
        for n,(raw,payload) in enumerate(zip(records,payloads),1):
            obj=json.loads(raw)
            if type(obj) is not dict or set(obj)!={'body','signature'} or enc(obj)!=raw: return 'HOLD'
            b,sig=obj['body'],obj['signature']
            if type(b) is not dict or set(b)!={'domain','root','store','seq','prev','event','commitment'}: return 'HOLD'
            if type(sig) is not str or not re.fullmatch('[0-9a-f]{128}',sig): return 'HOLD'
            public.verify(bytes.fromhex(sig),enc(b))
            event=sha(payload)
            running=step(running,event)
            if type(b['seq']) is not int or b!=dict(domain='OASIS/R42',root=ROOT,store='synthetic-r42',seq=n,prev=prev,event=event,commitment=running): return 'HOLD'
            if event in seen: return 'HOLD'
            seen.add(event); prev=sha(raw)
        return 'MATCH'
    except (InvalidSignature,ValueError,TypeError,KeyError,AttributeError,OverflowError,RecursionError):
        return 'HOLD'

def run():
    key=Ed25519PrivateKey.generate(); public=key.public_key()
    payloads=[enc(['fixture',n]) for n in range(1,LIMIT+2)]
    chain=[]; prev=running=ZERO
    full=[]; oldprev=ZERO; events=[]
    for n,p in enumerate(payloads,1):
        raw=seal(key,n,prev,running,p); chain.append(raw)
        prev=sha(raw); running=step(running,sha(p)); events.append(sha(p))
        b=dict(domain='OASIS/R41',root=ROOT,store='synthetic-r41',seq=n,prev=oldprev,events=events[:])
        old=enc(dict(body=b,signature=key.sign(enc(b)).hex())); full.append(old); oldprev=sha(old)
    r,p=chain[:100],payloads[:100]; pin=sha(r[-1]); outcomes={}
    def check(name,records,data,expected,tip=pin,pub=public):
        before=(records[:],data[:])
        got=review(records,data,tip,pub)
        assert got==expected,(name,got,expected)
        assert before==(records,data)
        outcomes[name]=got
    check('complete_100',r,p,'MATCH')
    check('repeat_read_only',r,p,'MATCH')
    check('one_record',r[:1],p[:1],'MATCH',sha(r[0]))
    check('max_128',chain[:LIMIT],payloads[:LIMIT],'MATCH',sha(chain[LIMIT-1]))
    check('over_limit',chain,payloads,'HOLD',sha(chain[-1]))
    check('empty',[],[],'HOLD')
    check('old_prefix_latest_pin',r[:-1],p[:-1],'HOLD')
    check('old_prefix_old_pin',r[:-1],p[:-1],'MATCH',sha(r[-2]))
    check('missing_payload',r,p[:-1],'HOLD')
    check('extra_payload',r,p+[b'extra'],'HOLD')
    check('wrong_payload',r,[b'wrong',*p[1:]],'HOLD')
    check('reordered_payload',r,[p[1],p[0],*p[2:]],'HOLD')
    check('missing_record',[r[0],*r[2:]],[p[0],*p[2:]],'HOLD')
    check('reordered_record',[r[1],r[0],*r[2:]],p,'HOLD')
    check('oversize_record',[b'x'*(RECORD_LIMIT+1),*r[1:]],p,'HOLD')
    check('oversize_payload',r,[b'x'*(PAYLOAD_LIMIT+1),*p[1:]],'HOLD')
    check('wrong_key',r,p,'HOLD',pub=Ed25519PrivateKey.generate().public_key())
    check('wrong_pin',r,p,'HOLD',ZERO)
    check('malformed_tail',r[:-1]+[b'{}'],p,'HOLD',sha(b'{}'))
    dup=seal(key,2,sha(r[0]),step(ZERO,sha(p[0])),p[0])
    check('duplicate_event',[r[0],dup],[p[0],p[0]],'HOLD',sha(dup))
    return dict(checks=len(outcomes),match=list(outcomes.values()).count('MATCH'),hold=list(outcomes.values()).count('HOLD'),expected_limitations=1,mismatches=0,outcomes=outcomes,storage=dict(generations=100,r41_bytes=sum(map(len,full[:100])),r42_bytes=sum(map(len,r)),archive_payload_bytes=sum(map(len,p)),r41_event_references=5050,r42_event_references=100),authority='HOLD')

if __name__=='__main__': print(json.dumps(run(),indent=2,sort_keys=True))
