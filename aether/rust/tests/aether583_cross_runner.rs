use aether_evidence::{
    acquired_highwater_582::Acquisition,
    cross_runner_583::{self, Expectation, Input, RunnerPolicy, RunnerReceipt, SignedRunnerReceipt, SCHEMA},
    enrollment_consumption_579::{Receipt, GENESIS, SCHEMA as RECEIPT_SCHEMA},
    highwater_checkpoint_580::{self, Highwater, Policy as HighwaterPolicy, SignedHighwater, SCHEMA as HIGHWATER_SCHEMA},
    sha256_hex, PublicJwk,
};
use base64::{engine::general_purpose::URL_SAFE_NO_PAD, Engine as _};
use p256::ecdsa::{signature::Signer, Signature, SigningKey};
use std::{fs, path::PathBuf, sync::atomic::{AtomicUsize, Ordering}};
static NEXT: AtomicUsize = AtomicUsize::new(0);
fn signing(seed: u8)->SigningKey { SigningKey::from_slice(&[seed;32]).unwrap() }
fn key(seed: u8)->PublicJwk {
    let signer=signing(seed);
    let point=signer.verifying_key().to_encoded_point(false);
    let b=point.as_bytes();
    PublicJwk { kty:"EC".into(), crv:"P-256".into(),
        x:URL_SAFE_NO_PAD.encode(&b[1..33]), y:URL_SAFE_NO_PAD.encode(&b[33..65]) }
}
fn sign_runner(r:&RunnerReceipt,seed:u8)->SignedRunnerReceipt {
    let s:Signature=signing(seed).sign(&serde_json::to_vec(r).unwrap());
    SignedRunnerReceipt{record:r.clone(),signature_hex:hex::encode(s.to_bytes())}
}
struct Runner {
    acquired:PathBuf,report:PathBuf,receipt:SignedRunnerReceipt,policy:RunnerPolicy,
}
struct Fixture {
    dir:PathBuf,journal:PathBuf,highwater_policy:HighwaterPolicy,
    a:Runner,b:Runner,expected:Expectation,
}
impl Drop for Fixture {fn drop(&mut self){let _=fs::remove_dir_all(&self.dir);}}
impl Fixture {
    fn assess(&self)->cross_runner_583::Verdict{
        let a=Input{journal:&self.journal,acquired_bytes:&self.a.acquired,
            acquisition_report:&self.a.report,highwater_policy:&self.highwater_policy,
            signed_runner:&self.a.receipt,runner_policy:&self.a.policy};
        let b=Input{journal:&self.journal,acquired_bytes:&self.b.acquired,
            acquisition_report:&self.b.report,highwater_policy:&self.highwater_policy,
            signed_runner:&self.b.receipt,runner_policy:&self.b.policy};
        cross_runner_583::assess(&a,&b,&self.expected)
    }
}
fn fixture()->Fixture{
    let dir=std::env::temp_dir().join(format!("aether583-{}-{}",
        std::process::id(),NEXT.fetch_add(1,Ordering::SeqCst)));
    fs::create_dir_all(&dir).unwrap();
    let journal=dir.join("consumption.jsonl");
    let mut r=Receipt{schema:RECEIPT_SCHEMA.into(),sequence:1,
        preceding_receipt_sha256:GENESIS.into(),
        enrollment_sha256:sha256_hex(b"enrollment"),witness_sha256:sha256_hex(b"witness"),
        enrollment_nonce:"nonce-583".into(),receipt_sha256:String::new()};
    r.receipt_sha256=sha256_hex(&serde_json::to_vec(&(
        &r.schema,r.sequence,&r.preceding_receipt_sha256,
        &r.enrollment_sha256,&r.witness_sha256,&r.enrollment_nonce)).unwrap());
    fs::write(&journal,format!("{}\n",serde_json::to_string(&r).unwrap())).unwrap();
    let highwater=Highwater{schema:HIGHWATER_SCHEMA.into(),ledger_id:"ledger-583".into(),
        sequence:1,head_sha256:r.receipt_sha256,
        predecessor_highwater_sha256:"a".repeat(64),
        challenge_nonce:"challenge-historical-583".into(),witness_id:"custodian-583".into()};
    let highwater_signature:Signature=signing(98).sign(&serde_json::to_vec(&highwater).unwrap());
    let signed=SignedHighwater{record:highwater.clone(),
        signature_hex:hex::encode(highwater_signature.to_bytes())};
    let public=key(98);
    let highwater_policy=HighwaterPolicy{
        expected_ledger_id:highwater.ledger_id.clone(),expected_witness_id:highwater.witness_id.clone(),
        pinned_witness_key_sha256:sha256_hex(&serde_json::to_vec(&public).unwrap()),
        pinned_witness_key:public,
        pinned_highwater_sha256:highwater_checkpoint_580::highwater_hash(&highwater).unwrap(),
        pinned_predecessor_highwater_sha256:highwater.predecessor_highwater_sha256,
        expected_challenge_nonce:highwater.challenge_nonce,consumed_challenge_nonces:vec![]};
    let raw=serde_json::to_vec(&signed).unwrap();
    let readback_sha=sha256_hex(&raw);
    let expectation=Expectation{
        run_id:47677463365,source_commit:"683f0c6f26dc7a5537e424c09b5b9b4f66fa1064".into(),
        expected_highwater_sha256:readback_sha.clone(),previously_used_challenges:vec![]};
    let make=|seed:u8, label:&str|{
        let acquired=dir.join(format!("acquired-{label}.json"));
        let report=dir.join(format!("report-{label}.json"));
        fs::write(&acquired,&raw).unwrap();
        let acquisition=Acquisition{
            schema:aether_evidence::acquired_highwater_582::SCHEMA.into(),
            documentary_consistent:true,externally_acquired_bytes:true,
            historical_signature_verified:false,independent_administration_verified:false,
            independently_authenticated_custody:false,operational_authority:"HOLD".into(),
            physical_act_allowed:false,may_recover:false,
            observed_sha256:Some(readback_sha.clone()),observed_bytes:Some(raw.len() as u64),
            source_host:Some("custodian.example.org".into()),reasons:vec![]};
        let report_bytes=serde_json::to_vec(&acquisition).unwrap();
        fs::write(&report,&report_bytes).unwrap();
        let record=RunnerReceipt{
            schema:SCHEMA.into(),runner_id:format!("runner-{label}"),
            operator_id:format!("operator-{label}"),
            administrator_id:format!("admin-{label}"),control_root:format!("root-{label}"),
            source_commit:expectation.source_commit.clone(),run_id:expectation.run_id,
            challenge_nonce:format!("nonce-{label}"),highwater_bytes_sha256:readback_sha.clone(),
            acquisition_report_sha256:sha256_hex(&report_bytes)};
        let public=key(seed);
        let policy=RunnerPolicy{expected_runner_id:record.runner_id.clone(),
            expected_challenge_nonce:record.challenge_nonce.clone(),
            pinned_key_sha256:sha256_hex(&serde_json::to_vec(&public).unwrap()),key:public};
        Runner{acquired,report,receipt:sign_runner(&record,seed),policy}
    };
    let a=make(82,"A");
    let b=make(83,"B");
    Fixture{dir,journal,highwater_policy,a,b,expected:expectation}
}
fn reject(f:&Fixture,reason:&str){
    let v=f.assess();
    assert!(!v.documentary_consistent,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|x|x==reason),"{:?}",v.reasons);
    assert!(!v.independently_authenticated_custody&&!v.physical_act_allowed&&!v.may_recover);
    assert_eq!(v.operational_authority,"HOLD");
}
#[test] fn both_runners_match_without_custody_promotion(){
    let f=fixture();let v=f.assess();
    assert!(v.documentary_consistent,"{:?}",v.reasons);
    assert!(!v.independently_authenticated_custody);
    assert_eq!(v.operational_authority,"HOLD");
}
#[test] fn runner_a_signature_forgery_rejected(){
    let mut f=fixture();f.a.receipt.signature_hex="00".repeat(64);
    reject(&f,"A:RUNNER_SIGNATURE_INVALID");
}
#[test] fn runner_b_key_substitution_rejected(){
    let mut f=fixture();f.b.policy.pinned_key_sha256="e".repeat(64);
    reject(&f,"B:RUNNER_KEY_PIN_INVALID");
}
#[test] fn shared_nonce_rejected_even_with_resigning(){
    let mut f=fixture();
    f.b.receipt.record.challenge_nonce=f.a.receipt.record.challenge_nonce.clone();
    f.b.policy.expected_challenge_nonce=f.b.receipt.record.challenge_nonce.clone();
    f.b.receipt=sign_runner(&f.b.receipt.record,83);
    reject(&f,"DECLARED_RUNNER_CONTROL_OR_CHALLENGE_COLLISION");
}
#[test] fn same_control_root_rejected(){
    let mut f=fixture();f.b.receipt.record.control_root=f.a.receipt.record.control_root.clone();
    f.b.receipt=sign_runner(&f.b.receipt.record,83);
    reject(&f,"DECLARED_RUNNER_CONTROL_OR_CHALLENGE_COLLISION");
}
#[test] fn previously_consumed_nonce_rejected(){
    let mut f=fixture();f.expected.previously_used_challenges.push("nonce-A".into());
    reject(&f,"A:RUNNER_CHALLENGE_REPLAY_OR_MISMATCH");
}
#[test] fn altered_acquisition_report_rejected(){
    let f=fixture();fs::write(&f.b.report,b"forged").unwrap();
    reject(&f,"B:RUNNER_ACQUISITION_REPORT_BYTES_MISMATCH");
}
#[test] fn substituted_highwater_bytes_rejected(){
    let f=fixture();fs::write(&f.a.acquired,b"other").unwrap();
    reject(&f,"A:ACQUIRED:EXTERNAL_HIGHWATER_BYTES_OR_PIN_MISMATCH");
}
#[test] fn altered_historical_journal_rejected(){
    let f=fixture();fs::remove_file(&f.journal).unwrap();
    reject(&f,"A:ACQUIRED:CONSUMPTION_ROLLBACK_BELOW_HIGHWATER");
}
#[test] fn forged_acquisition_claim_rejected(){
    let f=fixture();
    let mut report:Acquisition=serde_json::from_slice(&fs::read(&f.a.report).unwrap()).unwrap();
    report.independently_authenticated_custody=true;
    fs::write(&f.a.report,serde_json::to_vec(&report).unwrap()).unwrap();
    reject(&f,"A:ACQUIRED:ACQUISITION_REPORT_CLAIMS_INVALID");
}
#[test] fn wrong_commit_rejected(){
    let mut f=fixture();f.expected.source_commit="f".repeat(40);
    reject(&f,"A:RUNNER_IDENTITY_OR_COMMIT_MISMATCH");
}
