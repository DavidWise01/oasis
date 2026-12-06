use aether_evidence::{
    independent_readback_575::Assessment as Prior,
    transport_reconciliation_576::{self, SignedTranscript, SourcePin, Transcript, Expected, SCHEMA},
    sha256_hex, PublicJwk,
};
use base64::{engine::general_purpose::URL_SAFE_NO_PAD, Engine as _};
use p256::ecdsa::{signature::Signer, Signature, SigningKey};

fn key(seed: u8) -> SigningKey { SigningKey::from_slice(&[seed; 32]).unwrap() }
fn jwk(k: &SigningKey) -> PublicJwk {
    let point = k.verifying_key().to_encoded_point(false);
    let b = point.as_bytes();
    PublicJwk { kty: "EC".into(), crv: "P-256".into(),
        x: URL_SAFE_NO_PAD.encode(&b[1..33]),
        y: URL_SAFE_NO_PAD.encode(&b[33..65]) }
}
fn resign(t: &Transcript, seed: u8) -> SignedTranscript {
    let sig: Signature = key(seed).sign(&serde_json::to_vec(t).unwrap());
    SignedTranscript { transcript: t.clone(), signature_hex: hex::encode(sig.to_bytes()) }
}
struct Fixture {
    prior: Prior, a: SignedTranscript, b: SignedTranscript,
    pa: SourcePin, pb: SourcePin, response_a: Vec<u8>,
    response_b: Vec<u8>, expected: Expected,
}
impl Fixture {
    fn check(&self) -> transport_reconciliation_576::Assessment {
        transport_reconciliation_576::assess(&self.prior,&self.a,&self.b,
            &self.pa,&self.pb,&self.response_a,&self.response_b,&self.expected)
    }
}
fn fixture() -> Fixture {
    let data = b"synthetic transport witness bytes".to_vec();
    let expected = Expected {
        run_id: 47594435815,
        source_commit: "cbb24ed882347c00e9c46c62043993cb6ee6fedb".into(),
        historical_witness_sha256: sha256_hex(b"historical-witness"),
        response_sha256: sha256_hex(&data),
    };
    let mk = |seed:u8,source:&str,endpoint:&str,nonce:&str| {
        let signing = key(seed); let public = jwk(&signing);
        let transcript = Transcript {
            schema: SCHEMA.into(), endpoint: endpoint.into(),
            run_id: expected.run_id, source_commit: expected.source_commit.clone(),
            challenge_nonce: nonce.into(), response_sha256: expected.response_sha256.clone(),
            witness_sha256: expected.historical_witness_sha256.clone(),
            source_id: source.into(), control_root: format!("{source}-root"),
            operator_id: format!("{source}-operator"), administrator_id: format!("{source}-admin"),
        };
        let pin = SourcePin { endpoint: endpoint.into(), source_id: source.into(),
            key_sha256: sha256_hex(&serde_json::to_vec(&public).unwrap()),
            key: public, challenge_nonce: nonce.into() };
        (resign(&transcript,seed),pin)
    };
    let (a,pa) = mk(82,"source-A","https://example.org/records/witness","nonce-A");
    let (b,pb) = mk(83,"source-B","https://example.net/records/witness","nonce-B");
    Fixture {
        prior: Prior {documentary_consistent:true,reasons:vec![],
            independently_authenticated_custody:false,operational_authority:"HOLD".into(),
            physical_act_allowed:false,may_recover:false},
        a,b,pa,pb,response_a:data.clone(),response_b:data,expected,
    }
}
fn reject(f:&Fixture,reason:&str){
    let v=f.check();assert!(!v.documentary_consistent,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|r|r==reason),"{:?}",v.reasons);
    assert!(!v.transport_authenticated_externally && !v.historical_custody_independent);
    assert_eq!(v.operational_authority,"HOLD");
    assert!(!v.physical_act_allowed && !v.may_recover);
}
#[test] fn matching_signatures_and_bytes_never_prove_external_custody(){
    let f=fixture();let v=f.check();assert!(v.documentary_consistent,"{:?}",v.reasons);
    assert!(!v.transport_authenticated_externally && !v.historical_custody_independent);
    assert_eq!(v.operational_authority,"HOLD");
}
#[test] fn prior_failed_gate_refused(){
    let mut f=fixture();f.prior.documentary_consistent=false;
    reject(&f,"PRIOR_DOCUMENTARY_GATE_NOT_PASSED");
}
#[test] fn source_response_divergence_refused(){
    let mut f=fixture();f.response_b=b"changed bytes".to_vec();
    reject(&f,"TRANSPORT_RESPONSE_DIVERGENCE");
}
#[test] fn both_responses_replaced_refused(){
    let mut f=fixture();f.response_a=b"changed".to_vec();f.response_b=f.response_a.clone();
    reject(&f,"TRANSPORT_RESPONSE_PIN_MISMATCH");
}
#[test] fn forged_source_signature_refused(){
    let mut f=fixture();f.a.signature_hex="00".repeat(64);
    reject(&f,"TRANSCRIPT_SIGNATURE_OR_KEY_INVALID");
}
#[test] fn substituted_key_pin_refused(){
    let mut f=fixture();f.pa.key_sha256="f".repeat(64);
    reject(&f,"TRANSCRIPT_SIGNATURE_OR_KEY_INVALID");
}
#[test] fn reused_nonce_refused(){
    let mut f=fixture();
    f.pb.challenge_nonce="nonce-A".into();
    f.b.transcript.challenge_nonce="nonce-A".into();
    f.b=resign(&f.b.transcript,83);
    reject(&f,"DECLARED_TRANSPORT_CONTROL_COLLISION");
}
#[test] fn shared_control_root_refused(){
    let mut f=fixture();f.b.transcript.control_root="source-A-root".into();
    reject(&f,"DECLARED_TRANSPORT_CONTROL_COLLISION");
}
#[test] fn insecure_http_endpoint_refused(){
    let mut f=fixture();f.a.transcript.endpoint="http://example.org/witness".into();
    reject(&f,"TRANSCRIPT_ENDPOINT_OR_CHALLENGE_MISMATCH");
}
#[test] fn wrong_run_refused(){
    let mut f=fixture();f.a.transcript.run_id+=1;
    reject(&f,"TRANSCRIPT_RUN_OR_COMMIT_MISMATCH");
}
#[test] fn wrong_historical_witness_refused(){
    let mut f=fixture();f.b.transcript.witness_sha256="0".repeat(64);
    reject(&f,"TRANSCRIPT_BYTE_OR_WITNESS_MISMATCH");
}
#[test] fn malformed_expected_source_commit_refused(){
    let mut f=fixture();f.expected.source_commit="bad".into();
    reject(&f,"EXPECTED_IDENTITY_OR_DIGEST_INVALID");
}
