// Synthetic P-256 succession and paired local file reads; custody remains HOLD.
mod succession_tests {
    include!("aether594_consumption_highwater.rs");
    use aether_evidence::consumption_succession_595::{
        self as succ_gate, Succession, SignedSuccession,
        Policy as SuccessionPolicy, SCHEMA as SUCCESSION_SCHEMA,
    };
    fn successor()->SigningKey{SigningKey::from_slice(&[95u8;32]).unwrap()}
    fn successor_jwk()->PublicJwk{
        let s=successor();let p=s.verifying_key().to_encoded_point(false);
        let b=p.as_bytes();
        PublicJwk{kty:"EC".into(),crv:"P-256".into(),
            x:URL_SAFE_NO_PAD.encode(&b[1..33]),
            y:URL_SAFE_NO_PAD.encode(&b[33..65])}
    }
    struct Pair{
        ha:PathBuf,hb:PathBuf,sa:PathBuf,sb:PathBuf,
        signed:SignedSuccession,policy:SuccessionPolicy,
    }
    fn prepared(f:&Fixture)->Pair{
        let ha=f.dir.join("595-highwater-a.json");
        let hb=f.dir.join("595-highwater-b.json");
        let sa=f.dir.join("595-succession-a.json");
        let sb=f.dir.join("595-succession-b.json");
        let highwater=serde_json::to_vec(&f.signed).unwrap();
        fs::write(&ha,&highwater).unwrap();
        fs::write(&hb,&highwater).unwrap();
        let public=successor_jwk();
        let key_sha=sha256_hex(&serde_json::to_vec(&public).unwrap());
        let record=Succession{
            schema:SUCCESSION_SCHEMA.into(),
            old_custodian_id:f.policy.expected_custodian_id.clone(),
            new_custodian_id:"synthetic-successor-595".into(),
            new_control_root:"synthetic-successor-root".into(),
            new_key_sha256:key_sha.clone(),
            inherited_highwater_sha256:sha256_hex(&highwater),
            predecessor_succession_sha256:"a".repeat(64),
            challenge_nonce:"challenge-595".into(),epoch:1,
        };
        let signature:Signature=successor().sign(&serde_json::to_vec(&record).unwrap());
        let signed=SignedSuccession{
            record:record.clone(),signature_hex:hex::encode(signature.to_bytes())};
        let raw=serde_json::to_vec(&signed).unwrap();
        fs::write(&sa,&raw).unwrap();
        fs::write(&sb,&raw).unwrap();
        let policy=SuccessionPolicy{
            successor_key:public,pinned_successor_key_sha256:key_sha,
            expected_new_custodian_id:record.new_custodian_id.clone(),
            expected_new_control_root:record.new_control_root.clone(),
            expected_challenge_nonce:record.challenge_nonce.clone(),
            used_challenges:vec![],expected_epoch:1,
            pinned_highwater_bytes_sha256:sha256_hex(&highwater),
            pinned_succession_sha256:succ_gate::succession_hash(&record).unwrap(),
            pinned_predecessor_succession_sha256:record.predecessor_succession_sha256,
        };
        Pair{ha,hb,sa,sb,signed,policy}
    }
    fn republish(p:&mut Pair){
        let sig:Signature=successor().sign(&serde_json::to_vec(&p.signed.record).unwrap());
        p.signed.signature_hex=hex::encode(sig.to_bytes());
        p.policy.pinned_succession_sha256=succ_gate::succession_hash(&p.signed.record).unwrap();
        let raw=serde_json::to_vec(&p.signed).unwrap();
        fs::write(&p.sa,&raw).unwrap();fs::write(&p.sb,&raw).unwrap();
    }
    fn check(f:&Fixture,p:&Pair)->succ_gate::Verdict{
        succ_gate::assess(&f.journal,&p.ha,&p.hb,&p.sa,&p.sb,&f.policy,&p.policy)
    }
    fn reject_595(v:succ_gate::Verdict,needle:&str){
        assert!(!v.documentary_consistent,"{:?}",v.reasons);
        assert!(v.reasons.iter().any(|r|r.contains(needle)),"{:?}",v.reasons);
        assert!(!v.independent_historical_custody);
        assert_eq!(v.operational_authority,"HOLD");
        assert!(!v.physical_act_allowed&&!v.may_recover);
    }
    #[test]fn two_frozen_reads_and_successor_signature_documentary_only(){
        let f=fixture();let p=prepared(&f);let v=check(&f,&p);
        assert!(v.documentary_consistent,"{:?}",v.reasons);
        assert!(!v.independent_historical_custody);
        assert_eq!(v.operational_authority,"HOLD");
    }
    #[test]fn mismatched_highwater_copies_refused(){
        let f=fixture();let p=prepared(&f);fs::write(&p.hb,b"altered").unwrap();
        reject_595(check(&f,&p),"HIGHWATER_READBACK_DIVERGENCE");
    }
    #[test]fn mismatched_succession_copies_refused(){
        let f=fixture();let p=prepared(&f);fs::write(&p.sb,b"altered").unwrap();
        reject_595(check(&f,&p),"SUCCESSION_READBACK_DIVERGENCE");
    }
    #[test]fn invalid_frozen_highwater_pin_refused(){
        let f=fixture();let mut p=prepared(&f);
        p.policy.pinned_highwater_bytes_sha256="c".repeat(64);
        reject_595(check(&f,&p),"HIGHWATER_BYTE_PIN_MISMATCH");
    }
    #[test]fn invalid_successor_key_pin_refused(){
        let f=fixture();let mut p=prepared(&f);
        p.policy.pinned_successor_key_sha256="d".repeat(64);
        reject_595(check(&f,&p),"SUCCESSOR_KEY_PIN_OR_COLLISION");
    }
    #[test]fn forged_successor_signature_refused(){
        let f=fixture();let mut p=prepared(&f);p.signed.signature_hex="00".repeat(64);
        let raw=serde_json::to_vec(&p.signed).unwrap();
        fs::write(&p.sa,&raw).unwrap();fs::write(&p.sb,&raw).unwrap();
        reject_595(check(&f,&p),"SUCCESSION_SIGNATURE_INVALID");
    }
    #[test]fn changed_successor_identity_refused(){
        let f=fixture();let mut p=prepared(&f);
        p.signed.record.new_custodian_id="alternate".into();republish(&mut p);
        reject_595(check(&f,&p),"SUCCESSION_IDENTITY_OR_CONTROL_COLLISION");
    }
    #[test]fn colliding_succession_control_root_refused(){
        let f=fixture();let mut p=prepared(&f);
        p.signed.record.new_control_root=f.policy.expected_custodian_control_root.clone();
        republish(&mut p);
        reject_595(check(&f,&p),"SUCCESSION_IDENTITY_OR_CONTROL_COLLISION");
    }
    #[test]fn altered_inherited_highwater_refused(){
        let f=fixture();let mut p=prepared(&f);
        p.signed.record.inherited_highwater_sha256="e".repeat(64);republish(&mut p);
        reject_595(check(&f,&p),"SUCCESSION_HIGHWATER_BINDING_DIVERGENCE");
    }
    #[test]fn altered_predecessor_succession_refused(){
        let f=fixture();let mut p=prepared(&f);
        p.signed.record.predecessor_succession_sha256="f".repeat(64);republish(&mut p);
        reject_595(check(&f,&p),"SUCCESSION_PREDECESSOR_MISMATCH");
    }
    #[test]fn replayed_succession_challenge_refused(){
        let f=fixture();let mut p=prepared(&f);
        p.policy.used_challenges.push(p.policy.expected_challenge_nonce.clone());
        reject_595(check(&f,&p),"SUCCESSION_CHALLENGE_REPLAY_OR_EPOCH");
    }
    #[test]fn bad_succession_epoch_refused(){
        let f=fixture();let mut p=prepared(&f);
        p.signed.record.epoch=2;republish(&mut p);
        reject_595(check(&f,&p),"SUCCESSION_CHALLENGE_REPLAY_OR_EPOCH");
    }
    #[test]fn historical_consumption_rollback_refused(){
        let f=fixture();let p=prepared(&f);
        fs::remove_file(&f.journal).unwrap();
        reject_595(check(&f,&p),"HIGHWATER_594:CONSUMPTION_ROLLBACK_BELOW_HIGHWATER");
    }
    #[test]fn historical_highwater_forgery_refused(){
        let mut f=fixture();f.signed.signature_hex="00".repeat(64);
        let p=prepared(&f);
        reject_595(check(&f,&p),"HIGHWATER_594:HIGHWATER_SIGNATURE_INVALID");
    }
    #[test]fn missing_succession_readback_refused(){
        let f=fixture();let p=prepared(&f);fs::remove_file(&p.sa).unwrap();
        reject_595(check(&f,&p),"SUCCESSION_READBACK_DIVERGENCE");
    }
    #[test]fn missing_highwater_readback_refused(){
        let f=fixture();let p=prepared(&f);fs::remove_file(&p.ha).unwrap();
        reject_595(check(&f,&p),"HIGHWATER_READBACK_DIVERGENCE");
    }
}
