use aether_evidence::{
    runner_consumption_584::{Receipt, GENESIS, SCHEMA as RECEIPT_SCHEMA},
    runner_highwater_585::{self, Highwater, Policy, SignedHighwater, SCHEMA},
    sha256_hex, PublicJwk,
};
use base64::{engine::general_purpose::URL_SAFE_NO_PAD, Engine as _};
use p256::ecdsa::{signature::Signer, Signature, SigningKey};
use std::{fs, path::PathBuf, sync::atomic::{AtomicUsize, Ordering}};
static NEXT: AtomicUsize=AtomicUsize::new(0);
fn signer()->SigningKey{SigningKey::from_slice(&[101;32]).unwrap()}
fn jwk()->PublicJwk{
    let s=signer();let p=s.verifying_key().to_encoded_point(false);let b=p.as_bytes();
    PublicJwk{kty:"EC".into(),crv:"P-256".into(),
        x:URL_SAFE_NO_PAD.encode(&b[1..33]),
        y:URL_SAFE_NO_PAD.encode(&b[33..65])}
}
fn receipt(n:u64,prior:&str)->Receipt{
    let mut r=Receipt{
        schema:RECEIPT_SCHEMA.into(),sequence:n,previous_sha256:prior.into(),
        runner_a_challenge:format!("runner-a-{n}"),
        runner_b_challenge:format!("runner-b-{n}"),
        runner_a_enrollment_sha256:sha256_hex(format!("enroll-a-{n}").as_bytes()),
        runner_b_enrollment_sha256:sha256_hex(format!("enroll-b-{n}").as_bytes()),
        highwater_sha256:sha256_hex(format!("historical-{n}").as_bytes()),
        receipt_sha256:String::new(),
    };
    r.receipt_sha256=sha256_hex(&serde_json::to_vec(&(
        &r.schema,r.sequence,&r.previous_sha256,
        &r.runner_a_challenge,&r.runner_b_challenge,
        &r.runner_a_enrollment_sha256,&r.runner_b_enrollment_sha256,
        &r.highwater_sha256)).unwrap());
    r
}
struct Fixture{dir:PathBuf,journal:PathBuf,signed:SignedHighwater,policy:Policy}
impl Drop for Fixture{fn drop(&mut self){let _=fs::remove_dir_all(&self.dir);}}
impl Fixture{
    fn assess(&self)->runner_highwater_585::Verdict{
        runner_highwater_585::assess(&self.journal,&self.signed,&self.policy)
    }
    fn resign(&mut self){
        let sig:Signature=signer().sign(&serde_json::to_vec(&self.signed.record).unwrap());
        self.signed.signature_hex=hex::encode(sig.to_bytes());
    }
    fn repin(&mut self){
        self.policy.pinned_highwater_sha256=
            runner_highwater_585::highwater_hash(&self.signed.record).unwrap();
    }
}
fn fixture()->Fixture{
    let dir=std::env::temp_dir().join(format!("aether585-{}-{}",
        std::process::id(),NEXT.fetch_add(1,Ordering::SeqCst)));
    fs::create_dir_all(&dir).unwrap();
    let journal=dir.join("runner-consumption.jsonl");
    let first=receipt(1,GENESIS);
    let second=receipt(2,&first.receipt_sha256);
    fs::write(&journal,format!("{}\n{}\n",
        serde_json::to_string(&first).unwrap(),
        serde_json::to_string(&second).unwrap())).unwrap();
    let record=Highwater{
        schema:SCHEMA.into(),ledger_id:"runner-ledger-585".into(),
        witnessed_sequence:1,witnessed_receipt_sha256:first.receipt_sha256,
        predecessor_highwater_sha256:"a".repeat(64),
        challenge_nonce:"fresh-highwater-585".into(),
        custodian_id:"custodian-585-synthetic".into(),
        declared_control_root:"synthetic-other-root".into(),
        acquisition_run_id:585,
    };
    let sig:Signature=signer().sign(&serde_json::to_vec(&record).unwrap());
    let signed=SignedHighwater{
        record:record.clone(),signature_hex:hex::encode(sig.to_bytes())};
    let public=jwk();
    let policy=Policy{
        expected_ledger_id:record.ledger_id.clone(),
        expected_custodian_id:record.custodian_id.clone(),
        expected_control_root:record.declared_control_root.clone(),
        origin_control_root:"synthetic-origin-root".into(),
        expected_acquisition_run_id:record.acquisition_run_id,
        expected_challenge_nonce:record.challenge_nonce.clone(),
        consumed_challenge_nonces:vec![],
        pinned_key_sha256:sha256_hex(&serde_json::to_vec(&public).unwrap()),
        pinned_key:public,
        pinned_highwater_sha256:runner_highwater_585::highwater_hash(&record).unwrap(),
        pinned_predecessor_highwater_sha256:record.predecessor_highwater_sha256,
    };
    Fixture{dir,journal,signed,policy}
}
fn refuse(f:&Fixture,reason:&str){
    let v=f.assess();
    assert!(!v.documentary_consistent,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|r|r==reason),"{:?}",v.reasons);
    assert!(!v.independently_authenticated_custody);
    assert!(!v.external_historical_retention_proven);
    assert_eq!(v.operational_authority,"HOLD");
    assert!(!v.physical_act_allowed && !v.may_recover);
}
#[test]fn signed_historical_prefix_is_documentary_only(){
    let f=fixture();let v=f.assess();
    assert!(v.documentary_consistent,"{:?}",v.reasons);
    assert_eq!(v.local_sequence,Some(2));
    assert_eq!(v.witnessed_sequence,1);
    assert!(!v.independently_authenticated_custody);
    assert!(!v.external_historical_retention_proven);
    assert_eq!(v.operational_authority,"HOLD");
}
#[test]fn forged_highwater_signature_refused(){
    let mut f=fixture();f.signed.signature_hex="00".repeat(64);
    refuse(&f,"HIGHWATER_SIGNATURE_INVALID");
}
#[test]fn substituted_custodian_pin_refused(){
    let mut f=fixture();f.policy.pinned_key_sha256="c".repeat(64);
    refuse(&f,"HIGHWATER_CUSTODIAN_KEY_PIN_MISMATCH");
}
#[test]fn substituted_highwater_document_pin_refused(){
    let mut f=fixture();f.policy.pinned_highwater_sha256="d".repeat(64);
    refuse(&f,"HIGHWATER_DOCUMENT_PIN_MISMATCH");
}
#[test]fn historical_head_divergence_refused_even_with_valid_signature(){
    let mut f=fixture();f.signed.record.witnessed_receipt_sha256="e".repeat(64);
    f.resign();f.repin();refuse(&f,"HISTORICAL_RUNNER_PREFIX_DIVERGENCE");
}
#[test]fn rollback_below_highwater_refused(){
    let mut f=fixture();f.signed.record.witnessed_sequence=3;
    f.resign();f.repin();refuse(&f,"RUNNER_CONSUMPTION_ROLLBACK_BELOW_HIGHWATER");
}
#[test]fn missing_consumption_journal_refused(){
    let f=fixture();fs::remove_file(&f.journal).unwrap();
    refuse(&f,"RUNNER_CONSUMPTION_ROLLBACK_BELOW_HIGHWATER");
}
#[test]fn torn_journal_tail_refused(){
    let f=fixture();
    use std::io::Write;
    let mut o=fs::OpenOptions::new().append(true).open(&f.journal).unwrap();
    o.write_all(b"partial").unwrap();
    refuse(&f,"LOCAL_CONSUMPTION_INVALID:RECEIPT_LEDGER_TORN_TAIL");
}
#[test]fn corrupted_local_receipt_refused(){
    let f=fixture();
    let raw=fs::read_to_string(&f.journal).unwrap().replace("runner-a-1","forged---1");
    fs::write(&f.journal,raw).unwrap();
    refuse(&f,"LOCAL_CONSUMPTION_INVALID:RECEIPT_CHAIN_CORRUPTION");
}
#[test]fn consumed_challenge_refused(){
    let mut f=fixture();
    f.policy.consumed_challenge_nonces.push(f.signed.record.challenge_nonce.clone());
    refuse(&f,"HIGHWATER_NONCE_REPLAY_OR_MISMATCH");
}
#[test]fn colliding_control_root_refused(){
    let mut f=fixture();f.policy.origin_control_root=f.signed.record.declared_control_root.clone();
    refuse(&f,"DECLARED_HIGHWATER_CONTROL_COLLISION");
}
#[test]fn predecessor_substitution_refused(){
    let mut f=fixture();f.signed.record.predecessor_highwater_sha256="b".repeat(64);
    f.resign();f.repin();refuse(&f,"HIGHWATER_PREDECESSOR_PIN_MISMATCH");
}
#[test]fn wrong_acquisition_run_refused(){
    let mut f=fixture();f.signed.record.acquisition_run_id+=1;
    f.resign();f.repin();refuse(&f,"HIGHWATER_RUN_ID_MISMATCH");
}
#[test]fn changed_custodian_identity_refused(){
    let mut f=fixture();f.signed.record.custodian_id="substitute".into();
    f.resign();f.repin();refuse(&f,"HIGHWATER_CUSTODIAN_ID_MISMATCH");
}
#[test]fn zero_witness_ordinal_refused(){
    let mut f=fixture();f.signed.record.witnessed_sequence=0;
    f.resign();f.repin();refuse(&f,"HIGHWATER_SEQUENCE_OR_RECEIPT_INVALID");
}
