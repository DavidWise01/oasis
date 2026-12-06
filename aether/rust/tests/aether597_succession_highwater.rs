// AETHER-597 exact-prefix qualification using synthetic keys and journal.
// A documentary PASS does not certify independent historical custody.
use aether_evidence::{
    succession_consumption_596::{Receipt,GENESIS,SCHEMA as RECEIPT_SCHEMA},
    succession_highwater_597::{self as gate,Highwater,Policy,SignedHighwater,SCHEMA},
    sha256_hex,PublicJwk,
};
use base64::{engine::general_purpose::URL_SAFE_NO_PAD,Engine as _};
use p256::ecdsa::{signature::Signer,Signature,SigningKey};
use std::{fs,path::PathBuf,sync::atomic::{AtomicUsize,Ordering}};
static NEXT:AtomicUsize=AtomicUsize::new(0);
fn signer()->SigningKey{SigningKey::from_slice(&[97u8;32]).unwrap()}
fn public()->PublicJwk{
    let s=signer();let p=s.verifying_key().to_encoded_point(false);
    let b=p.as_bytes();
    PublicJwk{kty:"EC".into(),crv:"P-256".into(),
        x:URL_SAFE_NO_PAD.encode(&b[1..33]),y:URL_SAFE_NO_PAD.encode(&b[33..65])}
}
fn receipt(n:u64,prior:&str)->Receipt{
    let mut r=Receipt{
        schema:RECEIPT_SCHEMA.into(),sequence:n,previous_sha256:prior.into(),
        challenge_nonce:format!("succession-challenge-{n}"),
        signed_succession_sha256:sha256_hex(format!("signed-succession-{n}").as_bytes()),
        succession_record_sha256:sha256_hex(format!("succession-{n}").as_bytes()),
        inherited_highwater_sha256:sha256_hex(format!("inherited-{n}").as_bytes()),
        predecessor_succession_sha256:sha256_hex(format!("predecessor-{n}").as_bytes()),
        successor_key_sha256:sha256_hex(format!("key-{n}").as_bytes()),
        successor_id:format!("successor-{n}"),epoch:n,receipt_sha256:String::new(),
    };
    r.receipt_sha256=sha256_hex(&serde_json::to_vec(&(
        &r.schema,r.sequence,&r.previous_sha256,&r.challenge_nonce,
        &r.signed_succession_sha256,&r.succession_record_sha256,
        &r.inherited_highwater_sha256,&r.predecessor_succession_sha256,
        &r.successor_key_sha256,&r.successor_id,r.epoch)).unwrap());
    r
}
struct Fixture{dir:PathBuf,journal:PathBuf,signed:SignedHighwater,policy:Policy}
impl Drop for Fixture{fn drop(&mut self){let _=fs::remove_dir_all(&self.dir);}}
impl Fixture{
    fn assess(&self)->gate::Verdict{gate::assess(&self.journal,&self.signed,&self.policy)}
    fn resign(&mut self){
        let sig:Signature=signer().sign(&serde_json::to_vec(&self.signed.record).unwrap());
        self.signed.signature_hex=hex::encode(sig.to_bytes());
    }
    fn repin(&mut self){
        self.policy.pinned_highwater_sha256=gate::highwater_hash(&self.signed.record).unwrap();
    }
}
fn fixture()->Fixture{
    let dir=std::env::temp_dir().join(format!("aether597-{}-{}",
        std::process::id(),NEXT.fetch_add(1,Ordering::SeqCst)));
    fs::create_dir_all(&dir).unwrap();
    let journal=dir.join("succession-596.jsonl");
    let first=receipt(1,GENESIS);
    let second=receipt(2,&first.receipt_sha256);
    fs::write(&journal,format!("{}\n{}\n",
        serde_json::to_string(&first).unwrap(),
        serde_json::to_string(&second).unwrap())).unwrap();
    let record=Highwater{
        schema:SCHEMA.into(),ledger_id:"synthetic-596-consumption".into(),
        witnessed_sequence:1,witnessed_receipt_sha256:first.receipt_sha256,
        witnessed_challenge_nonce:first.challenge_nonce,
        witnessed_succession_sha256:first.succession_record_sha256,
        witnessed_successor_id:first.successor_id,
        witnessed_successor_key_sha256:first.successor_key_sha256,
        witnessed_epoch:first.epoch,
        predecessor_highwater_sha256:"a".repeat(64),
        custodian_id:"synthetic-witness-597".into(),
        custodian_control_root:"witness-control-597".into(),
        checkpoint_nonce:"highwater-challenge-597".into(),
    };
    let sig:Signature=signer().sign(&serde_json::to_vec(&record).unwrap());
    let signed=SignedHighwater{record:record.clone(),
        signature_hex:hex::encode(sig.to_bytes())};
    let key=public();
    let policy=Policy{
        expected_ledger_id:record.ledger_id.clone(),
        expected_custodian_id:record.custodian_id.clone(),
        expected_control_root:record.custodian_control_root.clone(),
        originating_control_root:"origin-control".into(),
        expected_checkpoint_nonce:record.checkpoint_nonce.clone(),
        consumed_checkpoint_nonces:vec![],
        pinned_key_sha256:sha256_hex(&serde_json::to_vec(&key).unwrap()),
        pinned_key:key,
        pinned_highwater_sha256:gate::highwater_hash(&record).unwrap(),
        pinned_predecessor_sha256:record.predecessor_highwater_sha256,
    };
    Fixture{dir,journal,signed,policy}
}
fn refuse(f:&Fixture,needle:&str){
    let v=f.assess();
    assert!(!v.documentary_consistent,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|r|r==needle),"{:?}",v.reasons);
    assert!(!v.independently_authenticated_custody);
    assert!(!v.external_historical_retention_proven);
    assert_eq!(v.operational_authority,"HOLD");
    assert!(!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn historical_prefix_with_successor_is_documentary_only(){
    let f=fixture();let v=f.assess();
    assert!(v.documentary_consistent,"{:?}",v.reasons);
    assert_eq!(v.local_sequence,Some(2));
    assert_eq!(v.witnessed_sequence,1);
    assert!(!v.independently_authenticated_custody);
    assert_eq!(v.operational_authority,"HOLD");
}
#[test]fn forged_highwater_signature_refused(){
    let mut f=fixture();f.signed.signature_hex="00".repeat(64);
    refuse(&f,"HIGHWATER_SIGNATURE_INVALID");
}
#[test]fn wrong_signer_key_pin_refused(){
    let mut f=fixture();f.policy.pinned_key_sha256="b".repeat(64);
    refuse(&f,"HIGHWATER_KEY_PIN_MISMATCH");
}
#[test]fn wrong_document_pin_refused(){
    let mut f=fixture();f.policy.pinned_highwater_sha256="c".repeat(64);
    refuse(&f,"HIGHWATER_DOCUMENT_PIN_MISMATCH");
}
#[test]fn rollback_below_historical_sequence_refused(){
    let mut f=fixture();f.signed.record.witnessed_sequence=3;f.resign();f.repin();
    refuse(&f,"SUCCESSION_ROLLBACK_BELOW_HIGHWATER");
}
#[test]fn missing_consumption_history_refused(){
    let f=fixture();fs::remove_file(&f.journal).unwrap();
    refuse(&f,"SUCCESSION_ROLLBACK_BELOW_HIGHWATER");
}
#[test]fn alternate_historical_receipt_refused_even_if_signed(){
    let mut f=fixture();f.signed.record.witnessed_receipt_sha256="d".repeat(64);
    f.resign();f.repin();refuse(&f,"HISTORICAL_SUCCESSION_PREFIX_DIVERGENCE");
}
#[test]fn altered_challenge_refused_even_if_signed(){
    let mut f=fixture();f.signed.record.witnessed_challenge_nonce="alternate".into();
    f.resign();f.repin();refuse(&f,"HISTORICAL_SUCCESSION_CHALLENGE_DIVERGENCE");
}
#[test]fn substituted_succession_record_refused(){
    let mut f=fixture();f.signed.record.witnessed_succession_sha256="e".repeat(64);
    f.resign();f.repin();refuse(&f,"HISTORICAL_SUCCESSION_RECORD_DIVERGENCE");
}
#[test]fn substituted_successor_id_refused(){
    let mut f=fixture();f.signed.record.witnessed_successor_id="other".into();
    f.resign();f.repin();refuse(&f,"HISTORICAL_SUCCESSOR_IDENTITY_DIVERGENCE");
}
#[test]fn substituted_successor_key_refused(){
    let mut f=fixture();f.signed.record.witnessed_successor_key_sha256="f".repeat(64);
    f.resign();f.repin();refuse(&f,"HISTORICAL_SUCCESSOR_IDENTITY_DIVERGENCE");
}
#[test]fn substituted_successor_epoch_refused(){
    let mut f=fixture();f.signed.record.witnessed_epoch=2;
    f.resign();f.repin();refuse(&f,"HISTORICAL_SUCCESSOR_IDENTITY_DIVERGENCE");
}
#[test]fn replayed_witness_nonce_refused(){
    let mut f=fixture();f.policy.consumed_checkpoint_nonces
        .push(f.signed.record.checkpoint_nonce.clone());
    refuse(&f,"HIGHWATER_CHECKPOINT_NONCE_REPLAY_OR_MISMATCH");
}
#[test]fn witness_nonce_collides_with_consumed_challenge_refused(){
    let mut f=fixture();
    f.signed.record.checkpoint_nonce=f.signed.record.witnessed_challenge_nonce.clone();
    f.policy.expected_checkpoint_nonce=f.signed.record.checkpoint_nonce.clone();
    f.resign();f.repin();
    refuse(&f,"HIGHWATER_CHECKPOINT_NONCE_REPLAY_OR_MISMATCH");
}
#[test]fn origin_control_collision_refused(){
    let mut f=fixture();
    f.policy.originating_control_root=f.signed.record.custodian_control_root.clone();
    refuse(&f,"DECLARED_HIGHWATER_CONTROL_COLLISION");
}
#[test]fn predecessor_pin_refused(){
    let mut f=fixture();f.signed.record.predecessor_highwater_sha256="b".repeat(64);
    f.resign();f.repin();refuse(&f,"HIGHWATER_PREDECESSOR_PIN_MISMATCH");
}
#[test]fn torn_journal_refused(){
    let f=fixture();use std::io::Write;
    let mut out=fs::OpenOptions::new().append(true).open(&f.journal).unwrap();
    out.write_all(b"torn").unwrap();
    refuse(&f,"LOCAL_SUCCESSION_HISTORY_INVALID:SUCCESSION_JOURNAL_TORN_TAIL");
}
#[test]fn changed_journal_history_refused(){
    let f=fixture();let modified=fs::read_to_string(&f.journal).unwrap()
        .replace("succession-challenge-1","mutated-challenge");
    fs::write(&f.journal,modified).unwrap();
    refuse(&f,"LOCAL_SUCCESSION_HISTORY_INVALID:SUCCESSION_JOURNAL_CHAIN_CORRUPTION");
}
