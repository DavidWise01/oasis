"""Read-only R40 checkpoint qualification on synthetic local SQLite fixtures."""
import hashlib, json, os, sqlite3, subprocess, sys, tempfile
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.exceptions import InvalidSignature

ROOT = '822153ca94170a82e34b99905bd94b10bd2065c6f80ac8420b47a3c121353e2c'
STORE = 'synthetic-r40'

def encode(x):
    return json.dumps(x, separators=(',', ':'), sort_keys=True, ensure_ascii=True).encode('ascii')

def digest(x):
    return hashlib.sha256(x).hexdigest()

def snapshot(path):
    with sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro', uri=True) as db:
        db.execute('BEGIN')
        rows = db.execute('SELECT challenge,accepted_at,digest FROM receipt ORDER BY challenge').fetchall()
        return {'domain':'OASIS/R40','root':ROOT,'store':STORE,'count':len(rows),'history':digest(encode(rows))}

def checkpoint(path, key):
    body = snapshot(path)
    return encode({'body':body,'signature':key.sign(encode(body)).hex()})

def review(path, cp, pin, public):
    try:
        raw = Path(cp).read_bytes()
        if digest(raw) != pin: return 'HOLD'
        obj = json.loads(raw)
        if set(obj) != {'body','signature'} or encode(obj) != raw: return 'HOLD'
        key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(public))
        key.verify(bytes.fromhex(obj['signature']), encode(obj['body']))
        if snapshot(path) != obj['body']: return 'HOLD'
        return 'MATCH'
    except (OSError, sqlite3.Error, ValueError, TypeError, KeyError, InvalidSignature):
        return 'HOLD'

def produce(path, action):
    with sqlite3.connect(path) as db:
        if action == 'init':
            db.execute('CREATE TABLE receipt(challenge TEXT PRIMARY KEY, accepted_at INTEGER NOT NULL, digest TEXT NOT NULL)')
        n = db.execute('SELECT count(*) FROM receipt').fetchone()[0]+1
        db.execute('INSERT INTO receipt VALUES(?,?,?)', (str(n),n,digest(encode(n))))
        if action == 'interrupt': os._exit(73)

def run():
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes_raw().hex()
    counts = {'checks':0,'match':0,'hold':0,'expected_limitations':0,'mismatches':0}
    outcomes = {}
    def worker(*args):
        return subprocess.run([sys.executable,__file__,*map(str,args)],capture_output=True,text=True,timeout=10)
    with tempfile.TemporaryDirectory() as td:
        d = Path(td); live=d/'live.db'; old=d/'old.db'; cp1=d/'one.json'; cp2=d/'two.json'
        assert worker('produce',live,'init').returncode == 0
        old.write_bytes(live.read_bytes()); cp1.write_bytes(checkpoint(live,key))
        assert worker('produce',live,'append').returncode == 0
        cp2.write_bytes(checkpoint(live,key)); pin=digest(cp2.read_bytes())
        def check(name, db, cp, expected, p=pin, pub=public, limitation=False):
            before = db.read_bytes() if db.exists() else None
            r = worker('review',db,cp,p,pub)
            assert r.returncode == 0, r.stderr
            result = r.stdout.strip(); assert result == expected,(name,result)
            assert before == (db.read_bytes() if db.exists() else None)
            counts['checks']+=1; counts[result.lower()]+=1
            counts['expected_limitations']+=int(limitation); outcomes[name]=result
        check('fresh_process',live,cp2,'MATCH')
        check('second_process',live,cp2,'MATCH')
        check('older_database',old,cp2,'HOLD')
        check('older_checkpoint',live,cp1,'HOLD')
        check('old_pair_latest_pin',old,cp1,'HOLD')
        check('old_pair_old_pin',old,cp1,'MATCH',digest(cp1.read_bytes()),limitation=True)
        check('missing_database',d/'absent.db',cp2,'HOLD')
        check('missing_checkpoint',live,d/'absent.json','HOLD')
        check('wrong_public_key',live,cp2,'HOLD',pub=Ed25519PrivateKey.generate().public_key().public_bytes_raw().hex())
        bad=d/'bad.json'; obj=json.loads(cp2.read_bytes()); obj['signature']='00'*64; bad.write_bytes(encode(obj))
        check('invalid_signature',live,bad,'HOLD',digest(bad.read_bytes()))
        bad.write_bytes(b'{'); check('malformed_checkpoint',live,bad,'HOLD',digest(bad.read_bytes()))
        for label,sql in [('changed_receipt',"UPDATE receipt SET accepted_at=99 WHERE challenge='1'"),('missing_receipt',"DELETE FROM receipt WHERE challenge='1'"),('extra_receipt',"INSERT INTO receipt VALUES('3',3,'fixture')")]:
            copy=d/(label+'.db'); copy.write_bytes(live.read_bytes())
            with sqlite3.connect(copy) as db: db.execute(sql)
            check(label,copy,cp2,'HOLD')
        assert worker('produce',live,'interrupt').returncode == 73
        # SQLite may recover a hot journal only on a writable open; do that explicitly.
        with sqlite3.connect(live) as db: db.execute('BEGIN IMMEDIATE'); db.rollback()
        check('after_uncommitted_process_exit',live,cp2,'MATCH')
    return {**counts,'outcomes':outcomes,'authority':'HOLD','scope':'receipt projection only; synthetic same-host pin and key'}

if __name__ == '__main__':
    if len(sys.argv)>1 and sys.argv[1]=='produce': produce(sys.argv[2],sys.argv[3])
    elif len(sys.argv)>1 and sys.argv[1]=='review': print(review(*sys.argv[2:]))
    else: print(json.dumps(run(),indent=2,sort_keys=True))
