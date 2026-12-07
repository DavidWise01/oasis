include!("witness_highwater_succession.rs");
use root0_crypto::durable_witness_enrollment as durable_gate;

struct DurableCase{
    base:SuccessionFixture,
    ledger:PathBuf,
}
impl Drop for DurableCase{
    fn drop(&mut self){
        let _=fs::remove_file(&self.ledger);
        let _=fs::remove_file(self.ledger.with_extension("enrollment.lock"));
    }
}
fn durable_case()->DurableCase{
    let base=succession_fixture();
    let ledger=base.base.ledger.with_extension("durable.enroll");
    DurableCase{base,ledger}
}
fn consume_durable(c:&DurableCase,expected_ordinal:u64,expected_tip:[u8;32],floor:u64)
    ->durable_gate::Verdict{
    let pa=WitnessEnrollment{
        witness_id:[17;32],control_domain:[19;32],
        key_sec1:&c.base.previous_key,key_sha256:sha256(&c.base.previous_key),
        independent_control_attested:c.base.attested_a
    };
    let pb=WitnessEnrollment{
        witness_id:[18;32],control_domain:[20;32],
        key_sec1:&c.base.successor_key,key_sha256:sha256(&c.base.successor_key),
        independent_control_attested:c.base.attested_b
    };
    let state=prefix::inspect(&c.base.base.ledger).unwrap();
    let retained=Retained{
        exact_prefix:&c.base.base.retained_prefix,
        exact_prefix_sha256:sha256(&c.base.base.retained_prefix),
        retained_witness_tip:state.tip,
        retained_witness_ordinal:state.ordinal,
        retained_highwater:state.highwater
    };
    durable_gate::consume(&c.ledger,&c.base.base.highwater.journal,&c.base.base.ledger,
        &c.base.prior,&pa,&c.base.next,&pb,&retained,
        expected_ordinal,expected_tip,floor)
}
fn expect_durable_denial(v:durable_gate::Verdict,why:&str){
    assert_eq!(v.reason,why,"{:?}",v);
    assert!(!v.documentary_consistent&&!v.independent_custody);
    assert!(!v.may_recover&&!v.physical_act_allowed);
}
#[test]fn durable_witness_first_admission_is_hold(){
    let c=durable_case();
    let v=consume_durable(&c,0,durable_gate::GENESIS,2);
    assert!(v.documentary_consistent,"{:?}",v);
    assert!(!v.independent_custody&&!v.may_recover&&!v.physical_act_allowed);
    let state=durable_gate::inspect(&c.ledger).unwrap();
    assert_eq!(state.ordinal,1);
    assert_eq!(state.highwater_epoch,c.base.next.epoch);
    assert!(state.challenges.contains(&sha256(&c.base.next.nonce)));
}
#[test]fn durable_cross_session_replay_denied(){
    let c=durable_case();assert!(consume_durable(&c,0,durable_gate::GENESIS,2).documentary_consistent);
    let state=durable_gate::inspect(&c.ledger).unwrap();
    expect_durable_denial(consume_durable(&c,state.ordinal,state.tip,2),"ENROLLMENT_CHALLENGE_OR_ID_REPLAY");
}
#[test]fn durable_stale_retained_tip_denied(){
    let c=durable_case();assert!(consume_durable(&c,0,durable_gate::GENESIS,2).documentary_consistent);
    expect_durable_denial(consume_durable(&c,0,durable_gate::GENESIS,2),"ENROLLMENT_RETAINED_TIP_MISMATCH");
}
#[test]fn durable_retained_epoch_floor_rollback_denied(){
    let c=durable_case();
    expect_durable_denial(consume_durable(&c,0,durable_gate::GENESIS,4),"ENROLLMENT_EPOCH_ROLLBACK");
    assert!(!c.ledger.exists());
}
#[test]fn durable_forged_successor_signature_denied_without_append(){
    let mut c=durable_case();c.base.next.signature=[0;64];
    expect_durable_denial(consume_durable(&c,0,durable_gate::GENESIS,2),"WITNESS_SIGNATURE_INVALID");
    assert!(!c.ledger.exists());
}
#[test]fn durable_changed_source_prefix_denied_without_append(){
    let c=durable_case();
    let mut bytes=fs::read(&c.base.base.highwater.journal).unwrap();
    bytes[0]^=1;fs::write(&c.base.base.highwater.journal,bytes).unwrap();
    expect_durable_denial(consume_durable(&c,0,durable_gate::GENESIS,2),"ORIGINAL_PREFIX_REWRITTEN");
    assert!(!c.ledger.exists());
}
#[test]fn durable_duplicate_writer_denied(){
    let c=durable_case();let lock=c.ledger.with_extension("enrollment.lock");
    fs::write(&lock,b"locked").unwrap();
    expect_durable_denial(consume_durable(&c,0,durable_gate::GENESIS,2),"ENROLLMENT_WRITER_LOCK_UNAVAILABLE");
    assert!(lock.exists());
}
#[test]fn durable_torn_tail_denied_without_repair(){
    let c=durable_case();assert!(consume_durable(&c,0,durable_gate::GENESIS,2).documentary_consistent);
    let mut bytes=fs::read(&c.ledger).unwrap();bytes.pop();fs::write(&c.ledger,bytes).unwrap();
    assert_eq!(durable_gate::inspect(&c.ledger).unwrap_err(),"TORN_ENROLLMENT_TAIL");
    expect_durable_denial(consume_durable(&c,0,durable_gate::GENESIS,2),"TORN_ENROLLMENT_TAIL");
}
#[test]fn durable_corrupted_digest_denied(){
    let c=durable_case();assert!(consume_durable(&c,0,durable_gate::GENESIS,2).documentary_consistent);
    let mut bytes=fs::read(&c.ledger).unwrap();
    let last=bytes.len()-1;bytes[last]^=1;fs::write(&c.ledger,bytes).unwrap();
    assert_eq!(durable_gate::inspect(&c.ledger).unwrap_err(),"ENROLLMENT_HASH_CORRUPT");
}
#[test]fn durable_wrong_journal_magic_denied(){
    let c=durable_case();fs::write(&c.ledger,b"wrong").unwrap();
    expect_durable_denial(consume_durable(&c,0,durable_gate::GENESIS,2),"ENROLLMENT_JOURNAL_MAGIC");
}
#[test]fn durable_prior_witness_corruption_denied_without_append(){
    let c=durable_case();let mut bytes=fs::read(&c.base.base.ledger).unwrap();
    bytes.pop();fs::write(&c.base.base.ledger,bytes).unwrap();
    let pa=WitnessEnrollment{witness_id:[17;32],control_domain:[19;32],
        key_sec1:&c.base.previous_key,key_sha256:sha256(&c.base.previous_key),
        independent_control_attested:true};
    let pb=WitnessEnrollment{witness_id:[18;32],control_domain:[20;32],
        key_sec1:&c.base.successor_key,key_sha256:sha256(&c.base.successor_key),
        independent_control_attested:true};
    let retained=Retained{exact_prefix:&c.base.base.retained_prefix,
        exact_prefix_sha256:sha256(&c.base.base.retained_prefix),
        retained_witness_tip:c.base.prior.tip,
        retained_witness_ordinal:c.base.prior.ordinal,
        retained_highwater:c.base.prior.epoch};
    let v=durable_gate::consume(&c.ledger,&c.base.base.highwater.journal,&c.base.base.ledger,
        &c.base.prior,&pa,&c.base.next,&pb,&retained,0,durable_gate::GENESIS,2);
    expect_durable_denial(v,"WITNESS_JOURNAL_CORRUPT");
    assert!(!c.ledger.exists());
}
