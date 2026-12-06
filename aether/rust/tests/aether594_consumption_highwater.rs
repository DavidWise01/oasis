use aether_evidence::{
    frozen_consumption_593::{Receipt, GENESIS, SCHEMA as RECEIPT_SCHEMA},
    consumption_highwater_594::{self as gate, Highwater, Policy, SignedHighwater, SCHEMA},
    sha256_hex, PublicJwk,
};
use base64::{engine::general_purpose::URL_SAFE_NO_PAD, Engine as _};
use p256::ecdsa::{signature::Signer, Signature, SigningKey};
use std::{fs, path::PathBuf, sync::atomic::{AtomicUsize, Ordering}};
static NEXT: AtomicUsize=AtomicUsize::new(0);
fn signer()->SigningKey {SigningKey::from_slice(&[94u8;32]).unwrap()}
fn jwk()->PublicJwk {
    let s=signer();let point=s.verifying_key().to_encoded_point(false);
    let b=point.as_bytes();
    PublicJwk{kty:"EC".into(),crv:"P-256".into(),
        x:URL_SAFE_NO_PAD.encode(&b[1..33]),
        y:URL_SAFE_NO_PAD.encode(&b[33..65])}
}
fn receipt(seq:u64,previous:&str)->Receipt {
    let mut r=Receipt{
        schema:RECEIPT_SCHEMA.into(),sequence:seq,previous_sha256:previous.into(),
        challenge_nonce:format!("challenge-{seq}-593"),
        frozen_enrollment_sha256:sha256_hex(format!("enrollment-{seq}").as_bytes()),
        frozen_highwater_sha256:sha256_hex(format!("frozen-{seq}").as_bytes()),
        historical_receipt_sha256:sha256_hex(format!("history-{seq}").as_bytes()),
        receipt_sha256:String::new(),
    };
    r.receipt_sha256=sha256_hex(&serde_json::to_vec(&(
        &r.schema,r.sequence,&r.previous_sha256,&r.challenge_nonce,
        &r.frozen_enrollment_sha256,&r.frozen_highwater_sha256,
        &r.historical_receipt_sha256,
    )).unwrap());
    r
}
struct Fixture{dir:PathBuf,journal:PathBuf,signed:SignedHighwater,policy:Policy}
impl Drop for Fixture {fn drop(&mut self){let _=fs::remove_dir_all(&self.dir);}}
impl Fixture {
    fn assess(&self)->gate::Verdict {gate::assess(&self.journal,&self.signed,&self.policy)}
    fn resign(&mut self) {
        let sig:Signature=signer().sign(&serde_json::to_vec(&self.signed.record).unwrap());
        self.signed.signature_hex=hex::encode(sig.to_bytes());
    }
    fn repin(&mut self) {
        self.policy.pinned_highwater_sha256=gate::highwater_hash(&self.signed.record).unwrap();
    }
}
fn fixture()->Fixture {
    let dir=std::env::temp_dir().join(format!("aether594-{}-{}",
        std::process::id(),NEXT.fetch_add(1,Ordering::SeqCst)));
    fs::create_dir_all(&dir).unwrap();
    let journal=dir.join("frozen-consumption-593.jsonl");
    let first=receipt(1,GENESIS);
    let second=receipt(2,&first.receipt_sha256);
    fs::write(&journal,format!("{}\n{}\n",
        serde_json::to_string(&first).unwrap(),
        serde_json::to_string(&second).unwrap())).unwrap();
    let record=Highwater{
        schema:SCHEMA.into(),ledger_id:"frozen-593-ledger".into(),
        sequence:1,receipt_sha256:first.receipt_sha256,
        challenge_nonce:first.challenge_nonce,
        enrollment_sha256:first.frozen_enrollment_sha256,
        frozen_highwater_sha256:first.frozen_highwater_sha256,
        predecessor_highwater_sha256:"a".repeat(64),
        custodian_id:"synthetic-retainer-594".into(),
        custodian_control_root:"synthetic-other-root".into(),
        witness_nonce:"witness-594-nonce".into(),
    };
    let sig:Signature=signer().sign(&serde_json::to_vec(&record).unwrap());
    let signed=SignedHighwater{
        record:record.clone(),signature_hex:hex::encode(sig.to_bytes())};
    let public=jwk();
    let policy=Policy {
        expected_ledger_id:record.ledger_id.clone(),
        expected_custodian_id:record.custodian_id.clone(),
        expected_custodian_control_root:record.custodian_control_root.clone(),
        originating_control_root:"synthetic-origin".into(),
        expected_witness_nonce:record.witness_nonce.clone(),
        previously_consumed_witness_nonces:vec![],
        pinned_custodian_key_sha256:sha256_hex(&serde_json::to_vec(&public).unwrap()),
        pinned_custodian_key:public,
        pinned_highwater_sha256:gate::highwater_hash(&record).unwrap(),
        pinned_predecessor_highwater_sha256:record.predecessor_highwater_sha256,
    };
    Fixture{dir,journal,signed,policy}
}
fn refuse(f:&Fixture,needle:&str) {
    let v=f.assess();
    assert!(!v.documentary_consistent,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|r|r==needle),"{:?}",v.reasons);
    assert!(!v.independent_historical_custody);
    assert_eq!(v.operational_authority,"HOLD");
    assert!(!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn signed_historical_prefix_with_successor_is_documentary_only() {
    let f=fixture();let v=f.assess();
    assert!(v.documentary_consistent,"{:?}",v.reasons);
    assert_eq!(v.observed_sequence,Some(2));
    assert_eq!(v.witnessed_sequence,1);
    assert!(!v.independent_historical_custody);
    assert_eq!(v.operational_authority,"HOLD");
}
#[test]fn forged_custodian_signature_rejected() {
    let mut f=fixture();f.signed.signature_hex="00".repeat(64);
    refuse(&f,"HIGHWATER_SIGNATURE_INVALID");
}
#[test]fn substituted_custodian_key_pin_rejected() {
    let mut f=fixture();f.policy.pinned_custodian_key_sha256="b".repeat(64);
    refuse(&f,"CUSTODIAN_KEY_PIN_MISMATCH");
}
#[test]fn substituted_highwater_document_pin_rejected() {
    let mut f=fixture();f.policy.pinned_highwater_sha256="c".repeat(64);
    refuse(&f,"HIGHWATER_DOCUMENT_PIN_MISMATCH");
}
#[test]fn witnessed_ordinal_rollback_rejected() {
    let mut f=fixture();f.signed.record.sequence=3;f.resign();f.repin();
    refuse(&f,"CONSUMPTION_ROLLBACK_BELOW_HIGHWATER");
}
#[test]fn absent_consumption_history_rejected() {
    let f=fixture();fs::remove_file(&f.journal).unwrap();
    refuse(&f,"CONSUMPTION_ROLLBACK_BELOW_HIGHWATER");
}
#[test]fn altered_historical_receipt_rejected_even_when_signed() {
    let mut f=fixture();
    f.signed.record.receipt_sha256="d".repeat(64);f.resign();f.repin();
    refuse(&f,"HISTORICAL_CONSUMPTION_PREFIX_DIVERGENCE");
}
#[test]fn altered_historical_challenge_rejected_even_when_signed() {
    let mut f=fixture();
    f.signed.record.challenge_nonce="substitute-challenge".into();
    f.resign();f.repin();refuse(&f,"HISTORICAL_CHALLENGE_DIVERGENCE");
}
#[test]fn substituted_enrollment_binding_rejected_even_when_signed() {
    let mut f=fixture();
    f.signed.record.enrollment_sha256="e".repeat(64);
    f.resign();f.repin();refuse(&f,"HISTORICAL_EVIDENCE_BINDING_DIVERGENCE");
}
#[test]fn substituted_frozen_highwater_binding_rejected_even_when_signed() {
    let mut f=fixture();
    f.signed.record.frozen_highwater_sha256="f".repeat(64);
    f.resign();f.repin();refuse(&f,"HISTORICAL_EVIDENCE_BINDING_DIVERGENCE");
}
#[test]fn replayed_witness_challenge_rejected() {
    let mut f=fixture();
    f.policy.previously_consumed_witness_nonces.push(f.signed.record.witness_nonce.clone());
    refuse(&f,"WITNESS_NONCE_REPLAY_OR_MISMATCH");
}
#[test]fn witness_nonce_collision_with_consumption_rejected() {
    let mut f=fixture();
    f.signed.record.witness_nonce=f.signed.record.challenge_nonce.clone();
    f.policy.expected_witness_nonce=f.signed.record.witness_nonce.clone();
    f.resign();f.repin();refuse(&f,"WITNESS_NONCE_REPLAY_OR_MISMATCH");
}
#[test]fn substituted_custodian_identity_rejected() {
    let mut f=fixture();
    f.signed.record.custodian_id="substitute".into();
    f.resign();f.repin();refuse(&f,"CUSTODIAN_IDENTITY_MISMATCH");
}
#[test]fn colliding_control_roots_rejected() {
    let mut f=fixture();
    f.policy.originating_control_root=f.signed.record.custodian_control_root.clone();
    refuse(&f,"DECLARED_CUSTODIAN_CONTROL_COLLISION");
}
#[test]fn substituted_predecessor_rejected() {
    let mut f=fixture();
    f.signed.record.predecessor_highwater_sha256="b".repeat(64);
    f.resign();f.repin();refuse(&f,"HIGHWATER_PREDECESSOR_MISMATCH");
}
#[test]fn torn_journal_tail_rejected() {
    let f=fixture();
    use std::io::Write;
    let mut output=fs::OpenOptions::new().append(true).open(&f.journal).unwrap();
    output.write_all(b"torn").unwrap();
    refuse(&f,"CONSUMPTION_HISTORY_INVALID:JOURNAL_TORN_TAIL");
}
#[test]fn tampered_consumption_chain_rejected() {
    let f=fixture();
    let modified=fs::read_to_string(&f.journal).unwrap()
        .replace("challenge-1-593","forged-1-593");
    fs::write(&f.journal,modified).unwrap();
    refuse(&f,"CONSUMPTION_HISTORY_INVALID:JOURNAL_CHAIN_CORRUPTION");
}
