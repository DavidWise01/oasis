// Synthetic AETHER-604 documentary fixture. No independent custody or ACT release.
use aether_evidence::{
    frozen_witness_readback_604::{self as gate,Enrollment,SignedEnrollment},
    witness_highwater_603::{self as h603,Highwater,SignedHighwater},
    witness_consumption_602::{Receipt,GENESIS,SCHEMA as RECEIPT_SCHEMA},
    sha256_hex,PublicJwk,
};
use base64::{engine::general_purpose::URL_SAFE_NO_PAD,Engine as _};
use p256::ecdsa::{signature::Signer,Signature,SigningKey};
use std::{fs,path::PathBuf,sync::atomic::{AtomicUsize,Ordering}};
static NEXT:AtomicUsize=AtomicUsize::new(0);
fn key(n:u8)->SigningKey{SigningKey::from_slice(&[n;32]).unwrap()}
fn jwk(n:u8)->PublicJwk{
    let sk=key(n);let p=sk.verifying_key().to_encoded_point(false);
    let b=p.as_bytes();PublicJwk{kty:"EC".into(),crv:"P-256".into(),
        x:URL_SAFE_NO_PAD.encode(&b[1..33]),y:URL_SAFE_NO_PAD.encode(&b[33..65])}
}
fn sign<T:serde::Serialize>(n:u8,record:&T)->String{
    let s:Signature=key(n).sign(&serde_json::to_vec(record).unwrap());
    hex::encode(s.to_bytes())
}
fn receipt()->Receipt{
    let mut r=Receipt{schema:RECEIPT_SCHEMA.into(),sequence:1,
        previous_sha256:GENESIS.into(),challenge_nonce:"consume-1".into(),
        witness_id:"witness-1".into(),witness_epoch:1,
        signed_enrollment_sha256:sha256_hex(b"signed"),
        enrollment_record_sha256:sha256_hex(b"enroll"),
        frozen_highwater_sha256:sha256_hex(b"frozen"),
        predecessor_enrollment_sha256:sha256_hex(b"previous"),
        receipt_sha256:String::new()};
    r.receipt_sha256=sha256_hex(&serde_json::to_vec(&(
        &r.schema,r.sequence,&r.previous_sha256,&r.challenge_nonce,
        &r.witness_id,r.witness_epoch,&r.signed_enrollment_sha256,
        &r.enrollment_record_sha256,&r.frozen_highwater_sha256,
        &r.predecessor_enrollment_sha256)).unwrap());r
}
struct Fixture{
    dir:PathBuf,journal:PathBuf,ca:PathBuf,cb:PathBuf,ea:PathBuf,eb:PathBuf,
    hp:h603::Policy,ep:gate::Policy,checkpoint:SignedHighwater,
    enrollment:SignedEnrollment,
}
impl Drop for Fixture{fn drop(&mut self){let _=fs::remove_dir_all(&self.dir);}}
impl Fixture{
    fn write_checkpoint(&self){
        let b=serde_json::to_vec(&self.checkpoint).unwrap();
        fs::write(&self.ca,&b).unwrap();fs::write(&self.cb,&b).unwrap();
    }
    fn write_enrollment(&self){
        let b=serde_json::to_vec(&self.enrollment).unwrap();
        fs::write(&self.ea,&b).unwrap();fs::write(&self.eb,&b).unwrap();
    }
    fn assess(&self)->gate::Verdict{
        gate::assess(&self.journal,&self.ca,&self.cb,&self.ea,&self.eb,&self.hp,&self.ep)
    }
    fn repin_enrollment(&mut self){
        self.ep.pinned_enrollment_sha256=gate::enrollment_hash(&self.enrollment.record).unwrap();
        self.enrollment.signature_hex=sign(104,&self.enrollment.record);
        self.write_enrollment();
    }
}
fn fixture()->Fixture{
    let dir=std::env::temp_dir().join(format!("aether604-{}-{}",
        std::process::id(),NEXT.fetch_add(1,Ordering::SeqCst)));
    fs::create_dir_all(&dir).unwrap();
    let journal=dir.join("journal");let ca=dir.join("ca");let cb=dir.join("cb");
    let ea=dir.join("ea");let eb=dir.join("eb");
    let r=receipt();fs::write(&journal,format!("{}\n",serde_json::to_string(&r).unwrap())).unwrap();
    let record=Highwater{
        schema:h603::SCHEMA.into(),ledger_id:"ledger".into(),sequence:1,
        receipt_sha256:r.receipt_sha256,challenge_nonce:r.challenge_nonce,
        witness_id:r.witness_id,witness_epoch:r.witness_epoch,
        signed_enrollment_sha256:r.signed_enrollment_sha256,
        enrollment_record_sha256:r.enrollment_record_sha256,
        frozen_highwater_sha256:r.frozen_highwater_sha256,
        predecessor_enrollment_sha256:r.predecessor_enrollment_sha256,
        predecessor_highwater_sha256:"a".repeat(64),
        custodian_id:"custodian".into(),custodian_control_root:"external-root".into(),
        checkpoint_nonce:"checkpoint".into(),
    };
    let checkpoint=SignedHighwater{signature_hex:sign(103,&record),record:record.clone()};
    let cust=jwk(103);let authority=jwk(104);
    let hp=h603::Policy{
        expected_ledger_id:"ledger".into(),expected_custodian_id:"custodian".into(),
        expected_control_root:"external-root".into(),originating_control_root:"origin-root".into(),
        expected_checkpoint_nonce:"checkpoint".into(),consumed_checkpoint_nonces:vec![],
        pinned_key_sha256:sha256_hex(&serde_json::to_vec(&cust).unwrap()),
        pinned_key:cust,pinned_highwater_sha256:h603::highwater_hash(&record).unwrap(),
        pinned_predecessor_sha256:"a".repeat(64),
    };
    let ck_bytes=serde_json::to_vec(&checkpoint).unwrap();
    let ck_hash=sha256_hex(&ck_bytes);
    let enrollment_record=Enrollment{
        schema:gate::SCHEMA.into(),custodian_id:"custodian".into(),
        custodian_control_root:"external-root".into(),
        custodian_key_sha256:hp.pinned_key_sha256.clone(),
        checkpoint_bytes_sha256:ck_hash.clone(),
        predecessor_checkpoint_sha256:hp.pinned_predecessor_sha256.clone(),
        predecessor_enrollment_sha256:"b".repeat(64),
        challenge_nonce:"enrollment-604".into(),epoch:1,witnessed_sequence:1,
    };
    let enrollment=SignedEnrollment{signature_hex:sign(104,&enrollment_record),
        record:enrollment_record.clone()};
    let ep=gate::Policy{
        authority_key:authority.clone(),
        pinned_authority_key_sha256:sha256_hex(&serde_json::to_vec(&authority).unwrap()),
        pinned_enrollment_sha256:gate::enrollment_hash(&enrollment_record).unwrap(),
        pinned_predecessor_enrollment_sha256:"b".repeat(64),
        pinned_checkpoint_bytes_sha256:ck_hash,
        expected_enrollment_nonce:"enrollment-604".into(),
        consumed_enrollment_nonces:vec![],expected_epoch:1,
        previously_witnessed_sequence:1,
    };
    let f=Fixture{dir,journal,ca,cb,ea,eb,hp,ep,checkpoint,enrollment};
    f.write_checkpoint();f.write_enrollment();f
}
fn reject(f:&Fixture,needle:&str){
    let v=f.assess();assert!(!v.documentary_consistent,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|r|r==needle),"{:?}",v.reasons);
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
    assert_eq!(v.operational_authority,"HOLD");
}
#[test]fn valid_documentary_remains_hold(){
    let f=fixture();let v=f.assess();
    assert!(v.documentary_consistent,"{:?}",v.reasons);
    assert_eq!(v.witnessed_sequence,Some(1));
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
    assert_eq!(v.operational_authority,"HOLD");
}
#[test]fn missing_second_checkpoint(){let f=fixture();fs::remove_file(&f.cb).unwrap();reject(&f,"CHECKPOINT_ACQUISITIONS_MISSING_OR_DIVERGENT");}
#[test]fn divergent_second_checkpoint(){let f=fixture();fs::write(&f.cb,b"substituted").unwrap();reject(&f,"CHECKPOINT_ACQUISITIONS_MISSING_OR_DIVERGENT");}
#[test]fn missing_second_enrollment(){let f=fixture();fs::remove_file(&f.eb).unwrap();reject(&f,"ENROLLMENT_ACQUISITIONS_MISSING_OR_DIVERGENT");}
#[test]fn substituted_checkpoint_bytes(){let f=fixture();fs::write(&f.ca,b"tampered").unwrap();reject(&f,"CHECKPOINT_EXACT_BYTES_PIN_MISMATCH");}
#[test]fn forged_enrollment_signature(){
    let mut f=fixture();f.enrollment.signature_hex="00".repeat(64);
    f.write_enrollment();reject(&f,"ENROLLMENT_SIGNATURE_INVALID");
}
#[test]fn substituted_custodian_key(){
    let mut f=fixture();f.enrollment.record.custodian_key_sha256="c".repeat(64);
    f.repin_enrollment();reject(&f,"ENROLLMENT_CUSTODIAN_KEY_MISMATCH");
}
#[test]fn stale_predecessor(){
    let mut f=fixture();f.enrollment.record.predecessor_checkpoint_sha256="d".repeat(64);
    f.repin_enrollment();reject(&f,"ENROLLMENT_PREDECESSOR_ANCESTRY_MISMATCH");
}
#[test]fn replayed_enrollment_nonce(){
    let mut f=fixture();f.ep.consumed_enrollment_nonces.push("enrollment-604".into());
    reject(&f,"ENROLLMENT_CHALLENGE_REPLAY_OR_EPOCH_MISMATCH");
}
#[test]fn rollback_floor(){
    let mut f=fixture();f.ep.previously_witnessed_sequence=2;
    reject(&f,"CHECKPOINT_ROLLBACK_BELOW_RETAINED_HIGHWATER");
}
#[test]fn truncated_receipt_journal(){
    let f=fixture();fs::write(&f.journal,b"torn").unwrap();
    reject(&f,"HIGHWATER_603:CONSUMPTION_HISTORY_INVALID:JOURNAL_TORN_TAIL");
}
#[test]fn enrollment_sequence_substitution(){
    let mut f=fixture();f.enrollment.record.witnessed_sequence=2;
    f.repin_enrollment();reject(&f,"ENROLLMENT_SEQUENCE_OR_ROLLBACK_MISMATCH");
}
