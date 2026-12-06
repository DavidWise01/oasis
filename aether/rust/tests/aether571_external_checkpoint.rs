use aether_evidence::{external_checkpoint_571::*, sha256_hex, PublicJwk};
use base64::{engine::general_purpose::URL_SAFE_NO_PAD, Engine as _};
use p256::ecdsa::{signature::Signer, Signature, SigningKey};

fn key() -> SigningKey { SigningKey::from_slice(&[71u8; 32]).unwrap() }
fn jwk() -> PublicJwk {
    let point = key().verifying_key().to_encoded_point(false);
    let b = point.as_bytes();
    PublicJwk { kty: "EC".into(), crv: "P-256".into(),
        x: URL_SAFE_NO_PAD.encode(&b[1..33]), y: URL_SAFE_NO_PAD.encode(&b[33..65]) }
}
fn fixture() -> (SignedCheckpoint, Expectation, Vec<u8>, Vec<u8>, Vec<u8>) {
    let archive = b"qualification archive bytes".to_vec();
    let report = b"{\"native_qualification_passed\":true}".to_vec();
    let manifest = b"{\"bound\":\"AETHER-219\"}".to_vec();
    let source = "cbb24ed882347c00e9c46c62043993cb6ee6fedb";
    let c = Checkpoint {
        schema: SCHEMA.into(), run_id: 47594435815, source_commit: source.into(),
        artifact_sha256: sha256_hex(&archive), report_sha256: sha256_hex(&report),
        manifest_sha256: sha256_hex(&manifest), prior_checkpoint_sha256: "a".repeat(64),
        challenge_nonce: "challenge-571".into(), custodian_id: "synthetic-holder".into(),
    };
    let s: Signature = key().sign(&serde_json::to_vec(&c).unwrap());
    let signed = SignedCheckpoint { record: c.clone(), signature_hex: hex::encode(s.to_bytes()) };
    let pubkey = jwk();
    let expectation = Expectation {
        run_id: c.run_id, source_commit: c.source_commit.clone(),
        artifact_sha256: c.artifact_sha256.clone(), report_sha256: c.report_sha256.clone(),
        manifest_sha256: c.manifest_sha256.clone(),
        prior_checkpoint_sha256: c.prior_checkpoint_sha256.clone(),
        expected_custodian_id: c.custodian_id.clone(),
        pinned_custodian_key_sha256: sha256_hex(&serde_json::to_vec(&pubkey).unwrap()),
        custodian_key: pubkey, seen_challenge_nonces: vec![],
    };
    (signed, expectation, archive, report, manifest)
}
fn decision(s: &SignedCheckpoint, e: &Expectation, a: &[u8], r: &[u8], m: &[u8]) -> Assessment {
    assess(s, e, a, r, m)
}
#[test] fn signed_synthetic_match_never_promotes_custody() {
    let (s,e,a,r,m) = fixture(); let d = decision(&s,&e,&a,&r,&m);
    assert!(d.documentary_consistent, "{:?}", d.reasons);
    assert!(!d.independently_authenticated_custody);
    assert_eq!(d.operational_authority, "HOLD");
    assert!(!d.physical_act_allowed && !d.may_recover);
}
#[test] fn substituted_archive_rejected() {
    let (s,e,_,r,m) = fixture();
    assert!(decision(&s,&e,b"substituted",&r,&m).reasons.contains(&"ARTIFACT_BYTES_MISMATCH".into()));
}
#[test] fn substituted_report_rejected() {
    let (s,e,a,_,m) = fixture();
    assert!(decision(&s,&e,&a,b"bad",&m).reasons.contains(&"REPORT_BYTES_MISMATCH".into()));
}
#[test] fn substituted_manifest_rejected() {
    let (s,e,a,r,_) = fixture();
    assert!(decision(&s,&e,&a,&r,b"bad").reasons.contains(&"MANIFEST_BYTES_MISMATCH".into()));
}
#[test] fn wrong_run_rejected() {
    let (mut s,e,a,r,m) = fixture(); s.record.run_id += 1;
    assert!(decision(&s,&e,&a,&r,&m).reasons.contains(&"RUN_ID_MISMATCH".into()));
}
#[test] fn wrong_commit_rejected() {
    let (mut s,e,a,r,m) = fixture(); s.record.source_commit = "b".repeat(40);
    assert!(decision(&s,&e,&a,&r,&m).reasons.contains(&"SOURCE_COMMIT_MISMATCH".into()));
}
#[test] fn malformed_prior_rejected() {
    let (s,mut e,a,r,m) = fixture(); e.prior_checkpoint_sha256 = "not-a-hash".into();
    assert!(decision(&s,&e,&a,&r,&m).reasons.contains(&"PRIOR_CHECKPOINT_MISMATCH".into()));
}
#[test] fn challenge_replay_rejected() {
    let (s,mut e,a,r,m) = fixture(); e.seen_challenge_nonces.push(s.record.challenge_nonce.clone());
    assert!(decision(&s,&e,&a,&r,&m).reasons.contains(&"CHALLENGE_REPLAY_OR_ABSENT".into()));
}
#[test] fn substituted_key_rejected() {
    let (s,mut e,a,r,m) = fixture(); e.pinned_custodian_key_sha256 = "c".repeat(64);
    assert!(decision(&s,&e,&a,&r,&m).reasons.contains(&"CUSTODIAN_KEY_PIN_MISMATCH".into()));
}
#[test] fn forged_signature_rejected() {
    let (mut s,e,a,r,m) = fixture(); s.signature_hex = "00".repeat(64);
    assert!(decision(&s,&e,&a,&r,&m).reasons.contains(&"CHECKPOINT_SIGNATURE_INVALID".into()));
}
#[test] fn absent_bytes_are_not_documentary_pass() {
    let (s,e,_,_,_) = fixture(); let d=decision(&s,&e,&[],&[],&[]);
    assert!(!d.documentary_consistent); assert_eq!(d.operational_authority,"HOLD");
}
