use aether_evidence::{external_acquisition_572::{Receipt, SCHEMA as RECEIPT_SCHEMA, GENESIS},
    external_succession_573::{self, Policy, SignedWitness, Witness, SCHEMA}, sha256_hex, PublicJwk};
use base64::{engine::general_purpose::URL_SAFE_NO_PAD, Engine as _};
use p256::ecdsa::{signature::Signer, Signature, SigningKey};
use std::{fs, path::PathBuf, sync::atomic::{AtomicUsize, Ordering}};
static NEXT: AtomicUsize = AtomicUsize::new(0);

struct Fixture { dir: PathBuf, journal: PathBuf, signed: SignedWitness, policy: Policy }
impl Drop for Fixture { fn drop(&mut self) { let _ = fs::remove_dir_all(&self.dir); } }
impl Fixture {
    fn assess(&self) -> external_succession_573::Verdict {
        external_succession_573::assess(&self.journal, &self.signed, &self.policy)
    }
}
fn signing() -> SigningKey { SigningKey::from_slice(&[81u8;32]).unwrap() }
fn record(n: u64, predecessor: &str) -> Receipt {
    let mut r = Receipt { schema: RECEIPT_SCHEMA.into(), sequence: n,
        predecessor_sha256: predecessor.into(),
        checkpoint_sha256: sha256_hex(format!("checkpoint-{n}").as_bytes()),
        challenge_nonce: format!("nonce-{n}"),
        artifact_sha256: sha256_hex(format!("artifact-{n}").as_bytes()),
        receipt_sha256: String::new() };
    let tuple=(&r.schema,r.sequence,&r.predecessor_sha256,&r.checkpoint_sha256,
        &r.challenge_nonce,&r.artifact_sha256);
    r.receipt_sha256 = sha256_hex(&serde_json::to_vec(&tuple).unwrap());
    r
}
fn fixture() -> Fixture {
    let dir=std::env::temp_dir().join(format!("aether573-{}-{}",std::process::id(),NEXT.fetch_add(1,Ordering::SeqCst)));
    fs::create_dir_all(&dir).unwrap();
    let journal=dir.join("receipts.jsonl");
    let first=record(1,GENESIS);
    let second=record(2,&first.receipt_sha256);
    let raw=format!("{}\n{}\n",serde_json::to_string(&first).unwrap(),serde_json::to_string(&second).unwrap());
    fs::write(&journal,raw).unwrap();
    let k=signing();
    let point=k.verifying_key().to_encoded_point(false);
    let bytes=point.as_bytes();
    let jwk=PublicJwk { kty:"EC".into(),crv:"P-256".into(),
        x:URL_SAFE_NO_PAD.encode(&bytes[1..33]),y:URL_SAFE_NO_PAD.encode(&bytes[33..65]) };
    let witness=Witness { schema:SCHEMA.into(),ledger_id:"aether-local-journal".into(),
        witnessed_sequence:1,witnessed_head_sha256:first.receipt_sha256,
        predecessor_witness_sha256:"a".repeat(64),challenge_nonce:"external-challenge-573".into(),
        custodian_id:"synthetic-external-holder".into() };
    let signature:Signature=k.sign(&serde_json::to_vec(&witness).unwrap());
    let signed=SignedWitness { witness: witness.clone(), signature_hex:hex::encode(signature.to_bytes()) };
    let policy=Policy { ledger_id:witness.ledger_id.clone(),expected_custodian_id:witness.custodian_id.clone(),
        pinned_custodian_key_sha256:sha256_hex(&serde_json::to_vec(&jwk).unwrap()),
        custodian_key:jwk,pinned_witness_sha256:external_succession_573::witness_hash(&witness).unwrap(),
        pinned_predecessor_witness_sha256:witness.predecessor_witness_sha256,
        consumed_challenge_nonces:vec![] };
    Fixture { dir,journal,signed,policy }
}
fn rejected(f:&Fixture, reason:&str) {
    let d=f.assess();
    assert!(!d.documentary_consistent);
    assert!(d.reasons.iter().any(|r|r==reason),"{:?}",d.reasons);
    assert_eq!(d.operational_authority,"HOLD");
    assert!(!d.independent_historical_custody && !d.physical_act_allowed && !d.may_recover);
}
#[test] fn matching_historical_prefix_with_successor_is_documentary_only() {
    let f=fixture();let d=f.assess();
    assert!(d.documentary_consistent,"{:?}",d.reasons);
    assert_eq!(d.local_sequence,Some(2));
    assert!(!d.independent_historical_custody);
    assert_eq!(d.operational_authority,"HOLD");
}
#[test] fn local_rollback_below_external_ordinal_is_detected() {
    let mut f=fixture();
    f.signed.witness.witnessed_sequence=3;
    rejected(&f,"JOURNAL_ROLLBACK_BELOW_WITNESSED_SEQUENCE");
}
#[test] fn conflicting_historical_head_detected() {
    let mut f=fixture(); f.signed.witness.witnessed_head_sha256="b".repeat(64);
    rejected(&f,"WITNESSED_PREFIX_DIVERGENCE");
}
#[test] fn missing_local_history_rejected() {
    let f=fixture();fs::remove_file(&f.journal).unwrap();
    rejected(&f,"JOURNAL_ROLLBACK_BELOW_WITNESSED_SEQUENCE");
}
#[test] fn torn_journal_rejected() {
    let f=fixture();use std::io::Write;
    let mut out=fs::OpenOptions::new().append(true).open(&f.journal).unwrap();
    out.write_all(b"torn").unwrap();
    rejected(&f,"LOCAL_JOURNAL_INVALID:TORN_RECEIPT_TAIL");
}
#[test] fn substituted_local_receipt_rejected() {
    let f=fixture();
    let raw=fs::read_to_string(&f.journal).unwrap().replace("nonce-1","nonce-X");
    fs::write(&f.journal,raw).unwrap();
    rejected(&f,"LOCAL_JOURNAL_INVALID:RECEIPT_CHAIN_CORRUPTION");
}
#[test] fn forged_witness_signature_rejected() {
    let mut f=fixture();f.signed.signature_hex="00".repeat(64);
    rejected(&f,"WITNESS_SIGNATURE_INVALID");
}
#[test] fn wrong_custodian_key_pin_rejected() {
    let mut f=fixture();f.policy.pinned_custodian_key_sha256="c".repeat(64);
    rejected(&f,"WITNESS_KEY_PIN_MISMATCH");
}
#[test] fn replaced_external_witness_pin_rejected() {
    let mut f=fixture();f.policy.pinned_witness_sha256="d".repeat(64);
    rejected(&f,"WITNESS_EXTERNAL_PIN_MISMATCH");
}
#[test] fn consumed_challenge_rejected() {
    let mut f=fixture();
    f.policy.consumed_challenge_nonces.push(f.signed.witness.challenge_nonce.clone());
    rejected(&f,"WITNESS_NONCE_REPLAY");
}
#[test] fn substituted_predecessor_rejected() {
    let mut f=fixture();f.signed.witness.predecessor_witness_sha256="b".repeat(64);
    rejected(&f,"WITNESS_PREDECESSOR_MISMATCH");
}
#[test] fn wrong_ledger_identity_rejected() {
    let mut f=fixture();f.signed.witness.ledger_id="different-ledger".into();
    rejected(&f,"WITNESS_LEDGER_ID_MISMATCH");
}
#[test] fn wrong_witness_schema_rejected() {
    let mut f=fixture();f.signed.witness.schema="old".into();
    rejected(&f,"WITNESS_SCHEMA_MISMATCH");
}
