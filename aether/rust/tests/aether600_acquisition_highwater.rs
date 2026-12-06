// AETHER-600: deterministic synthetic P-256 signing and local JSONL histories.
// PASS means documentary consistency only, not independently retained custody.
use aether_evidence::{
    frozen_acquisition_599::{Receipt, GENESIS, SCHEMA as RECEIPT_SCHEMA},
    acquisition_highwater_600::{self as gate, Highwater, Policy, SignedHighwater, SCHEMA},
    sha256_hex, PublicJwk,
};
use base64::{engine::general_purpose::URL_SAFE_NO_PAD, Engine as _};
use p256::ecdsa::{signature::Signer, Signature, SigningKey};
use std::{fs, path::PathBuf, sync::atomic::{AtomicUsize, Ordering}};
static NEXT:AtomicUsize=AtomicUsize::new(0);
fn signing_key()->SigningKey{SigningKey::from_slice(&[100u8;32]).unwrap()}
fn jwk()->PublicJwk{
    let s=signing_key();
    let point=s.verifying_key().to_encoded_point(false);
    let b=point.as_bytes();
    PublicJwk{kty:"EC".into(),crv:"P-256".into(),
        x:URL_SAFE_NO_PAD.encode(&b[1..33]),
        y:URL_SAFE_NO_PAD.encode(&b[33..65])}
}
fn receipt(sequence:u64, previous:&str)->Receipt{
    let mut r=Receipt{
        schema:RECEIPT_SCHEMA.into(),sequence,previous_sha256:previous.into(),
        acquisition_challenge:format!("challenge-{sequence}-599"),
        signed_enrollment_sha256:sha256_hex(format!("signed-enrollment-{sequence}").as_bytes()),
        enrollment_record_sha256:sha256_hex(format!("enrollment-{sequence}").as_bytes()),
        acquired_highwater_sha256:sha256_hex(format!("acquired-{sequence}").as_bytes()),
        witness_checkpoint_sha256:sha256_hex(format!("checkpoint-{sequence}").as_bytes()),
        receipt_sha256:String::new(),
    };
    r.receipt_sha256=sha256_hex(&serde_json::to_vec(&(
        &r.schema,r.sequence,&r.previous_sha256,&r.acquisition_challenge,
        &r.signed_enrollment_sha256,&r.enrollment_record_sha256,
        &r.acquired_highwater_sha256,&r.witness_checkpoint_sha256,
    )).unwrap());
    r
}
struct Fixture{dir:PathBuf,journal:PathBuf,signed:SignedHighwater,policy:Policy}
impl Drop for Fixture{
    fn drop(&mut self){let _=fs::remove_dir_all(&self.dir);}
}
impl Fixture{
    fn assess(&self)->gate::Verdict{
        gate::assess(&self.journal,&self.signed,&self.policy)
    }
    fn resign(&mut self){
        let sig:Signature=signing_key().sign(&serde_json::to_vec(&self.signed.record).unwrap());
        self.signed.signature_hex=hex::encode(sig.to_bytes());
    }
    fn repin(&mut self){
        self.policy.pinned_highwater_sha256=gate::highwater_hash(&self.signed.record).unwrap();
    }
}
fn fixture()->Fixture{
    let dir=std::env::temp_dir().join(format!("aether600-{}-{}",
        std::process::id(), NEXT.fetch_add(1,Ordering::SeqCst)));
    fs::create_dir_all(&dir).unwrap();
    let journal=dir.join("acquisition-599.jsonl");
    let first=receipt(1,GENESIS);
    let second=receipt(2,&first.receipt_sha256);
    fs::write(&journal,format!("{}\n{}\n",
        serde_json::to_string(&first).unwrap(),
        serde_json::to_string(&second).unwrap())).unwrap();
    let record=Highwater{
        schema:SCHEMA.into(),ledger_id:"synthetic-acquisition-599".into(),
        sequence:1,receipt_sha256:first.receipt_sha256,
        acquisition_challenge:first.acquisition_challenge,
        signed_enrollment_sha256:first.signed_enrollment_sha256,
        enrollment_record_sha256:first.enrollment_record_sha256,
        acquired_highwater_sha256:first.acquired_highwater_sha256,
        witness_checkpoint_sha256:first.witness_checkpoint_sha256,
        predecessor_highwater_sha256:"a".repeat(64),
        witness_id:"synthetic-witness-600".into(),
        witness_control_root:"separate-declared-control".into(),
        witness_nonce:"witness-nonce-600".into(),
    };
    let sig:Signature=signing_key().sign(&serde_json::to_vec(&record).unwrap());
    let signed=SignedHighwater{record:record.clone(),
        signature_hex:hex::encode(sig.to_bytes())};
    let public=jwk();
    let policy=Policy{
        expected_ledger_id:record.ledger_id.clone(),
        expected_witness_id:record.witness_id.clone(),
        expected_witness_control_root:record.witness_control_root.clone(),
        originating_control_root:"originating-declared-control".into(),
        expected_witness_nonce:record.witness_nonce.clone(),
        consumed_witness_nonces:vec![],
        pinned_witness_key_sha256:sha256_hex(&serde_json::to_vec(&public).unwrap()),
        pinned_witness_key:public,
        pinned_highwater_sha256:gate::highwater_hash(&record).unwrap(),
        pinned_predecessor_highwater_sha256:record.predecessor_highwater_sha256,
    };
    Fixture{dir,journal,signed,policy}
}
fn refuse(f:&Fixture,reason:&str){
    let verdict=f.assess();
    assert!(!verdict.documentary_consistent,"{:?}",verdict.reasons);
    assert!(verdict.reasons.iter().any(|s|s==reason),"{:?}",verdict.reasons);
    assert!(!verdict.independently_retained);
    assert_eq!(verdict.operational_authority,"HOLD");
    assert!(!verdict.physical_act_allowed&&!verdict.may_recover);
}
#[test]fn signed_prefix_with_valid_successor_is_documentary_only(){
    let f=fixture();let v=f.assess();
    assert!(v.documentary_consistent,"{:?}",v.reasons);
    assert_eq!(v.observed_sequence,Some(2));
    assert_eq!(v.witnessed_sequence,1);
    assert!(!v.independently_retained);
    assert_eq!(v.operational_authority,"HOLD");
}
#[test]fn forged_signature_rejected(){
    let mut f=fixture();f.signed.signature_hex="00".repeat(64);
    refuse(&f,"HIGHWATER_SIGNATURE_INVALID");
}
#[test]fn substituted_witness_key_pin_rejected(){
    let mut f=fixture();f.policy.pinned_witness_key_sha256="b".repeat(64);
    refuse(&f,"HIGHWATER_WITNESS_KEY_PIN_MISMATCH");
}
#[test]fn substituted_document_pin_rejected(){
    let mut f=fixture();f.policy.pinned_highwater_sha256="c".repeat(64);
    refuse(&f,"HIGHWATER_RECORD_PIN_MISMATCH");
}
#[test]fn deleted_journal_rejected_as_rollback(){
    let f=fixture();fs::remove_file(&f.journal).unwrap();
    refuse(&f,"ACQUISITION_ROLLBACK_BELOW_HIGHWATER");
}
#[test]fn historical_ordinal_beyond_local_history_rejected(){
    let mut f=fixture();f.signed.record.sequence=3;
    f.resign();f.repin();refuse(&f,"ACQUISITION_ROLLBACK_BELOW_HIGHWATER");
}
#[test]fn substituted_historical_receipt_rejected(){
    let mut f=fixture();f.signed.record.receipt_sha256="d".repeat(64);
    f.resign();f.repin();refuse(&f,"HISTORICAL_ACQUISITION_PREFIX_DIVERGENCE");
}
#[test]fn substituted_acquisition_challenge_rejected(){
    let mut f=fixture();f.signed.record.acquisition_challenge="other-challenge".into();
    f.resign();f.repin();refuse(&f,"HISTORICAL_ACQUISITION_CHALLENGE_DIVERGENCE");
}
#[test]fn substituted_signed_enrollment_binding_rejected(){
    let mut f=fixture();f.signed.record.signed_enrollment_sha256="e".repeat(64);
    f.resign();f.repin();refuse(&f,"HISTORICAL_ENROLLMENT_BINDING_DIVERGENCE");
}
#[test]fn substituted_enrollment_record_binding_rejected(){
    let mut f=fixture();f.signed.record.enrollment_record_sha256="f".repeat(64);
    f.resign();f.repin();refuse(&f,"HISTORICAL_ENROLLMENT_BINDING_DIVERGENCE");
}
#[test]fn substituted_acquired_highwater_rejected(){
    let mut f=fixture();f.signed.record.acquired_highwater_sha256="a".repeat(64);
    f.resign();f.repin();refuse(&f,"HISTORICAL_SOURCE_HIGHWATER_DIVERGENCE");
}
#[test]fn substituted_witness_checkpoint_rejected(){
    let mut f=fixture();f.signed.record.witness_checkpoint_sha256="b".repeat(64);
    f.resign();f.repin();refuse(&f,"HISTORICAL_SOURCE_HIGHWATER_DIVERGENCE");
}
#[test]fn repeated_witness_nonce_rejected(){
    let mut f=fixture();f.policy.consumed_witness_nonces.push(f.signed.record.witness_nonce.clone());
    refuse(&f,"WITNESS_NONCE_REPLAY_OR_MISMATCH");
}
#[test]fn collided_witness_and_acquisition_challenge_rejected(){
    let mut f=fixture();
    f.signed.record.witness_nonce=f.signed.record.acquisition_challenge.clone();
    f.policy.expected_witness_nonce=f.signed.record.witness_nonce.clone();
    f.resign();f.repin();refuse(&f,"WITNESS_NONCE_REPLAY_OR_MISMATCH");
}
#[test]fn conflicting_control_roots_rejected(){
    let mut f=fixture();
    f.policy.originating_control_root=f.signed.record.witness_control_root.clone();
    refuse(&f,"DECLARED_WITNESS_CONTROL_COLLISION");
}
#[test]fn historical_predecessor_substitution_rejected(){
    let mut f=fixture();f.signed.record.predecessor_highwater_sha256="b".repeat(64);
    f.resign();f.repin();refuse(&f,"HIGHWATER_PREDECESSOR_MISMATCH");
}
#[test]fn altered_witness_identity_rejected(){
    let mut f=fixture();f.signed.record.witness_id="substitute".into();
    f.resign();f.repin();refuse(&f,"HIGHWATER_WITNESS_ID_MISMATCH");
}
#[test]fn torn_journal_tail_rejected(){
    let f=fixture();
    use std::io::Write;
    let mut file=fs::OpenOptions::new().append(true).open(&f.journal).unwrap();
    file.write_all(b"torn").unwrap();
    refuse(&f,"ACQUISITION_HISTORY_INVALID:ACQUISITION_JOURNAL_TORN_TAIL");
}
#[test]fn mutated_journal_hash_chain_rejected(){
    let f=fixture();
    let changed=fs::read_to_string(&f.journal).unwrap()
        .replace("challenge-1-599","rewritten-challenge");
    fs::write(&f.journal,changed).unwrap();
    refuse(&f,"ACQUISITION_HISTORY_INVALID:ACQUISITION_JOURNAL_CHAIN_CORRUPTION");
}
