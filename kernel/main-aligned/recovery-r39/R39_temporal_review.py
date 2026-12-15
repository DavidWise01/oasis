"""Synthetic R39 qualification; no production authority or external custody."""
import hashlib, json, sqlite3, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature

PIN = ('fixture-39', '822153ca94170a82e34b99905bd94b10bd2065c6f80ac8420b47a3c121353e2c', '62753b3dbe1177f9c6cf065a0fad6ffdbcbccb06', 39, ('r36','r37','r38'))
FIELDS = {'id','source','parent','epoch','history','status','challenge','issued','expires','witness','authorization'}

def encode(c, role):
    return json.dumps(['OASIS/R39',role]+[c[k] for k in ('id','source','parent','epoch','history','status','challenge','issued','expires')], separators=(',',':'), ensure_ascii=True).encode('ascii')

def connect(path):
    return sqlite3.connect(path, timeout=10, isolation_level=None)

def init(path):
    with connect(path) as db:
        db.executescript('CREATE TABLE challenge(id TEXT PRIMARY KEY, issued INTEGER NOT NULL, expires INTEGER NOT NULL); CREATE TABLE receipt(challenge TEXT PRIMARY KEY REFERENCES challenge(id), accepted_at INTEGER NOT NULL, digest TEXT NOT NULL);')

def review(path, c, now, wk, ak):
    if type(c) is not dict or set(c)!=FIELDS or type(now) is not int: return 'HOLD'
    if (c['id'],c['source'],c['parent'],c['epoch'],c['history']) != (*PIN[:4],list(PIN[4])) or type(c['epoch']) is not int or c['status']!='verified': return 'HOLD'
    if type(c['challenge']) is not str or type(c['issued']) is not int or type(c['expires']) is not int or not c['issued'] <= now < c['expires']: return 'HOLD'
    if wk.public_bytes_raw()==ak.public_bytes_raw(): return 'HOLD'
    try:
        for role,field,key in [('witness','witness',wk),('review-only','authorization',ak)]:
            s=c[field]
            if type(s) is not str or len(s)!=128 or any(x not in '0123456789abcdef' for x in s): return 'HOLD'
            key.verify(bytes.fromhex(s),encode(c,role))
    except (InvalidSignature,ValueError,TypeError): return 'HOLD'
    db=connect(path)
    try:
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('BEGIN IMMEDIATE')
        row=db.execute('SELECT issued,expires FROM challenge WHERE id=?',(c['challenge'],)).fetchone()
        if row!=(c['issued'],c['expires']): db.rollback(); return 'HOLD'
        digest=hashlib.sha256(encode(c,'receipt')+bytes.fromhex(c['witness'])+bytes.fromhex(c['authorization'])).hexdigest()
        db.execute('INSERT INTO receipt VALUES(?,?,?)',(c['challenge'],now,digest))
        db.commit()
        return 'ELIGIBLE_FOR_REVIEW'
    except sqlite3.Error:
        db.rollback(); return 'HOLD'
    finally: db.close()

def run():
    w,a,u=[Ed25519PrivateKey.generate() for _ in range(3)]
    wk,ak=w.public_key(),a.public_key()
    counts={'cases':0,'eligible':0,'held':0,'mismatches':0}
    def check(actual,expected):
        counts['cases']+=1; counts['eligible' if actual=='ELIGIBLE_FOR_REVIEW' else 'held']+=1
        assert actual==expected,(actual,expected)
    with tempfile.TemporaryDirectory() as td:
        path=Path(td)/'review.sqlite'; init(path)
        def fixture(ch):
            c=dict(zip(('id','source','parent','epoch','history'),(*PIN[:4],list(PIN[4]))),status='verified',challenge=ch,issued=100,expires=120)
            with connect(path) as db: db.execute('INSERT INTO challenge VALUES(?,?,?)',(ch,100,120))
            return signed(c)
        def signed(c):
            c={**c}; c['witness']=w.sign(encode(c,'witness')).hex(); c['authorization']=a.sign(encode(c,'review-only')).hex(); return c
        def submit(c,t=110,kw=wk,ka=ak): return review(path,c,t,kw,ka)
        def rows():
            with connect(path) as db: return db.execute('SELECT * FROM receipt ORDER BY challenge').fetchall()
        good=fixture('first'); check(submit(good,100),'ELIGIBLE_FOR_REVIEW'); saved=rows()
        check(submit(good,101),'HOLD'); assert rows()==saved
        # Every submit opens and closes a new connection to the same file.
        check(submit(good,119),'HOLD'); assert rows()==saved
        pending=fixture('pending')
        for c in [None,{},[],{**pending,'extra':True},{**pending,'witness':None},{**pending,'witness':pending['authorization']},{**pending,'authorization':pending['witness']},{**pending,'authorization':'0'*128}]: check(submit(c),'HOLD')
        for k,v in [('status','quarantined'),('status','nonAligned'),('source','wrong'),('parent','wrong'),('id','other'),('epoch',38),('history',['r38','r37','r36']),('history',['r36','r37']),('challenge','unknown'),('issued',99),('expires',121)]: check(submit(signed({**pending,k:v})),'HOLD')
        for t in [99,120,121,110.0,True]: check(submit(pending,t),'HOLD')
        check(submit(pending,110,u.public_key(),ak),'HOLD'); check(submit(pending,110,wk,u.public_key()),'HOLD'); check(submit(pending,110,wk,wk),'HOLD')
        assert rows()==saved; check(submit(pending,119),'ELIGIBLE_FOR_REVIEW')
        # Two concurrent connections contend for one receipt primary key.
        racing=fixture('race')
        with ThreadPoolExecutor(max_workers=2) as ex: results=list(ex.map(lambda _:submit(racing),range(2)))
        for actual,expected in zip(sorted(results),['ELIGIBLE_FOR_REVIEW','HOLD']): check(actual,expected)
        assert len(rows())==3
        fault=fixture('fault'); before=rows()
        with connect(path) as db: db.execute("CREATE TRIGGER deny_insert BEFORE INSERT ON receipt BEGIN SELECT RAISE(ABORT,'fixture rollback'); END")
        check(submit(fault),'HOLD'); assert rows()==before
        with connect(path) as db: db.execute('DROP TRIGGER deny_insert')
        check(submit(fault),'ELIGIBLE_FOR_REVIEW'); check(submit(fault),'HOLD')
        assert len(rows())==4
        return {**counts,'persisted_receipts':len(rows()),'concurrent_results':sorted(results),'authority':'HOLD','clock':'synthetic integer ticks','keys':'ephemeral synthetic roles','restart_scope':'new SQLite connection, same database file'}

if __name__=='__main__': print(json.dumps(run(),indent=2,sort_keys=True))
