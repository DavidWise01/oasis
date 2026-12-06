use aether_evidence::{
    external_acquisition_572::{Receipt,GENESIS,SCHEMA as RECEIPT_SCHEMA},
    external_succession_573::{self,Policy as HistoricalPolicy,SignedWitness,Witness,SCHEMA as HIST_SCHEMA},
    independent_readback_575::{self,SourceReceipt,SignedSourceReceipt,SourcePolicy,SCHEMA},
    sha256_hex,PublicJwk,
};
use base64::{engine::general_purpose::URL_SAFE_NO_PAD,Engine as _};
use p256::ecdsa::{signature::Signer,Signature,SigningKey};
use std::{fs,path::PathBuf,sync::atomic::{AtomicUsize,Ordering}};
static NEXT:AtomicUsize=AtomicUsize::new(0);
fn signer(n:u8)->SigningKey{SigningKey::from_slice(&[n;32]).unwrap()}
fn jwk(k:&SigningKey)->PublicJwk{
    let ep=k.verifying_key().to_encoded_point(false);let b=ep.as_bytes();
    PublicJwk{kty:"EC".into(),crv:"P-256".into(),
        x:URL_SAFE_NO_PAD.encode(&b[1..33]),y:URL_SAFE_NO_PAD.encode(&b[33..65])}
}
fn signed_source(mut r:SourceReceipt,k:&SigningKey)->SignedSourceReceipt{
    // Receipt is signed in its entirety, so any altered assertion voids its signature.
    if r.schema.is_empty(){r.schema=SCHEMA.into();}
    let sig:Signature=k.sign(&serde_json::to_vec(&r).unwrap());
    SignedSourceReceipt{receipt:r,signature_hex:hex::encode(sig.to_bytes())}
}
struct Fixture {
    dir:PathBuf,ledger:PathBuf,a:PathBuf,b:PathBuf,
    sa:SignedSourceReceipt,sb:SignedSourceReceipt,
    pa:SourcePolicy,pb:SourcePolicy,historical:HistoricalPolicy,
}
impl Drop for Fixture{fn drop(&mut self){let _=fs::remove_dir_all(&self.dir);}}
impl Fixture{
    fn run(&self)->independent_readback_575::Assessment{
        independent_readback_575::assess(&self.ledger,&self.a,&self.b,
            &self.sa,&self.sb,&self.pa,&self.pb,&self.historical)
    }
}
fn fixture()->Fixture{
    let dir=std::env::temp_dir().join(format!("aether575-{}-{}",std::process::id(),NEXT.fetch_add(1,Ordering::SeqCst)));
    fs::create_dir_all(&dir).unwrap();
    let ledger=dir.join("ledger.jsonl");let a=dir.join("source-a.json");let b=dir.join("source-b.json");
    let mut receipt=Receipt{schema:RECEIPT_SCHEMA.into(),sequence:1,
        predecessor_sha256:GENESIS.into(),checkpoint_sha256:sha256_hex(b"checkpoint"),
        challenge_nonce:"nonce-575".into(),artifact_sha256:sha256_hex(b"artifact"),
        receipt_sha256:String::new()};
    let tup=(&receipt.schema,receipt.sequence,&receipt.predecessor_sha256,
        &receipt.checkpoint_sha256,&receipt.challenge_nonce,&receipt.artifact_sha256);
    receipt.receipt_sha256=sha256_hex(&serde_json::to_vec(&tup).unwrap());
    fs::write(&ledger,format!("{}\n",serde_json::to_string(&receipt).unwrap())).unwrap();
    let hk=signer(81);let hjwk=jwk(&hk);
    let witness=Witness{schema:HIST_SCHEMA.into(),ledger_id:"historical-575".into(),
        witnessed_sequence:1,witnessed_head_sha256:receipt.receipt_sha256,
        predecessor_witness_sha256:"a".repeat(64),challenge_nonce:"historical-nonce".into(),
        custodian_id:"synthetic-historical-holder".into()};
    let sig:Signature=hk.sign(&serde_json::to_vec(&witness).unwrap());
    let sw=SignedWitness{witness:witness.clone(),signature_hex:hex::encode(sig.to_bytes())};
    let raw=serde_json::to_vec(&sw).unwrap();fs::write(&a,&raw).unwrap();fs::write(&b,&raw).unwrap();
    let historical=HistoricalPolicy{ledger_id:witness.ledger_id.clone(),
        expected_custodian_id:witness.custodian_id.clone(),
        pinned_custodian_key_sha256:sha256_hex(&serde_json::to_vec(&hjwk).unwrap()),
        custodian_key:hjwk,pinned_witness_sha256:external_succession_573::witness_hash(&witness).unwrap(),
        pinned_predecessor_witness_sha256:witness.predecessor_witness_sha256.clone(),
        consumed_challenge_nonces:vec![]};
    let make=|n:u8,id:&str,root:&str,op:&str,admin:&str,nonce:&str|{
        let k=signer(n);let key=jwk(&k);
        let record=SourceReceipt{schema:SCHEMA.into(),source_id:id.into(),
            administrator_id:admin.into(),operator_id:op.into(),control_root:root.into(),
            challenge_nonce:nonce.into(),witness_bytes_sha256:sha256_hex(&raw),
            historical_witness_sha256:external_succession_573::witness_hash(&witness).unwrap()};
        let signed=signed_source(record,&k);
        let policy=SourcePolicy{expected_source_id:id.into(),
            pinned_key_sha256:sha256_hex(&serde_json::to_vec(&key).unwrap()),
            source_key:key,expected_challenge_nonce:nonce.into()};
        (signed,policy)
    };
    let (sa,pa)=make(82,"synthetic-A","root-A","operator-A","admin-A","challenge-A");
    let (sb,pb)=make(83,"synthetic-B","root-B","operator-B","admin-B","challenge-B");
    Fixture{dir,ledger,a,b,sa,sb,pa,pb,historical}
}
fn rejects(f:&Fixture,reason:&str){
    let v=f.run();assert!(!v.documentary_consistent,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|r|r==reason),"{:?}",v.reasons);
    assert_eq!(v.operational_authority,"HOLD");
    assert!(!v.independently_authenticated_custody && !v.physical_act_allowed && !v.may_recover);
}
#[test] fn matching_signed_sources_are_documentary_not_independent(){
    let f=fixture();let v=f.run();
    assert!(v.documentary_consistent,"{:?}",v.reasons);
    assert!(!v.independently_authenticated_custody);
    assert_eq!(v.operational_authority,"HOLD");
}
#[test] fn mismatched_source_bytes_rejected(){
    let f=fixture();fs::write(&f.b,b"substituted").unwrap();rejects(&f,"SOURCE_BYTE_DIVERGENCE");
}
#[test] fn source_signature_forgery_rejected(){
    let mut f=fixture();f.sa.signature_hex="00".repeat(64);
    rejects(&f,"SOURCE_RECEIPT_SIGNATURE_OR_KEY_INVALID");
}
#[test] fn changed_source_key_pin_rejected(){
    let mut f=fixture();f.pb.pinned_key_sha256="f".repeat(64);
    rejects(&f,"SOURCE_RECEIPT_SIGNATURE_OR_KEY_INVALID");
}
#[test] fn shared_control_root_rejected(){
    let mut f=fixture();f.sb.receipt.control_root="root-A".into();
    rejects(&f,"DECLARED_SOURCE_CONTROL_COLLISION");
}
#[test] fn shared_operator_rejected(){
    let mut f=fixture();f.sb.receipt.operator_id="operator-A".into();
    rejects(&f,"DECLARED_SOURCE_CONTROL_COLLISION");
}
#[test] fn challenge_reuse_rejected(){
    let mut f=fixture();f.pb.expected_challenge_nonce="challenge-A".into();
    rejects(&f,"DECLARED_SOURCE_CONTROL_COLLISION");
}
#[test] fn altered_historical_prefix_rejected(){
    let f=fixture();
    let raw=fs::read_to_string(&f.ledger).unwrap().replace("nonce-575","other-nonce");
    fs::write(&f.ledger,raw).unwrap();
    rejects(&f,"HISTORICAL_PREFIX:LOCAL_JOURNAL_INVALID:RECEIPT_CHAIN_CORRUPTION");
}
#[test] fn missing_second_source_refused(){
    let f=fixture();fs::remove_file(&f.b).unwrap();
    rejects(&f,"WITNESS_SOURCE_BYTES_UNAVAILABLE");
}
#[test] fn source_commitment_substitution_rejected(){
    let mut f=fixture();f.sa.receipt.witness_bytes_sha256="e".repeat(64);
    rejects(&f,"SIGNED_SOURCE_BYTES_MISMATCH");
}
