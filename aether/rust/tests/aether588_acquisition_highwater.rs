use aether_evidence::{
    acquisition_consumption_587::{Receipt, GENESIS, SCHEMA as RECEIPT_SCHEMA},
    acquisition_highwater_588::{self, Highwater, Policy, SignedHighwater, SCHEMA},
    sha256_hex, PublicJwk,
};
use base64::{engine::general_purpose::URL_SAFE_NO_PAD, Engine as _};
use p256::ecdsa::{signature::Signer, Signature, SigningKey};
use std::{fs, path::PathBuf, sync::atomic::{AtomicUsize, Ordering}};
static NEXT: AtomicUsize = AtomicUsize::new(0);
fn signer() -> SigningKey { SigningKey::from_slice(&[108;32]).unwrap() }
fn jwk() -> PublicJwk {
    let key=signer();let point=key.verifying_key().to_encoded_point(false);
    let b=point.as_bytes();
    PublicJwk{kty:"EC".into(),crv:"P-256".into(),
        x:URL_SAFE_NO_PAD.encode(&b[1..33]),
        y:URL_SAFE_NO_PAD.encode(&b[33..65])}
}
fn receipt(n:u64,prev:&str)->Receipt {
    let mut r=Receipt{
        schema:RECEIPT_SCHEMA.into(),sequence:n,previous_sha256:prev.into(),
        acquisition_challenge:format!("acquisition-{n}"),
        acquisition_report_sha256:sha256_hex(format!("report-{n}").as_bytes()),
        acquired_highwater_sha256:sha256_hex(format!("highwater-{n}").as_bytes()),
        source_run_id:580+n,receipt_sha256:String::new(),
    };
    r.receipt_sha256=sha256_hex(&serde_json::to_vec(&(
        &r.schema,r.sequence,&r.previous_sha256,&r.acquisition_challenge,
        &r.acquisition_report_sha256,&r.acquired_highwater_sha256,r.source_run_id,
    )).unwrap());
    r
}
struct Fixture {dir:PathBuf,journal:PathBuf,signed:SignedHighwater,policy:Policy}
impl Drop for Fixture {fn drop(&mut self){let _=fs::remove_dir_all(&self.dir);}}
impl Fixture {
    fn assess(&self)->acquisition_highwater_588::Verdict {
        acquisition_highwater_588::assess(&self.journal,&self.signed,&self.policy)
    }
    fn resign(&mut self) {
        let sig:Signature=signer().sign(&serde_json::to_vec(&self.signed.record).unwrap());
        self.signed.signature_hex=hex::encode(sig.to_bytes());
    }
    fn repin(&mut self) {
        self.policy.pinned_highwater_sha256=
            acquisition_highwater_588::highwater_hash(&self.signed.record).unwrap();
    }
}
fn fixture()->Fixture {
    let dir=std::env::temp_dir().join(format!("aether588-{}-{}",
        std::process::id(),NEXT.fetch_add(1,Ordering::SeqCst)));
    fs::create_dir_all(&dir).unwrap();
    let journal=dir.join("acquisition-consumption.jsonl");
    let first=receipt(1,GENESIS);
    let second=receipt(2,&first.receipt_sha256);
    fs::write(&journal,format!("{}\n{}\n",
        serde_json::to_string(&first).unwrap(),
        serde_json::to_string(&second).unwrap())).unwrap();
    let record=Highwater{
        schema:SCHEMA.into(),ledger_id:"acquisition-588".into(),
        sequence:1,receipt_sha256:first.receipt_sha256,
        predecessor_highwater_sha256:"a".repeat(64),
        acquisition_challenge:first.acquisition_challenge,
        witness_nonce:"witness-nonce-588".into(),
        witness_id:"synthetic-retainer-588".into(),
        witness_control_root:"synthetic-separate-root".into(),
    };
    let sig:Signature=signer().sign(&serde_json::to_vec(&record).unwrap());
    let signed=SignedHighwater{record:record.clone(),
        signature_hex:hex::encode(sig.to_bytes())};
    let public=jwk();
    let policy=Policy{
        expected_ledger_id:record.ledger_id.clone(),
        expected_witness_id:record.witness_id.clone(),
        expected_witness_control_root:record.witness_control_root.clone(),
        origin_control_root:"synthetic-origin".into(),
        expected_witness_nonce:record.witness_nonce.clone(),
        previously_consumed_witness_nonces:vec![],
        pinned_witness_key_sha256:sha256_hex(&serde_json::to_vec(&public).unwrap()),
        pinned_witness_key:public,
        pinned_highwater_sha256:acquisition_highwater_588::highwater_hash(&record).unwrap(),
        pinned_predecessor_highwater_sha256:record.predecessor_highwater_sha256,
    };
    Fixture{dir,journal,signed,policy}
}
fn refuse(f:&Fixture,reason:&str) {
    let v=f.assess();
    assert!(!v.documentary_consistent,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|r|r==reason),"{:?}",v.reasons);
    assert!(!v.independently_retained_highwater&&!v.independent_historical_custody);
    assert_eq!(v.operational_authority,"HOLD");
    assert!(!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn exact_historical_prefix_with_successor_remains_hold() {
    let f=fixture();let v=f.assess();
    assert!(v.documentary_consistent,"{:?}",v.reasons);
    assert_eq!(v.local_sequence,Some(2));
    assert_eq!(v.witnessed_sequence,1);
    assert!(!v.independently_retained_highwater&&!v.independent_historical_custody);
    assert_eq!(v.operational_authority,"HOLD");
}
#[test]fn forged_signature_rejected(){
    let mut f=fixture();f.signed.signature_hex="00".repeat(64);
    refuse(&f,"HIGHWATER_SIGNATURE_INVALID");
}
#[test]fn substituted_key_pin_rejected(){
    let mut f=fixture();f.policy.pinned_witness_key_sha256="f".repeat(64);
    refuse(&f,"HIGHWATER_KEY_PIN_MISMATCH");
}
#[test]fn substituted_document_pin_rejected(){
    let mut f=fixture();f.policy.pinned_highwater_sha256="e".repeat(64);
    refuse(&f,"HIGHWATER_DOCUMENT_PIN_MISMATCH");
}
#[test]fn rollback_below_historical_ordinal_rejected(){
    let mut f=fixture();f.signed.record.sequence=3;
    f.resign();f.repin();
    refuse(&f,"ACQUISITION_ROLLBACK_BELOW_HIGHWATER");
}
#[test]fn missing_historical_journal_rejected(){
    let f=fixture();fs::remove_file(&f.journal).unwrap();
    refuse(&f,"ACQUISITION_ROLLBACK_BELOW_HIGHWATER");
}
#[test]fn changed_historical_prefix_rejected_even_when_signed(){
    let mut f=fixture();f.signed.record.receipt_sha256="c".repeat(64);
    f.resign();f.repin();
    refuse(&f,"HISTORICAL_ACQUISITION_PREFIX_DIVERGENCE");
}
#[test]fn changed_acquisition_challenge_rejected_even_when_signed(){
    let mut f=fixture();f.signed.record.acquisition_challenge="substituted".into();
    f.resign();f.repin();
    refuse(&f,"HISTORICAL_ACQUISITION_CHALLENGE_DIVERGENCE");
}
#[test]fn consumed_witness_nonce_rejected(){
    let mut f=fixture();
    f.policy.previously_consumed_witness_nonces.push(f.signed.record.witness_nonce.clone());
    refuse(&f,"HIGHWATER_WITNESS_NONCE_REPLAY");
}
#[test]fn identical_acquisition_and_witness_nonce_rejected(){
    let mut f=fixture();
    f.signed.record.witness_nonce=f.signed.record.acquisition_challenge.clone();
    f.policy.expected_witness_nonce=f.signed.record.witness_nonce.clone();
    f.resign();f.repin();
    refuse(&f,"HIGHWATER_WITNESS_NONCE_REPLAY");
}
#[test]fn control_root_collision_rejected(){
    let mut f=fixture();
    f.policy.origin_control_root=f.signed.record.witness_control_root.clone();
    refuse(&f,"DECLARED_HIGHWATER_CONTROL_COLLISION");
}
#[test]fn predecessor_highwater_replacement_rejected(){
    let mut f=fixture();
    f.signed.record.predecessor_highwater_sha256="b".repeat(64);
    f.resign();f.repin();
    refuse(&f,"HIGHWATER_PREDECESSOR_MISMATCH");
}
#[test]fn torn_tail_rejected(){
    let f=fixture();
    use std::io::Write;
    let mut file=fs::OpenOptions::new().append(true).open(&f.journal).unwrap();
    file.write_all(b"torn").unwrap();
    refuse(&f,"LOCAL_ACQUISITION_INVALID:CONSUMPTION_TORN_TAIL");
}
#[test]fn corrupted_consumption_chain_rejected(){
    let f=fixture();
    let damaged=fs::read_to_string(&f.journal).unwrap()
        .replace("acquisition-1","acquisition-Z");
    fs::write(&f.journal,damaged).unwrap();
    refuse(&f,"LOCAL_ACQUISITION_INVALID:CONSUMPTION_CHAIN_CORRUPTION");
}
#[test]fn zero_ordinal_rejected(){
    let mut f=fixture();f.signed.record.sequence=0;
    f.resign();f.repin();
    refuse(&f,"HIGHWATER_SEQUENCE_OR_RECEIPT_INVALID");
}
#[test]fn wrong_witness_identity_rejected(){
    let mut f=fixture();f.signed.record.witness_id="other".into();
    f.resign();f.repin();
    refuse(&f,"HIGHWATER_WITNESS_ID_MISMATCH");
}
