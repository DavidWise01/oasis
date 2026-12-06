// Synthetic P-256 evidence; AETHER-603 documentary qualification only.
use aether_evidence::{
    witness_consumption_602::{Receipt,GENESIS,SCHEMA as RECEIPT_SCHEMA},
    witness_highwater_603::{self as gate,Highwater,Policy,SignedHighwater,SCHEMA},
    sha256_hex,PublicJwk,
};
use base64::{engine::general_purpose::URL_SAFE_NO_PAD,Engine as _};
use p256::ecdsa::{signature::Signer,Signature,SigningKey};
use std::{fs,path::PathBuf,sync::atomic::{AtomicUsize,Ordering}};
static NEXT:AtomicUsize=AtomicUsize::new(0);
fn signer()->SigningKey{SigningKey::from_slice(&[103u8;32]).unwrap()}
fn jwk()->PublicJwk{
    let s=signer();let p=s.verifying_key().to_encoded_point(false);
    let b=p.as_bytes();
    PublicJwk{kty:"EC".into(),crv:"P-256".into(),
        x:URL_SAFE_NO_PAD.encode(&b[1..33]),y:URL_SAFE_NO_PAD.encode(&b[33..65])}
}
fn receipt(n:u64,prior:&str)->Receipt{
    let mut r=Receipt{schema:RECEIPT_SCHEMA.into(),sequence:n,
        previous_sha256:prior.into(),challenge_nonce:format!("consume-{n}"),
        witness_id:format!("witness-{n}"),witness_epoch:n,
        signed_enrollment_sha256:sha256_hex(format!("signed-{n}").as_bytes()),
        enrollment_record_sha256:sha256_hex(format!("enroll-{n}").as_bytes()),
        frozen_highwater_sha256:sha256_hex(format!("frozen-{n}").as_bytes()),
        predecessor_enrollment_sha256:sha256_hex(format!("previous-{n}").as_bytes()),
        receipt_sha256:String::new()};
    r.receipt_sha256=sha256_hex(&serde_json::to_vec(&(
        &r.schema,r.sequence,&r.previous_sha256,&r.challenge_nonce,
        &r.witness_id,r.witness_epoch,&r.signed_enrollment_sha256,
        &r.enrollment_record_sha256,&r.frozen_highwater_sha256,
        &r.predecessor_enrollment_sha256)).unwrap());
    r
}
struct Fixture{dir:PathBuf,journal:PathBuf,signed:SignedHighwater,policy:Policy}
impl Drop for Fixture{fn drop(&mut self){let _=fs::remove_dir_all(&self.dir);}}
impl Fixture{
    fn check(&self)->gate::Verdict{gate::assess(&self.journal,&self.signed,&self.policy)}
    fn resign(&mut self){
        let sig:Signature=signer().sign(&serde_json::to_vec(&self.signed.record).unwrap());
        self.signed.signature_hex=hex::encode(sig.to_bytes());
    }
    fn repin(&mut self){
        self.policy.pinned_highwater_sha256=gate::highwater_hash(&self.signed.record).unwrap();
    }
}
fn fixture()->Fixture{
    let dir=std::env::temp_dir().join(format!("aether603-{}-{}",
        std::process::id(),NEXT.fetch_add(1,Ordering::SeqCst)));
    fs::create_dir_all(&dir).unwrap();
    let journal=dir.join("602.jsonl");
    let a=receipt(1,GENESIS);let b=receipt(2,&a.receipt_sha256);
    fs::write(&journal,format!("{}\n{}\n",
        serde_json::to_string(&a).unwrap(),serde_json::to_string(&b).unwrap())).unwrap();
    let record=Highwater{
        schema:SCHEMA.into(),ledger_id:"synthetic-witness-602".into(),
        sequence:1,receipt_sha256:a.receipt_sha256,
        challenge_nonce:a.challenge_nonce,witness_id:a.witness_id,
        witness_epoch:a.witness_epoch,
        signed_enrollment_sha256:a.signed_enrollment_sha256,
        enrollment_record_sha256:a.enrollment_record_sha256,
        frozen_highwater_sha256:a.frozen_highwater_sha256,
        predecessor_enrollment_sha256:a.predecessor_enrollment_sha256,
        predecessor_highwater_sha256:"a".repeat(64),
        custodian_id:"retainer-603".into(),custodian_control_root:"retainer-control".into(),
        checkpoint_nonce:"checkpoint-603".into(),
    };
    let sig:Signature=signer().sign(&serde_json::to_vec(&record).unwrap());
    let signed=SignedHighwater{record:record.clone(),
        signature_hex:hex::encode(sig.to_bytes())};
    let key=jwk();
    let policy=Policy{
        expected_ledger_id:record.ledger_id.clone(),
        expected_custodian_id:record.custodian_id.clone(),
        expected_control_root:record.custodian_control_root.clone(),
        originating_control_root:"origin-control".into(),
        expected_checkpoint_nonce:record.checkpoint_nonce.clone(),
        consumed_checkpoint_nonces:vec![],
        pinned_key_sha256:sha256_hex(&serde_json::to_vec(&key).unwrap()),
        pinned_key:key,pinned_highwater_sha256:gate::highwater_hash(&record).unwrap(),
        pinned_predecessor_sha256:record.predecessor_highwater_sha256,
    };
    Fixture{dir,journal,signed,policy}
}
fn reject(f:&Fixture,needle:&str){
    let v=f.check();assert!(!v.documentary_consistent,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|r|r==needle),"{:?}",v.reasons);
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
    assert_eq!(v.operational_authority,"HOLD");
}
#[test]fn signed_prefix_with_successor_documentary_only_603(){
    let f=fixture();let v=f.check();assert!(v.documentary_consistent,"{:?}",v.reasons);
    assert_eq!(v.observed_sequence,Some(2));
    assert_eq!(v.witnessed_sequence,1);
    assert!(!v.independent_historical_custody);
    assert_eq!(v.operational_authority,"HOLD");
}
#[test]fn forged_signature_603(){
    let mut f=fixture();f.signed.signature_hex="00".repeat(64);
    reject(&f,"HIGHWATER_SIGNATURE_INVALID");
}
#[test]fn substituted_key_pin_603(){
    let mut f=fixture();f.policy.pinned_key_sha256="b".repeat(64);
    reject(&f,"CUSTODIAN_KEY_PIN_MISMATCH");
}
#[test]fn substituted_document_pin_603(){
    let mut f=fixture();f.policy.pinned_highwater_sha256="c".repeat(64);
    reject(&f,"HIGHWATER_DOCUMENT_PIN_MISMATCH");
}
#[test]fn removed_historical_journal_603(){
    let f=fixture();fs::remove_file(&f.journal).unwrap();
    reject(&f,"HISTORICAL_ROLLBACK_BELOW_HIGHWATER");
}
#[test]fn rollback_below_witnessed_ordinal_603(){
    let mut f=fixture();f.signed.record.sequence=3;f.resign();f.repin();
    reject(&f,"HISTORICAL_ROLLBACK_BELOW_HIGHWATER");
}
#[test]fn replaced_historical_receipt_603(){
    let mut f=fixture();f.signed.record.receipt_sha256="d".repeat(64);
    f.resign();f.repin();reject(&f,"HISTORICAL_RECEIPT_DIVERGENCE");
}
#[test]fn replaced_challenge_603(){
    let mut f=fixture();f.signed.record.challenge_nonce="other".into();
    f.resign();f.repin();reject(&f,"HISTORICAL_CHALLENGE_DIVERGENCE");
}
#[test]fn replaced_witness_identity_603(){
    let mut f=fixture();f.signed.record.witness_id="other".into();
    f.resign();f.repin();reject(&f,"HISTORICAL_WITNESS_IDENTITY_DIVERGENCE");
}
#[test]fn replaced_witness_epoch_603(){
    let mut f=fixture();f.signed.record.witness_epoch=2;
    f.resign();f.repin();reject(&f,"HISTORICAL_WITNESS_IDENTITY_DIVERGENCE");
}
#[test]fn replaced_enrollment_hash_603(){
    let mut f=fixture();f.signed.record.enrollment_record_sha256="e".repeat(64);
    f.resign();f.repin();reject(&f,"HISTORICAL_ENROLLMENT_DIVERGENCE");
}
#[test]fn replaced_signed_enrollment_hash_603(){
    let mut f=fixture();f.signed.record.signed_enrollment_sha256="f".repeat(64);
    f.resign();f.repin();reject(&f,"HISTORICAL_ENROLLMENT_DIVERGENCE");
}
#[test]fn replaced_frozen_highwater_603(){
    let mut f=fixture();f.signed.record.frozen_highwater_sha256="b".repeat(64);
    f.resign();f.repin();reject(&f,"HISTORICAL_HIGHWATER_ANCESTRY_DIVERGENCE");
}
#[test]fn replaced_predecessor_enrollment_603(){
    let mut f=fixture();f.signed.record.predecessor_enrollment_sha256="c".repeat(64);
    f.resign();f.repin();reject(&f,"HISTORICAL_HIGHWATER_ANCESTRY_DIVERGENCE");
}
#[test]fn replayed_checkpoint_nonce_603(){
    let mut f=fixture();f.policy.consumed_checkpoint_nonces
        .push(f.signed.record.checkpoint_nonce.clone());
    reject(&f,"CHECKPOINT_CHALLENGE_REPLAY");
}
#[test]fn collided_checkpoint_challenge_603(){
    let mut f=fixture();f.signed.record.checkpoint_nonce=f.signed.record.challenge_nonce.clone();
    f.policy.expected_checkpoint_nonce=f.signed.record.checkpoint_nonce.clone();
    f.resign();f.repin();reject(&f,"CHECKPOINT_CHALLENGE_REPLAY");
}
#[test]fn substituted_predecessor_pin_603(){
    let mut f=fixture();f.signed.record.predecessor_highwater_sha256="b".repeat(64);
    f.resign();f.repin();reject(&f,"HIGHWATER_PREDECESSOR_MISMATCH");
}
#[test]fn colliding_custodian_controls_603(){
    let mut f=fixture();f.policy.originating_control_root=f.signed.record.custodian_control_root.clone();
    reject(&f,"CUSTODIAN_CONTROL_COLLISION");
}
#[test]fn torn_journal_tail_603(){
    let f=fixture();use std::io::Write;
    let mut file=fs::OpenOptions::new().append(true).open(&f.journal).unwrap();
    file.write_all(b"torn").unwrap();
    reject(&f,"CONSUMPTION_HISTORY_INVALID:JOURNAL_TORN_TAIL");
}
#[test]fn corrupted_historical_receipt_603(){
    let f=fixture();let raw=fs::read_to_string(&f.journal).unwrap()
        .replace("consume-1","changed-challenge");
    fs::write(&f.journal,raw).unwrap();
    reject(&f,"CONSUMPTION_HISTORY_INVALID:JOURNAL_CHAIN_CORRUPTION");
}
