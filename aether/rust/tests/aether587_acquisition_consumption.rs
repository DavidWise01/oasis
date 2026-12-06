// Use the signed AETHER-585 highwater and valid consumption-journal fixture.
// All readbacks and transport reports are synthetic, and authority remains HOLD.
mod persistent {
    include!("aether585_runner_highwater.rs");
    use aether_evidence::runner_acquisition_586::{
        Acquisition, PinnedAcquisition, SCHEMA as ACQUISITION_SCHEMA,
    };
    use aether_evidence::acquisition_consumption_587::{
        self as gate, GENESIS as CONSUMPTION_GENESIS,
    };
    const URL:&str="https://custodian.example.org/frozen/highwater-585.json";
    fn paths(f:&Fixture)->(PathBuf,PathBuf,PathBuf){
        (f.dir.join("acquired.json"),f.dir.join("acquisition.json"),f.dir.join("consumed-587.jsonl"))
    }
    fn setup(f:&Fixture)->PinnedAcquisition{
        let (acquired,report,_)=paths(f);
        let raw=serde_json::to_vec(&f.signed).unwrap();
        let sha=sha256_hex(&raw);
        fs::write(acquired,&raw).unwrap();
        let document=Acquisition{
            schema:ACQUISITION_SCHEMA.into(),source_url:URL.into(),
            source_host:"custodian.example.org".into(),
            acquisition_run_id:f.policy.expected_acquisition_run_id,
            challenge_nonce:"challenge-587".into(),
            observed_sha256:sha.clone(),observed_bytes:raw.len() as u64,
            claimed_https_authenticated:true,
            independently_administered:false,custody_verified:false,
            operational_authority:"HOLD".into(),
        };
        fs::write(report,serde_json::to_vec(&document).unwrap()).unwrap();
        PinnedAcquisition{
            expected_url:URL.into(),expected_host:"custodian.example.org".into(),
            expected_run_id:f.policy.expected_acquisition_run_id,
            expected_challenge_nonce:document.challenge_nonce,
            previously_consumed_challenges:vec![],
            expected_readback_sha256:sha,
        }
    }
    fn consume(f:&Fixture,p:&PinnedAcquisition,head:&str)->gate::Verdict{
        let (acquired,report,ledger)=paths(f);
        gate::consume(&f.journal,&acquired,&report,p,&f.policy,&ledger,head)
    }
    fn reject_consume(v:gate::Verdict,reason:&str){
        assert!(!v.documentary_consistent&&!v.consumed,"{:?}",v.reasons);
        assert!(v.reasons.iter().any(|x|x.contains(reason)),"{:?}",v.reasons);
        assert!(!v.independently_authenticated_custody);
        assert!(!v.physical_act_allowed&&!v.may_recover);
        assert_eq!(v.operational_authority,"HOLD");
    }
    #[test]fn signed_acquired_highwater_consumed_once_still_hold(){
        let f=fixture();let p=setup(&f);
        let verdict=consume(&f,&p,CONSUMPTION_GENESIS);
        assert!(verdict.documentary_consistent&&verdict.consumed,"{:?}",verdict.reasons);
        assert!(!verdict.independently_authenticated_custody);
        assert_eq!(verdict.operational_authority,"HOLD");
        assert_eq!(gate::inspect(&paths(&f).2).unwrap().0,1);
    }
    #[test]fn second_session_replay_rejected(){
        let f=fixture();let p=setup(&f);
        let first=consume(&f,&p,CONSUMPTION_GENESIS);
        assert!(first.consumed);
        reject_consume(consume(&f,&p,first.retained_head_sha256.as_deref().unwrap()),
            "PERSISTENT_ACQUISITION_CHALLENGE_REPLAY");
    }
    #[test]fn stale_prior_head_rejected(){
        let f=fixture();let p=setup(&f);
        assert!(consume(&f,&p,CONSUMPTION_GENESIS).consumed);
        reject_consume(consume(&f,&p,CONSUMPTION_GENESIS),"PRIOR_HEAD_PIN_MISMATCH");
    }
    #[test]fn mismatch_before_first_append_rejected(){
        let f=fixture();let p=setup(&f);
        reject_consume(consume(&f,&p,&"a".repeat(64)),"PRIOR_HEAD_PIN_MISMATCH");
        assert!(!paths(&f).2.exists());
    }
    #[test]fn substituted_acquisition_bytes_refused(){
        let f=fixture();let p=setup(&f);
        fs::write(paths(&f).0,b"substituted").unwrap();
        reject_consume(consume(&f,&p,CONSUMPTION_GENESIS),
            "ACQUISITION_586_FAILED:ACQUIRED_HIGHWATER_BYTE_PIN_MISMATCH");
        assert!(!paths(&f).2.exists());
    }
    #[test]fn forged_signed_highwater_refused(){
        let mut f=fixture();f.signed.signature_hex="00".repeat(64);
        let p=setup(&f);
        reject_consume(consume(&f,&p,CONSUMPTION_GENESIS),
            "ACQUISITION_586_FAILED:HIGHWATER_SIGNATURE_INVALID");
    }
    #[test]fn rolled_back_historical_journal_refused(){
        let f=fixture();let p=setup(&f);
        fs::remove_file(&f.journal).unwrap();
        reject_consume(consume(&f,&p,CONSUMPTION_GENESIS),
            "ACQUISITION_586_FAILED:RUNNER_CONSUMPTION_ROLLBACK_BELOW_HIGHWATER");
    }
    #[test]fn consumed_nonce_previously_recorded_refused(){
        let f=fixture();let mut p=setup(&f);
        p.previously_consumed_challenges.push(p.expected_challenge_nonce.clone());
        reject_consume(consume(&f,&p,CONSUMPTION_GENESIS),
            "ACQUISITION_586_FAILED:ACQUISITION_CHALLENGE_REPLAY_OR_MISMATCH");
    }
    #[test]fn missing_acquisition_report_refused(){
        let f=fixture();let p=setup(&f);
        fs::remove_file(paths(&f).1).unwrap();
        reject_consume(consume(&f,&p,CONSUMPTION_GENESIS),
            "ACQUISITION_586_FAILED:ACQUISITION_REPORT_UNAVAILABLE_OR_INVALID");
    }
    #[test]fn torn_consumption_journal_refused(){
        let f=fixture();let p=setup(&f);
        assert!(consume(&f,&p,CONSUMPTION_GENESIS).consumed);
        use std::io::Write;
        let mut file=fs::OpenOptions::new().append(true).open(paths(&f).2).unwrap();
        file.write_all(b"torn").unwrap();
        reject_consume(consume(&f,&p,CONSUMPTION_GENESIS),"CONSUMPTION_TORN_TAIL");
    }
    #[test]fn corrupted_consumption_history_refused(){
        let f=fixture();let p=setup(&f);
        assert!(consume(&f,&p,CONSUMPTION_GENESIS).consumed);
        let ledger=paths(&f).2;
        let modified=fs::read_to_string(&ledger).unwrap().replace("challenge-587","challenge-XXX");
        fs::write(&ledger,modified).unwrap();
        reject_consume(consume(&f,&p,CONSUMPTION_GENESIS),"CONSUMPTION_CHAIN_CORRUPTION");
    }
    #[test]fn concurrent_lock_conflict_refused(){
        let f=fixture();let p=setup(&f);
        let lock=paths(&f).2.with_extension("aether587.lock");
        fs::write(lock,b"concurrent-writer").unwrap();
        reject_consume(consume(&f,&p,CONSUMPTION_GENESIS),"CONSUMPTION_LOCK_UNAVAILABLE");
    }
}
