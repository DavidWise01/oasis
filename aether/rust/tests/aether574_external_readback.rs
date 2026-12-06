use aether_evidence::{
    external_acquisition_572::{Receipt as PriorReceipt, GENESIS as PRIOR_GENESIS, SCHEMA as PRIOR_SCHEMA},
    external_readback_574::{acquire_and_consume, inspect_receipts},
    external_succession_573::{self, Policy, SignedWitness, Witness, SCHEMA},
    sha256_hex, PublicJwk,
};
use base64::{engine::general_purpose::URL_SAFE_NO_PAD, Engine as _};
use p256::ecdsa::{signature::Signer, Signature, SigningKey};
use std::{fs, path::PathBuf, sync::atomic::{AtomicUsize, Ordering}};
static NEXT: AtomicUsize = AtomicUsize::new(0);

struct Fixture {
    dir: PathBuf, journal: PathBuf, witness: PathBuf, consumed: PathBuf,
    pinned_file_sha256: String, policy: Policy,
}
impl Drop for Fixture { fn drop(&mut self) { let _ = fs::remove_dir_all(&self.dir); } }
impl Fixture {
    fn run(&self) -> aether_evidence::external_readback_574::Assessment {
        acquire_and_consume(&self.journal,&self.witness,&self.pinned_file_sha256,&self.policy,&self.consumed)
    }
}
fn key() -> SigningKey { SigningKey::from_slice(&[81u8;32]).unwrap() }
fn fixture() -> Fixture {
    let dir=std::env::temp_dir().join(format!(
        "aether574-{}-{}",std::process::id(),NEXT.fetch_add(1,Ordering::SeqCst)));
    fs::create_dir_all(&dir).unwrap();
    let journal=dir.join("receipts.jsonl");
    let witness=dir.join("witness.json");
    let consumed=dir.join("consumption.jsonl");
    let mut prior=PriorReceipt {
        schema:PRIOR_SCHEMA.into(),sequence:1,predecessor_sha256:PRIOR_GENESIS.into(),
        checkpoint_sha256:sha256_hex(b"checkpoint-1"),
        challenge_nonce:"nonce-1".into(),artifact_sha256:sha256_hex(b"artifact-1"),
        receipt_sha256:String::new(),
    };
    let tuple=(&prior.schema,prior.sequence,&prior.predecessor_sha256,
        &prior.checkpoint_sha256,&prior.challenge_nonce,&prior.artifact_sha256);
    prior.receipt_sha256=sha256_hex(&serde_json::to_vec(&tuple).unwrap());
    fs::write(&journal,format!("{}\n",serde_json::to_string(&prior).unwrap())).unwrap();
    let signing=key();
    let point=signing.verifying_key().to_encoded_point(false);
    let b=point.as_bytes();
    let jwk=PublicJwk { kty:"EC".into(),crv:"P-256".into(),
        x:URL_SAFE_NO_PAD.encode(&b[1..33]),
        y:URL_SAFE_NO_PAD.encode(&b[33..65]) };
    let record=Witness {
        schema:SCHEMA.into(),ledger_id:"journal-574".into(),witnessed_sequence:1,
        witnessed_head_sha256:prior.receipt_sha256,
        predecessor_witness_sha256:"a".repeat(64),challenge_nonce:"challenge-574".into(),
        custodian_id:"synthetic-holder".into(),
    };
    let sig:Signature=signing.sign(&serde_json::to_vec(&record).unwrap());
    let signed=SignedWitness { witness:record.clone(),signature_hex:hex::encode(sig.to_bytes()) };
    let signed_bytes=serde_json::to_vec(&signed).unwrap();
    fs::write(&witness,&signed_bytes).unwrap();
    let policy=Policy {
        ledger_id:record.ledger_id.clone(),expected_custodian_id:record.custodian_id.clone(),
        pinned_custodian_key_sha256:sha256_hex(&serde_json::to_vec(&jwk).unwrap()),
        custodian_key:jwk,
        pinned_witness_sha256:external_succession_573::witness_hash(&record).unwrap(),
        pinned_predecessor_witness_sha256:record.predecessor_witness_sha256,
        consumed_challenge_nonces:vec![],
    };
    Fixture {dir,journal,witness,consumed,pinned_file_sha256:sha256_hex(&signed_bytes),policy}
}
fn reject(f:&Fixture, reason:&str) {
    let d=f.run();
    assert!(!d.consumed && !d.documentary_consistent);
    assert!(d.reasons.iter().any(|s|s==reason),"{:?}",d.reasons);
    assert!(!d.independent_historical_custody && !d.physical_act_allowed && !d.may_recover);
    assert_eq!(d.operational_authority,"HOLD");
}
#[test] fn signed_readback_consumed_but_custody_holds() {
    let f=fixture();let d=f.run();
    assert!(d.consumed && d.documentary_consistent,"{:?}",d.reasons);
    assert!(!d.independent_historical_custody);
    assert_eq!(d.operational_authority,"HOLD");
    assert_eq!(inspect_receipts(&f.consumed).unwrap().0,1);
}
#[test] fn replay_across_invocations_rejected() {
    let f=fixture();assert!(f.run().consumed);
    reject(&f,"PERSISTENT_WITNESS_REPLAY");
    assert_eq!(inspect_receipts(&f.consumed).unwrap().0,1);
}
#[test] fn altered_witness_bytes_rejected() {
    let f=fixture();fs::write(&f.witness,b"substitution").unwrap();
    reject(&f,"WITNESS_FILE_BYTES_MISMATCH");
}
#[test] fn missing_witness_rejected() {
    let f=fixture();fs::remove_file(&f.witness).unwrap();
    reject(&f,"WITNESS_FILE_UNAVAILABLE");
}
#[test] fn malformed_witness_rejected_even_with_matching_hash() {
    let mut f=fixture();fs::write(&f.witness,b"{").unwrap();
    f.pinned_file_sha256=sha256_hex(b"{");
    reject(&f,"WITNESS_FILE_INVALID_JSON");
}
#[test] fn substituted_source_journal_rejected() {
    let f=fixture();fs::write(&f.journal,b"torn").unwrap();
    reject(&f,"LOCAL_JOURNAL_INVALID:TORN_RECEIPT_TAIL");
}
#[test] fn replaced_key_pin_rejected() {
    let mut f=fixture();f.policy.pinned_custodian_key_sha256="f".repeat(64);
    reject(&f,"WITNESS_KEY_PIN_MISMATCH");
}
#[test] fn previously_consumed_nonce_policy_rejected() {
    let mut f=fixture();f.policy.consumed_challenge_nonces.push("challenge-574".into());
    reject(&f,"WITNESS_NONCE_REPLAY");
}
#[test] fn torn_consumption_tail_rejected() {
    let f=fixture();assert!(f.run().consumed);
    use std::io::Write;
    let mut out=fs::OpenOptions::new().append(true).open(&f.consumed).unwrap();
    out.write_all(b"torn").unwrap();
    reject(&f,"CONSUMPTION_TORN_TAIL");
}
#[test] fn altered_consumption_record_rejected() {
    let f=fixture();assert!(f.run().consumed);
    let original=fs::read_to_string(&f.consumed).unwrap();
    fs::write(&f.consumed,original.replace("challenge-574","challenge-999")).unwrap();
    reject(&f,"CONSUMPTION_CHAIN_CORRUPT");
}
#[test] fn preexisting_lock_rejected() {
    let f=fixture();
    fs::write(f.consumed.with_extension("aether574.lock"),b"other-owner").unwrap();
    reject(&f,"CONSUMPTION_LOCK_UNAVAILABLE");
}
