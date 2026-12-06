use aether_evidence::{
    external_acquisition_572::{acquire, inspect, InputFiles},
    external_checkpoint_571::{Checkpoint, Expectation, SignedCheckpoint, SCHEMA},
    sha256_hex, PublicJwk,
};
use base64::{engine::general_purpose::URL_SAFE_NO_PAD, Engine as _};
use p256::ecdsa::{signature::Signer, Signature, SigningKey};
use std::{fs, path::PathBuf, sync::atomic::{AtomicUsize, Ordering}};

static NEXT: AtomicUsize = AtomicUsize::new(0);
struct Fixture {
    dir: PathBuf, checkpoint: PathBuf, archive: PathBuf,
    report: PathBuf, manifest: PathBuf, ledger: PathBuf,
    expected: Expectation,
}
impl Drop for Fixture {
    fn drop(&mut self) { let _ = fs::remove_dir_all(&self.dir); }
}
impl Fixture {
    fn inputs(&self) -> InputFiles<'_> {
        InputFiles { signed_checkpoint: &self.checkpoint, archive: &self.archive,
            report: &self.report, manifest: &self.manifest }
    }
    fn acquire(&self) -> aether_evidence::external_acquisition_572::Outcome {
        acquire(&self.inputs(), &self.expected, &self.ledger)
    }
    fn change_checkpoint<F: FnOnce(&mut SignedCheckpoint)>(&self, f: F) {
        let mut s: SignedCheckpoint =
            serde_json::from_slice(&fs::read(&self.checkpoint).unwrap()).unwrap();
        f(&mut s);
        fs::write(&self.checkpoint, serde_json::to_vec(&s).unwrap()).unwrap();
    }
}
fn signing() -> SigningKey { SigningKey::from_slice(&[71u8; 32]).unwrap() }
fn fixture() -> Fixture {
    let dir = std::env::temp_dir().join(format!(
        "aether572-{}-{}", std::process::id(), NEXT.fetch_add(1, Ordering::SeqCst)
    ));
    fs::create_dir_all(&dir).unwrap();
    let archive = dir.join("qualification.zip");
    let report = dir.join("aether218-gate.json");
    let manifest = dir.join("aether219-manifest.json");
    let checkpoint = dir.join("signed-checkpoint.json");
    let ledger = dir.join("acquired.jsonl");
    fs::write(&archive, b"synthetic archive").unwrap();
    fs::write(&report, b"synthetic report").unwrap();
    fs::write(&manifest, b"synthetic manifest").unwrap();
    let key = signing();
    let pubpoint = key.verifying_key().to_encoded_point(false);
    let point = pubpoint.as_bytes();
    let jwk = PublicJwk {
        kty: "EC".into(), crv: "P-256".into(),
        x: URL_SAFE_NO_PAD.encode(&point[1..33]),
        y: URL_SAFE_NO_PAD.encode(&point[33..65]),
    };
    let record = Checkpoint {
        schema: SCHEMA.into(), run_id: 47594435815,
        source_commit: "cbb24ed882347c00e9c46c62043993cb6ee6fedb".into(),
        artifact_sha256: sha256_hex(&fs::read(&archive).unwrap()),
        report_sha256: sha256_hex(&fs::read(&report).unwrap()),
        manifest_sha256: sha256_hex(&fs::read(&manifest).unwrap()),
        prior_checkpoint_sha256: "a".repeat(64),
        challenge_nonce: "synthetic-nonce-572".into(),
        custodian_id: "synthetic-custodian".into(),
    };
    let signature: Signature = key.sign(&serde_json::to_vec(&record).unwrap());
    let packet = SignedCheckpoint {
        record: record.clone(), signature_hex: hex::encode(signature.to_bytes())
    };
    fs::write(&checkpoint, serde_json::to_vec(&packet).unwrap()).unwrap();
    let expected = Expectation {
        run_id: record.run_id, source_commit: record.source_commit,
        artifact_sha256: record.artifact_sha256,
        report_sha256: record.report_sha256, manifest_sha256: record.manifest_sha256,
        prior_checkpoint_sha256: record.prior_checkpoint_sha256,
        expected_custodian_id: record.custodian_id,
        pinned_custodian_key_sha256: sha256_hex(&serde_json::to_vec(&jwk).unwrap()),
        custodian_key: jwk, seen_challenge_nonces: Vec::new()
    };
    Fixture { dir, checkpoint, archive, report, manifest, ledger, expected }
}
fn must_reject(d: aether_evidence::external_acquisition_572::Outcome, reason: &str) {
    assert!(!d.appended);
    assert!(!d.documentary_consistent);
    assert!(d.reasons.iter().any(|s| s == reason), "{:?}", d.reasons);
    assert!(!d.independent_custody && !d.physical_act_allowed && !d.may_recover);
    assert_eq!(d.operational_authority, "HOLD");
}
#[test] fn exact_synthetic_bytes_append_once_and_hold() {
    let f = fixture();
    let result = f.acquire();
    assert!(result.appended && result.documentary_consistent, "{:?}", result.reasons);
    assert!(!result.independent_custody && !result.physical_act_allowed);
    assert_eq!(result.operational_authority, "HOLD");
    let (count, head, _, _) = inspect(&f.ledger).unwrap();
    assert_eq!(count, 1);
    assert_eq!(Some(head), result.receipt_sha256);
}
#[test] fn same_checkpoint_replayed_across_calls_rejected() {
    let f = fixture(); assert!(f.acquire().appended);
    must_reject(f.acquire(), "PERSISTENT_CHALLENGE_OR_CHECKPOINT_REPLAY");
    assert_eq!(inspect(&f.ledger).unwrap().0, 1);
}
#[test] fn changed_archive_refused_without_receipt() {
    let f = fixture(); fs::write(&f.archive, b"substitution").unwrap();
    must_reject(f.acquire(), "ARTIFACT_BYTES_MISMATCH");
    assert!(!f.ledger.exists());
}
#[test] fn changed_report_refused() {
    let f = fixture(); fs::write(&f.report, b"substitution").unwrap();
    must_reject(f.acquire(), "REPORT_BYTES_MISMATCH");
}
#[test] fn changed_manifest_refused() {
    let f = fixture(); fs::write(&f.manifest, b"substitution").unwrap();
    must_reject(f.acquire(), "MANIFEST_BYTES_MISMATCH");
}
#[test] fn signed_checkpoint_forgery_refused() {
    let f = fixture(); f.change_checkpoint(|s| s.signature_hex = "00".repeat(64));
    must_reject(f.acquire(), "CHECKPOINT_SIGNATURE_INVALID");
}
#[test] fn substituted_history_refused() {
    let f = fixture(); f.change_checkpoint(|s| s.record.prior_checkpoint_sha256 = "b".repeat(64));
    must_reject(f.acquire(), "PRIOR_CHECKPOINT_MISMATCH");
}
#[test] fn stale_nonce_refused() {
    let mut f = fixture();
    f.expected.seen_challenge_nonces.push("synthetic-nonce-572".into());
    must_reject(f.acquire(), "CHALLENGE_REPLAY_OR_ABSENT");
}
#[test] fn altered_pinned_key_refused() {
    let mut f = fixture(); f.expected.pinned_custodian_key_sha256 = "b".repeat(64);
    must_reject(f.acquire(), "CUSTODIAN_KEY_PIN_MISMATCH");
}
#[test] fn torn_journal_refused_across_sessions() {
    let f = fixture(); assert!(f.acquire().appended);
    use std::io::Write;
    let mut out = fs::OpenOptions::new().append(true).open(&f.ledger).unwrap();
    out.write_all(b"torn").unwrap();
    must_reject(f.acquire(), "TORN_RECEIPT_TAIL");
}
#[test] fn tampered_receipt_chain_refused() {
    let f = fixture(); assert!(f.acquire().appended);
    let mut text = fs::read_to_string(&f.ledger).unwrap();
    text = text.replace("synthetic-nonce-572", "substituted-nonce-572");
    fs::write(&f.ledger, text).unwrap();
    must_reject(f.acquire(), "RECEIPT_CHAIN_CORRUPTION");
}
#[test] fn existing_lock_fails_closed() {
    let f = fixture();
    fs::write(f.ledger.with_extension("aether572.lock"), b"other writer").unwrap();
    must_reject(f.acquire(), "LEDGER_LOCK_UNAVAILABLE");
    assert!(!f.ledger.exists());
}
#[test] fn missing_checkpoint_does_not_create_journal() {
    let f = fixture(); fs::remove_file(&f.checkpoint).unwrap();
    must_reject(f.acquire(), "ACQUISITION_BYTES_UNAVAILABLE");
    assert!(!f.ledger.exists());
}
#[test] fn malformed_checkpoint_rejected() {
    let f = fixture(); fs::write(&f.checkpoint, b"{").unwrap();
    must_reject(f.acquire(), "INVALID_SIGNED_CHECKPOINT");
}
