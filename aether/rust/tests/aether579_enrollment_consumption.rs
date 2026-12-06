// Reuse the AETHER-578 synthetic enrollment fixture so the new file-based
// consumption gate is exercised against a real valid ECDSA test signature.
mod fixture_and_tests {
    include!("aether578_external_enrollment.rs");
    use aether_evidence::enrollment_consumption_579::{self, GENESIS as CONSUMPTION_GENESIS, Verdict};

    fn paths(f: &Fixture) -> (PathBuf, PathBuf, PathBuf) {
        (f.dir.join("enrollment.json"), f.dir.join("witness.json"), f.dir.join("consumed.jsonl"))
    }
    fn prepare(f: &Fixture) {
        let (enrollment, witness, _) = paths(f);
        fs::write(enrollment, serde_json::to_vec(&f.enrollment).unwrap()).unwrap();
        fs::write(witness, serde_json::to_vec(&f.witness).unwrap()).unwrap();
    }
    fn consume_fixture(f: &Fixture, head: &str) -> Verdict {
        let (enrollment, witness, consumed) = paths(f);
        enrollment_consumption_579::consume(
            &f.journal, &enrollment, &witness, &f.policy, &f.historical,
            &consumed, head)
    }
    fn refusal(d: Verdict, reason: &str) {
        assert!(!d.documentary_consistent && !d.appended, "{:?}", d);
        assert!(d.reasons.iter().any(|r| r == reason), "{:?}", d.reasons);
        assert!(!d.independently_authenticated_custody);
        assert_eq!(d.operational_authority, "HOLD");
        assert!(!d.physical_act_allowed && !d.may_recover);
    }
    #[test] fn verified_enrollment_consumed_once_still_hold() {
        let f=fixture(); prepare(&f);
        let d=consume_fixture(&f, CONSUMPTION_GENESIS);
        assert!(d.documentary_consistent && d.appended, "{:?}", d.reasons);
        assert!(!d.independently_authenticated_custody);
        assert_eq!(d.operational_authority, "HOLD");
        assert_eq!(enrollment_consumption_579::inspect(&paths(&f).2).unwrap().0, 1);
    }
    #[test] fn replay_with_correct_prior_head_rejected() {
        let f=fixture();prepare(&f);
        let first=consume_fixture(&f,CONSUMPTION_GENESIS);
        assert!(first.appended);
        refusal(consume_fixture(&f,first.retained_head_sha256.as_deref().unwrap()),
            "PERSISTENT_ENROLLMENT_REPLAY");
    }
    #[test] fn stale_expected_head_rejected() {
        let f=fixture();prepare(&f);
        assert!(consume_fixture(&f,CONSUMPTION_GENESIS).appended);
        refusal(consume_fixture(&f,CONSUMPTION_GENESIS),"PRIOR_HEAD_PIN_MISMATCH");
    }
    #[test] fn changed_predecessor_pin_rejected() {
        let f=fixture();prepare(&f);
        refusal(consume_fixture(&f,&"a".repeat(64)),"PRIOR_HEAD_PIN_MISMATCH");
    }
    #[test] fn forged_signature_rejected_without_receipt() {
        let mut f=fixture();f.enrollment.signature_hex="00".repeat(64);
        prepare(&f);
        refusal(consume_fixture(&f,CONSUMPTION_GENESIS),"ENROLLMENT_SIGNATURE_INVALID");
        assert!(!paths(&f).2.exists());
    }
    #[test] fn different_enrollment_bytes_rejected() {
        let f=fixture();prepare(&f);
        let (enrollment,_,_)=paths(&f);
        fs::write(enrollment,b"invalid").unwrap();
        refusal(consume_fixture(&f,CONSUMPTION_GENESIS),"ENROLLMENT_INVALID_JSON");
    }
    #[test] fn missing_witness_rejected() {
        let f=fixture();prepare(&f);
        fs::remove_file(paths(&f).1).unwrap();
        refusal(consume_fixture(&f,CONSUMPTION_GENESIS),"WITNESS_BYTES_UNAVAILABLE");
    }
    #[test] fn mismatched_historical_journal_rejected() {
        let f=fixture();prepare(&f);
        fs::write(&f.journal,b"corrupt").unwrap();
        refusal(consume_fixture(&f,CONSUMPTION_GENESIS),
            "HISTORICAL_PREFIX:LOCAL_JOURNAL_INVALID:TORN_RECEIPT_TAIL");
    }
    #[test] fn torn_consumption_tail_rejected() {
        let f=fixture();prepare(&f);
        assert!(consume_fixture(&f,CONSUMPTION_GENESIS).appended);
        use std::io::Write;
        let mut out=fs::OpenOptions::new().append(true).open(paths(&f).2).unwrap();
        out.write_all(b"torn").unwrap();
        refusal(consume_fixture(&f,CONSUMPTION_GENESIS),"CONSUMPTION_TORN_TAIL");
    }
    #[test] fn altered_consumption_chain_rejected() {
        let f=fixture();prepare(&f);
        assert!(consume_fixture(&f,CONSUMPTION_GENESIS).appended);
        let journal=paths(&f).2;
        let original=fs::read_to_string(&journal).unwrap();
        fs::write(&journal,original.replace("enrollment-challenge-578","forged-challenge-578")).unwrap();
        refusal(consume_fixture(&f,CONSUMPTION_GENESIS),"CONSUMPTION_CHAIN_CORRUPTION");
    }
    #[test] fn preexisting_writer_lock_rejected() {
        let f=fixture();prepare(&f);
        let lock=paths(&f).2.with_extension("aether579.lock");
        fs::write(lock,b"other-writer").unwrap();
        refusal(consume_fixture(&f,CONSUMPTION_GENESIS),"CONSUMPTION_LOCK_UNAVAILABLE");
    }
}
