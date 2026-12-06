// Exercise AETHER-586 using the valid AETHER-585 signed historical-prefix fixture.
// All acquisition evidence here is synthetic; documentary PASS is not custody.
mod acquisition_suite {
    include!("aether585_runner_highwater.rs");
    use aether_evidence::runner_acquisition_586::{
        self as acquisition_gate, Acquisition, PinnedAcquisition,
    };

    const HOST: &str = "custody.example.org";
    const URL: &str = "https://custody.example.org/highwater/frozen-585.json";
    fn paths(f: &Fixture) -> (PathBuf, PathBuf) {
        (f.dir.join("acquired-585.json"), f.dir.join("acquisition-586.json"))
    }
    fn set_up(f: &Fixture) -> PinnedAcquisition {
        let (bytes_path, report_path) = paths(f);
        let raw = serde_json::to_vec(&f.signed).unwrap();
        let digest = sha256_hex(&raw);
        fs::write(bytes_path, &raw).unwrap();
        let report = Acquisition {
            schema: acquisition_gate::SCHEMA.into(),
            source_url: URL.into(), source_host: HOST.into(),
            acquisition_run_id: f.policy.expected_acquisition_run_id,
            challenge_nonce: "acquisition-challenge-586".into(),
            observed_sha256: digest.clone(), observed_bytes: raw.len() as u64,
            claimed_https_authenticated: true, independently_administered: false,
            custody_verified: false, operational_authority: "HOLD".into(),
        };
        fs::write(report_path, serde_json::to_vec(&report).unwrap()).unwrap();
        PinnedAcquisition {
            expected_url: URL.into(), expected_host: HOST.into(),
            expected_run_id: report.acquisition_run_id,
            expected_challenge_nonce: report.challenge_nonce,
            previously_consumed_challenges: vec![],
            expected_readback_sha256: digest,
        }
    }
    fn edit_report(f: &Fixture, action: impl FnOnce(&mut Acquisition)) {
        let path = paths(f).1;
        let mut report: Acquisition = serde_json::from_slice(&fs::read(&path).unwrap()).unwrap();
        action(&mut report);
        fs::write(path, serde_json::to_vec(&report).unwrap()).unwrap();
    }
    fn check(f: &Fixture, p: &PinnedAcquisition) -> acquisition_gate::Verdict {
        let (bytes, report) = paths(f);
        acquisition_gate::assess(&f.journal, &bytes, &report, p, &f.policy)
    }
    fn refuse_acquired(v: acquisition_gate::Verdict, reason: &str) {
        assert!(!v.documentary_consistent, "{:?}", v.reasons);
        assert!(v.reasons.iter().any(|s| s == reason), "{:?}", v.reasons);
        assert!(!v.signed_highwater_verified);
        assert!(!v.independently_authenticated_custody);
        assert_eq!(v.operational_authority, "HOLD");
        assert!(!v.physical_act_allowed && !v.may_recover);
    }
    #[test] fn matching_synthetic_acquisition_is_documentary_only() {
        let f = fixture(); let p = set_up(&f);
        let v = check(&f, &p);
        assert!(v.documentary_consistent, "{:?}", v.reasons);
        assert!(v.signed_highwater_verified);
        assert!(!v.independently_authenticated_custody);
        assert_eq!(v.operational_authority, "HOLD");
    }
    #[test] fn substituted_response_bytes_refused() {
        let f = fixture(); let p = set_up(&f);
        fs::write(paths(&f).0, b"changed").unwrap();
        refuse_acquired(check(&f, &p), "ACQUIRED_HIGHWATER_BYTE_PIN_MISMATCH");
    }
    #[test] fn incorrect_external_sha_pin_refused() {
        let f = fixture(); let mut p = set_up(&f);
        p.expected_readback_sha256 = "f".repeat(64);
        refuse_acquired(check(&f, &p), "ACQUIRED_HIGHWATER_BYTE_PIN_MISMATCH");
    }
    #[test] fn forged_report_digest_refused() {
        let f = fixture(); let p = set_up(&f);
        edit_report(&f, |r| r.observed_sha256 = "c".repeat(64));
        refuse_acquired(check(&f, &p), "ACQUIRED_HIGHWATER_BYTE_PIN_MISMATCH");
    }
    #[test] fn consumed_acquisition_nonce_refused() {
        let f = fixture(); let mut p = set_up(&f);
        p.previously_consumed_challenges.push(p.expected_challenge_nonce.clone());
        refuse_acquired(check(&f, &p), "ACQUISITION_CHALLENGE_REPLAY_OR_MISMATCH");
    }
    #[test] fn reused_highwater_nonce_refused() {
        let f = fixture(); let mut p = set_up(&f);
        p.expected_challenge_nonce = f.policy.expected_challenge_nonce.clone();
        edit_report(&f, |r| r.challenge_nonce = p.expected_challenge_nonce.clone());
        refuse_acquired(check(&f, &p), "ACQUISITION_CHALLENGE_REPLAY_OR_MISMATCH");
    }
    #[test] fn false_external_custody_claim_refused() {
        let f = fixture(); let p = set_up(&f);
        edit_report(&f, |r| r.custody_verified = true);
        refuse_acquired(check(&f, &p), "ACQUISITION_REPORT_AUTHORITY_ESCALATION");
    }
    #[test] fn github_controlled_host_refused() {
        let f = fixture(); let mut p = set_up(&f);
        p.expected_host = "raw.githubusercontent.com".into();
        p.expected_url = "https://raw.githubusercontent.com/frozen/585.json".into();
        edit_report(&f, |r| {
            r.source_host = p.expected_host.clone();
            r.source_url = p.expected_url.clone();
        });
        refuse_acquired(check(&f, &p), "EXTERNAL_SOURCE_IDENTITY_OR_URL_MISMATCH");
    }
    #[test] fn run_identity_substitution_refused() {
        let f = fixture(); let p = set_up(&f);
        edit_report(&f, |r| r.acquisition_run_id += 1);
        refuse_acquired(check(&f, &p), "ACQUISITION_RUN_ID_MISMATCH");
    }
    #[test] fn unverified_https_refused() {
        let f = fixture(); let p = set_up(&f);
        edit_report(&f, |r| r.claimed_https_authenticated = false);
        refuse_acquired(check(&f, &p), "HTTPS_AUTHENTICATION_NOT_REPORTED");
    }
    #[test] fn missing_acquired_document_refused() {
        let f = fixture(); let p = set_up(&f);
        fs::remove_file(paths(&f).0).unwrap();
        refuse_acquired(check(&f, &p), "ACQUIRED_HIGHWATER_UNAVAILABLE");
    }
    #[test] fn missing_acquisition_report_refused() {
        let f = fixture(); let p = set_up(&f);
        fs::remove_file(paths(&f).1).unwrap();
        refuse_acquired(check(&f, &p), "ACQUISITION_REPORT_UNAVAILABLE_OR_INVALID");
    }
    #[test] fn forged_highwater_signature_refused_even_with_pinned_bytes() {
        let mut f = fixture(); f.signed.signature_hex = "00".repeat(64);
        let p = set_up(&f);
        refuse_acquired(check(&f, &p), "HIGHWATER_SIGNATURE_INVALID");
    }
    #[test] fn historical_rollback_refused_even_with_pinned_bytes() {
        let f = fixture(); let p = set_up(&f);
        fs::remove_file(&f.journal).unwrap();
        refuse_acquired(check(&f, &p), "RUNNER_CONSUMPTION_ROLLBACK_BELOW_HIGHWATER");
    }
}
