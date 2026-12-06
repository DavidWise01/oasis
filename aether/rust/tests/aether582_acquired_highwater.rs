// Reuse complete AETHER-580 signature and historical-prefix fixtures.
mod acquired {
    include!("aether580_highwater_checkpoint.rs");
    use aether_evidence::acquired_highwater_582::{self as gate, Acquisition};

    fn files(f: &Fixture) -> (PathBuf, PathBuf) {
        (f.dir.join("externally-acquired.json"), f.dir.join("acquisition-report.json"))
    }
    fn report(f: &Fixture, host: &str) -> (String, Acquisition) {
        let (highwater, _) = files(f);
        let raw = serde_json::to_vec(&f.signed).unwrap();
        fs::write(highwater, &raw).unwrap();
        let digest = sha256_hex(&raw);
        (digest.clone(), Acquisition {
            schema: gate::SCHEMA.into(),
            documentary_consistent: true,
            externally_acquired_bytes: true,
            historical_signature_verified: false,
            independent_administration_verified: false,
            independently_authenticated_custody: false,
            operational_authority: "HOLD".into(),
            physical_act_allowed: false, may_recover: false,
            observed_sha256: Some(digest),
            observed_bytes: Some(raw.len() as u64),
            source_host: Some(host.into()),
            reasons: vec![],
        })
    }
    fn save_report(f: &Fixture, r: &Acquisition) {
        fs::write(files(f).1, serde_json::to_vec(r).unwrap()).unwrap();
    }
    fn check(f: &Fixture, pin: &str) -> gate::Verdict {
        let (raw, report) = files(f);
        gate::assess(&f.journal, &raw, &report, pin, &f.policy)
    }
    fn reject_acquired(v: gate::Verdict, reason: &str) {
        assert!(!v.documentary_consistent, "{:?}", v.reasons);
        assert!(v.reasons.iter().any(|r|r==reason),"{:?}",v.reasons);
        assert!(!v.independently_authenticated_custody);
        assert_eq!(v.operational_authority, "HOLD");
        assert!(!v.physical_act_allowed && !v.may_recover);
    }
    #[test] fn matching_synthetic_acquisition_and_signature_is_documentary_only() {
        let f=fixture();let (pin,r)=report(&f,"custodian.example.org");save_report(&f,&r);
        let v=check(&f,&pin);
        assert!(v.documentary_consistent,"{:?}",v.reasons);
        assert!(v.signed_highwater_verified);
        assert!(!v.independently_authenticated_custody);
        assert_eq!(v.operational_authority,"HOLD");
    }
    #[test] fn wrong_independent_digest_pin_refused() {
        let f=fixture();let (_,r)=report(&f,"custodian.example.org");save_report(&f,&r);
        reject_acquired(check(&f,&"f".repeat(64)),"EXTERNAL_HIGHWATER_BYTES_OR_PIN_MISMATCH");
    }
    #[test] fn forged_acquisition_observed_digest_refused() {
        let f=fixture();let (pin,mut r)=report(&f,"custodian.example.org");
        r.observed_sha256=Some("e".repeat(64));save_report(&f,&r);
        reject_acquired(check(&f,&pin),"EXTERNAL_HIGHWATER_BYTES_OR_PIN_MISMATCH");
    }
    #[test] fn false_transport_elevation_refused() {
        let f=fixture();let (pin,mut r)=report(&f,"custodian.example.org");
        r.independent_administration_verified=true;save_report(&f,&r);
        reject_acquired(check(&f,&pin),"ACQUISITION_REPORT_CLAIMS_INVALID");
    }
    #[test] fn github_host_refused() {
        let f=fixture();let (pin,r)=report(&f,"raw.githubusercontent.com");
        save_report(&f,&r);
        reject_acquired(check(&f,&pin),"ACQUISITION_SOURCE_NOT_EXTERNAL");
    }
    #[test] fn missing_acquisition_report_refused() {
        let f=fixture();let (pin,_)=report(&f,"custodian.example.org");
        reject_acquired(check(&f,&pin),"ACQUISITION_REPORT_MISSING_OR_INVALID");
    }
    #[test] fn missing_acquired_bytes_refused() {
        let f=fixture();let (pin,r)=report(&f,"custodian.example.org");save_report(&f,&r);
        fs::remove_file(files(&f).0).unwrap();
        reject_acquired(check(&f,&pin),"ACQUIRED_HIGHWATER_MISSING");
    }
    #[test] fn signed_highwater_forgery_refused() {
        let mut f=fixture();f.signed.signature_hex="00".repeat(64);
        let (pin,r)=report(&f,"custodian.example.org");save_report(&f,&r);
        reject_acquired(check(&f,&pin),"HIGHWATER_SIGNATURE_INVALID");
    }
    #[test] fn source_journal_rollback_refused() {
        let f=fixture();let (pin,r)=report(&f,"custodian.example.org");save_report(&f,&r);
        fs::remove_file(&f.journal).unwrap();
        reject_acquired(check(&f,&pin),"CONSUMPTION_ROLLBACK_BELOW_HIGHWATER");
    }
    #[test] fn malformed_document_even_with_matching_digest_refused() {
        let f=fixture();let (_,mut r)=report(&f,"custodian.example.org");
        let malformed=b"{";
        fs::write(files(&f).0,malformed).unwrap();
        let pin=sha256_hex(malformed);
        r.observed_sha256=Some(pin.clone());r.observed_bytes=Some(1);save_report(&f,&r);
        reject_acquired(check(&f,&pin),"SIGNED_HIGHWATER_INVALID_JSON");
    }
}
