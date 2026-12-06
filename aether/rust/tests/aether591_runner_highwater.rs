use aether_evidence::{
    cross_runner_enrollment_590::{Receipt, GENESIS, JOURNAL_SCHEMA},
    runner_highwater_591::{self as gate, Highwater, Policy, SignedHighwater, SCHEMA},
    sha256_hex, PublicJwk,
};
use base64::{engine::general_purpose::URL_SAFE_NO_PAD, Engine as _};
use p256::ecdsa::{signature::Signer, Signature, SigningKey};
use std::{fs, path::PathBuf, sync::atomic::{AtomicUsize, Ordering}};
static NEXT: AtomicUsize=AtomicUsize::new(0);
fn key()->SigningKey{SigningKey::from_slice(&[91u8;32]).unwrap()}
fn jwk()->PublicJwk{
    let signer=key();let point=signer.verifying_key().to_encoded_point(false);
    let b=point.as_bytes();
    PublicJwk{kty:"EC".into(),crv:"P-256".into(),
        x:URL_SAFE_NO_PAD.encode(&b[1..33]),
        y:URL_SAFE_NO_PAD.encode(&b[33..65])}
}
fn receipt(n:u64,prior:&str)->Receipt{
    let mut r=Receipt{
        schema:JOURNAL_SCHEMA.into(),sequence:n,previous_sha256:prior.into(),
        challenge_a:format!("runner-A-{n}"),challenge_b:format!("runner-B-{n}"),
        enrollment_sha256:sha256_hex(format!("enrollment-{n}").as_bytes()),
        highwater_sha256:sha256_hex(format!("highwater-{n}").as_bytes()),
        receipt_sha256:String::new(),
    };
    r.receipt_sha256=sha256_hex(&serde_json::to_vec(&(
        &r.schema,r.sequence,&r.previous_sha256,&r.challenge_a,&r.challenge_b,
        &r.enrollment_sha256,&r.highwater_sha256)).unwrap());
    r
}
struct Fixture{dir:PathBuf,journal:PathBuf,signed:SignedHighwater,policy:Policy}
impl Drop for Fixture{fn drop(&mut self){let _=fs::remove_dir_all(&self.dir);}}
impl Fixture{
    fn assess(&self)->gate::Verdict{gate::assess(&self.journal,&self.signed,&self.policy)}
    fn resign(&mut self){
        let sig:Signature=key().sign(&serde_json::to_vec(&self.signed.record).unwrap());
        self.signed.signature_hex=hex::encode(sig.to_bytes());
    }
    fn repin(&mut self){
        self.policy.pinned_highwater_sha256=gate::highwater_hash(&self.signed.record).unwrap();
    }
}
fn fixture()->Fixture{
    let dir=std::env::temp_dir().join(format!("aether591-{}-{}",
        std::process::id(),NEXT.fetch_add(1,Ordering::SeqCst)));
    fs::create_dir_all(&dir).unwrap();
    let journal=dir.join("runner-590.jsonl");
    let r1=receipt(1,GENESIS);
    let r2=receipt(2,&r1.receipt_sha256);
    fs::write(&journal,format!("{}\n{}\n",
        serde_json::to_string(&r1).unwrap(),
        serde_json::to_string(&r2).unwrap())).unwrap();
    let record=Highwater{
        schema:SCHEMA.into(),ledger_id:"synthetic-590-ledger".into(),
        witnessed_sequence:1,witnessed_receipt_sha256:r1.receipt_sha256,
        witnessed_challenge_a:r1.challenge_a,witnessed_challenge_b:r1.challenge_b,
        predecessor_highwater_sha256:"a".repeat(64),
        custodian_id:"synthetic-custodian-591".into(),
        custodian_control_root:"declared-separate-control".into(),
        checkpoint_nonce:"checkpoint-591".into(),
    };
    let sig:Signature=key().sign(&serde_json::to_vec(&record).unwrap());
    let signed=SignedHighwater{record:record.clone(),
        signature_hex:hex::encode(sig.to_bytes())};
    let public=jwk();
    let policy=Policy{
        expected_ledger_id:record.ledger_id.clone(),
        expected_custodian_id:record.custodian_id.clone(),
        expected_custodian_control_root:record.custodian_control_root.clone(),
        originating_control_root:"originating-control".into(),
        expected_checkpoint_nonce:record.checkpoint_nonce.clone(),
        previously_consumed_nonces:vec![],
        pinned_custodian_key_sha256:sha256_hex(&serde_json::to_vec(&public).unwrap()),
        pinned_custodian_key:public,
        pinned_highwater_sha256:gate::highwater_hash(&record).unwrap(),
        pinned_predecessor_sha256:record.predecessor_highwater_sha256,
    };
    Fixture{dir,journal,signed,policy}
}
fn refuse(f:&Fixture,reason:&str){
    let v=f.assess();
    assert!(!v.documentary_consistent,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|r|r==reason),"{:?}",v.reasons);
    assert!(!v.independently_retained);
    assert_eq!(v.operational_authority,"HOLD");
    assert!(!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn signed_prefix_with_later_receipt_is_documentary_only(){
    let f=fixture();let v=f.assess();
    assert!(v.documentary_consistent,"{:?}",v.reasons);
    assert_eq!(v.observed_sequence,Some(2));
    assert_eq!(v.witnessed_sequence,1);
    assert!(!v.independently_retained);
    assert_eq!(v.operational_authority,"HOLD");
}
#[test]fn signature_forgery_refused(){
    let mut f=fixture();f.signed.signature_hex="00".repeat(64);
    refuse(&f,"HIGHWATER_SIGNATURE_INVALID");
}
#[test]fn custodian_key_pin_substitution_refused(){
    let mut f=fixture();f.policy.pinned_custodian_key_sha256="c".repeat(64);
    refuse(&f,"HIGHWATER_CUSTODIAN_KEY_PIN_MISMATCH");
}
#[test]fn document_pin_substitution_refused(){
    let mut f=fixture();f.policy.pinned_highwater_sha256="d".repeat(64);
    refuse(&f,"HIGHWATER_RECORD_PIN_MISMATCH");
}
#[test]fn historical_prefix_divergence_refused_even_with_valid_signature(){
    let mut f=fixture();f.signed.record.witnessed_receipt_sha256="e".repeat(64);
    f.resign();f.repin();
    refuse(&f,"HISTORICAL_CROSS_RUNNER_PREFIX_DIVERGENCE");
}
#[test]fn runner_challenge_substitution_refused_even_with_valid_signature(){
    let mut f=fixture();f.signed.record.witnessed_challenge_b="substitute-B".into();
    f.resign();f.repin();
    refuse(&f,"HISTORICAL_RUNNER_CHALLENGE_DIVERGENCE");
}
#[test]fn rollback_below_highwater_refused(){
    let mut f=fixture();f.signed.record.witnessed_sequence=3;
    f.resign();f.repin();
    refuse(&f,"CROSS_RUNNER_ROLLBACK_BELOW_HIGHWATER");
}
#[test]fn removed_journal_refused(){
    let f=fixture();fs::remove_file(&f.journal).unwrap();
    refuse(&f,"CROSS_RUNNER_ROLLBACK_BELOW_HIGHWATER");
}
#[test]fn torn_journal_refused(){
    let f=fixture();
    use std::io::Write;
    let mut output=fs::OpenOptions::new().append(true).open(&f.journal).unwrap();
    output.write_all(b"torn").unwrap();
    refuse(&f,"CROSS_RUNNER_JOURNAL_INVALID:CROSS_RUNNER_TORN_TAIL");
}
#[test]fn corrupted_journal_refused(){
    let f=fixture();
    let altered=fs::read_to_string(&f.journal).unwrap().replace("runner-A-1","tampered-A-1");
    fs::write(&f.journal,altered).unwrap();
    refuse(&f,"CROSS_RUNNER_JOURNAL_INVALID:CROSS_RUNNER_CHAIN_CORRUPTION");
}
#[test]fn checkpoint_nonce_replay_refused(){
    let mut f=fixture();
    f.policy.previously_consumed_nonces.push(f.signed.record.checkpoint_nonce.clone());
    refuse(&f,"HIGHWATER_CHECKPOINT_NONCE_REPLAY");
}
#[test]fn colliding_runner_challenge_and_checkpoint_nonce_refused(){
    let mut f=fixture();
    f.signed.record.checkpoint_nonce=f.signed.record.witnessed_challenge_a.clone();
    f.policy.expected_checkpoint_nonce=f.signed.record.checkpoint_nonce.clone();
    f.resign();f.repin();
    refuse(&f,"HIGHWATER_CHECKPOINT_NONCE_REPLAY");
}
#[test]fn declared_control_root_collision_refused(){
    let mut f=fixture();
    f.policy.originating_control_root=f.signed.record.custodian_control_root.clone();
    refuse(&f,"DECLARED_CUSTODIAN_CONTROL_COLLISION");
}
#[test]fn predecessor_substitution_refused(){
    let mut f=fixture();f.signed.record.predecessor_highwater_sha256="f".repeat(64);
    f.resign();f.repin();
    refuse(&f,"HIGHWATER_PREDECESSOR_MISMATCH");
}
#[test]fn substituted_custodian_identity_refused(){
    let mut f=fixture();f.signed.record.custodian_id="other".into();
    f.resign();f.repin();
    refuse(&f,"HIGHWATER_CUSTODIAN_ID_MISMATCH");
}
#[test]fn zero_historical_sequence_refused(){
    let mut f=fixture();f.signed.record.witnessed_sequence=0;
    f.resign();f.repin();
    refuse(&f,"HIGHWATER_ORDINAL_OR_CHALLENGES_INVALID");
}
