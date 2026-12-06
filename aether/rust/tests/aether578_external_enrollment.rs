use aether_evidence::{
    external_acquisition_572::{Receipt, GENESIS, SCHEMA as RECEIPT_SCHEMA},
    external_enrollment_578::{self, Enrollment, EnrollmentPolicy, SignedEnrollment, SCHEMA},
    external_succession_573::{self, Policy as HistoricalPolicy, SignedWitness, Witness,
        SCHEMA as HISTORICAL_SCHEMA},
    sha256_hex, PublicJwk,
};
use base64::{engine::general_purpose::URL_SAFE_NO_PAD, Engine as _};
use p256::ecdsa::{signature::Signer, Signature, SigningKey};
use std::{fs, path::PathBuf, sync::atomic::{AtomicUsize, Ordering}};
static NEXT: AtomicUsize = AtomicUsize::new(0);
fn key(b: u8) -> SigningKey { SigningKey::from_slice(&[b; 32]).unwrap() }
fn jwk(k: &SigningKey) -> PublicJwk {
    let encoded = k.verifying_key().to_encoded_point(false);
    let bytes = encoded.as_bytes();
    PublicJwk { kty: "EC".into(), crv: "P-256".into(),
        x: URL_SAFE_NO_PAD.encode(&bytes[1..33]),
        y: URL_SAFE_NO_PAD.encode(&bytes[33..65]) }
}
fn sign_enrollment(e: &Enrollment) -> String {
    let signature: Signature = key(91).sign(&serde_json::to_vec(e).unwrap());
    hex::encode(signature.to_bytes())
}
struct Fixture {
    dir: PathBuf, journal: PathBuf, witness: SignedWitness,
    historical: HistoricalPolicy, enrollment: SignedEnrollment,
    policy: EnrollmentPolicy,
}
impl Drop for Fixture { fn drop(&mut self) { let _ = fs::remove_dir_all(&self.dir); } }
impl Fixture {
    fn assess(&self) -> external_enrollment_578::Verdict {
        external_enrollment_578::assess(
            &self.journal, &self.witness, &self.historical, &self.enrollment, &self.policy)
    }
    fn resign(&mut self) {
        self.enrollment.signature_hex = sign_enrollment(&self.enrollment.enrollment);
    }
    fn repin(&mut self) {
        self.policy.pinned_enrollment_sha256 =
            external_enrollment_578::enrollment_hash(&self.enrollment.enrollment).unwrap();
    }
}
fn fixture() -> Fixture {
    let dir = std::env::temp_dir().join(format!("aether578-{}-{}",
        std::process::id(), NEXT.fetch_add(1, Ordering::SeqCst)));
    fs::create_dir_all(&dir).unwrap();
    let journal = dir.join("ledger.jsonl");
    let mut receipt = Receipt {
        schema: RECEIPT_SCHEMA.into(), sequence: 1,
        predecessor_sha256: GENESIS.into(),
        checkpoint_sha256: sha256_hex(b"checkpoint"),
        challenge_nonce: "historical-578".into(),
        artifact_sha256: sha256_hex(b"archive"),
        receipt_sha256: String::new(),
    };
    receipt.receipt_sha256 = sha256_hex(&serde_json::to_vec(&(
        &receipt.schema, receipt.sequence, &receipt.predecessor_sha256,
        &receipt.checkpoint_sha256, &receipt.challenge_nonce, &receipt.artifact_sha256,
    )).unwrap());
    fs::write(&journal, format!("{}\n", serde_json::to_string(&receipt).unwrap())).unwrap();
    let historical_key = key(81);
    let historical_jwk = jwk(&historical_key);
    let witness = Witness {
        schema: HISTORICAL_SCHEMA.into(),
        ledger_id: "historical-ledger-578".into(), witnessed_sequence: 1,
        witnessed_head_sha256: receipt.receipt_sha256.clone(),
        predecessor_witness_sha256: "a".repeat(64),
        challenge_nonce: "historical-challenge".into(),
        custodian_id: "external-custodian-fixture".into(),
    };
    let historical_sig: Signature =
        historical_key.sign(&serde_json::to_vec(&witness).unwrap());
    let signed_witness = SignedWitness {
        witness: witness.clone(), signature_hex: hex::encode(historical_sig.to_bytes()),
    };
    let historical = HistoricalPolicy {
        ledger_id: witness.ledger_id.clone(),
        expected_custodian_id: witness.custodian_id.clone(),
        pinned_custodian_key_sha256:
            sha256_hex(&serde_json::to_vec(&historical_jwk).unwrap()),
        custodian_key: historical_jwk.clone(),
        pinned_witness_sha256: external_succession_573::witness_hash(&witness).unwrap(),
        pinned_predecessor_witness_sha256: witness.predecessor_witness_sha256.clone(),
        consumed_challenge_nonces: vec![],
    };
    let authority_jwk = jwk(&key(91));
    let enrollment = Enrollment {
        schema: SCHEMA.into(), enrollment_id: "fixture-578-001".into(),
        custodian_id: witness.custodian_id.clone(),
        custodian_control_root: "synthetic-other-root".into(),
        custodian_administrator_id: "synthetic-other-admin".into(),
        custodian_key_sha256:
            sha256_hex(&serde_json::to_vec(&historical_jwk).unwrap()),
        historical_witness_sha256:
            external_succession_573::witness_hash(&witness).unwrap(),
        prior_era_checkpoint_sha256: "b".repeat(64),
        challenge_nonce: "enrollment-challenge-578".into(),
    };
    let signed_enrollment = SignedEnrollment {
        signature_hex: sign_enrollment(&enrollment), enrollment: enrollment.clone(),
    };
    let policy = EnrollmentPolicy {
        enrollment_id: enrollment.enrollment_id.clone(),
        enrollment_authority_key: authority_jwk.clone(),
        pinned_enrollment_authority_key_sha256:
            sha256_hex(&serde_json::to_vec(&authority_jwk).unwrap()),
        pinned_enrollment_sha256:
            external_enrollment_578::enrollment_hash(&enrollment).unwrap(),
        pinned_prior_era_checkpoint_sha256:
            enrollment.prior_era_checkpoint_sha256.clone(),
        expected_challenge_nonce: enrollment.challenge_nonce.clone(),
        origin_control_root: "origin-control".into(),
        origin_administrator_id: "origin-administrator".into(),
        origin_signer_key_sha256: sha256_hex(b"origin-pubkey"),
        used_enrollment_nonces: vec![],
    };
    Fixture { dir, journal, witness: signed_witness, historical,
        enrollment: signed_enrollment, policy }
}
fn reject(f: &Fixture, reason: &str) {
    let v = f.assess();
    assert!(!v.documentary_consistent, "{:?}", v.reasons);
    assert!(v.reasons.iter().any(|x| x == reason), "{:?}", v.reasons);
    assert_eq!(v.operational_authority, "HOLD");
    assert!(!v.independently_authenticated_custody &&
        !v.external_historical_retention_proven &&
        !v.physical_act_allowed && !v.may_recover);
}
#[test] fn signed_consistent_fixture_remains_hold() {
    let f = fixture(); let v = f.assess();
    assert!(v.documentary_consistent, "{:?}", v.reasons);
    assert!(!v.independently_authenticated_custody);
    assert!(!v.external_historical_retention_proven);
    assert_eq!(v.operational_authority, "HOLD");
}
#[test] fn forged_enrollment_signature_refused() {
    let mut f = fixture(); f.enrollment.signature_hex = "00".repeat(64);
    reject(&f, "ENROLLMENT_SIGNATURE_INVALID");
}
#[test] fn substituted_enrollment_key_refused() {
    let mut f = fixture(); f.policy.pinned_enrollment_authority_key_sha256 = "c".repeat(64);
    reject(&f, "ENROLLMENT_AUTHORITY_KEY_PIN_OR_SEPARATION_FAILED");
}
#[test] fn rewritten_enrollment_pin_refused() {
    let mut f = fixture(); f.policy.pinned_enrollment_sha256 = "d".repeat(64);
    reject(&f, "ENROLLMENT_PIN_MISMATCH");
}
#[test] fn same_control_root_refused_even_with_valid_signature() {
    let mut f = fixture();
    f.enrollment.enrollment.custodian_control_root = f.policy.origin_control_root.clone();
    f.resign(); f.repin();
    reject(&f, "DECLARED_ENROLLMENT_CONTROL_COLLISION");
}
#[test] fn same_administrator_refused_even_with_valid_signature() {
    let mut f = fixture();
    f.enrollment.enrollment.custodian_administrator_id =
        f.policy.origin_administrator_id.clone();
    f.resign(); f.repin();
    reject(&f, "DECLARED_ENROLLMENT_CONTROL_COLLISION");
}
#[test] fn wrong_historical_witness_refused() {
    let mut f = fixture();
    f.enrollment.enrollment.historical_witness_sha256 = "e".repeat(64);
    f.resign(); f.repin();
    reject(&f, "ENROLLMENT_WITNESS_COMMITMENT_MISMATCH");
}
#[test] fn false_prior_era_pin_refused() {
    let mut f = fixture();
    f.enrollment.enrollment.prior_era_checkpoint_sha256 = "e".repeat(64);
    f.resign(); f.repin();
    reject(&f, "PRIOR_ERA_CHECKPOINT_MISMATCH");
}
#[test] fn consumed_enrollment_nonce_refused() {
    let mut f = fixture();
    f.policy.used_enrollment_nonces.push(
        f.enrollment.enrollment.challenge_nonce.clone());
    reject(&f, "ENROLLMENT_CHALLENGE_REPLAY_OR_MISMATCH");
}
#[test] fn reused_historical_witness_challenge_refused() {
    let mut f = fixture();
    f.enrollment.enrollment.challenge_nonce =
        f.witness.witness.challenge_nonce.clone();
    f.policy.expected_challenge_nonce =
        f.enrollment.enrollment.challenge_nonce.clone();
    f.resign(); f.repin();
    reject(&f, "ENROLLMENT_CHALLENGE_REPLAY_OR_MISMATCH");
}
#[test] fn rewritten_history_refused() {
    let f = fixture();
    let altered = fs::read_to_string(&f.journal).unwrap()
        .replace("historical-578", "rewritten--578");
    fs::write(&f.journal, altered).unwrap();
    reject(&f, "HISTORICAL_PREFIX:LOCAL_JOURNAL_INVALID:RECEIPT_CHAIN_CORRUPTION");
}
#[test] fn missing_history_refused() {
    let f = fixture(); fs::remove_file(&f.journal).unwrap();
    reject(&f, "HISTORICAL_PREFIX:JOURNAL_ROLLBACK_BELOW_WITNESSED_SEQUENCE");
}
#[test] fn substituted_custodian_key_refused() {
    let mut f = fixture();
    f.enrollment.enrollment.custodian_key_sha256 = "f".repeat(64);
    f.resign(); f.repin();
    reject(&f, "ENROLLED_CUSTODIAN_KEY_MISMATCH");
}
