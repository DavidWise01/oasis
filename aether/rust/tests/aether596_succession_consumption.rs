// AETHER-596 regression fixtures use synthetic signed P-256 records.
// All success means local documentary consistency only: authority HOLD.
mod durable_succession {
    include!("aether594_consumption_highwater.rs");
    use aether_evidence::{
        consumption_succession_595::{
            self as succession_595, Succession, SignedSuccession,
            Policy as SuccessionPolicy, SCHEMA as SUCCESSION_SCHEMA,
        },
        succession_consumption_596::{self as consume_596, GENESIS as LOCAL_GENESIS},
    };
    fn successor()->SigningKey{SigningKey::from_slice(&[95u8;32]).unwrap()}
    fn successor_jwk()->PublicJwk{
        let s=successor();let p=s.verifying_key().to_encoded_point(false);
        let b=p.as_bytes();
        PublicJwk{kty:"EC".into(),crv:"P-256".into(),
            x:URL_SAFE_NO_PAD.encode(&b[1..33]),
            y:URL_SAFE_NO_PAD.encode(&b[33..65])}
    }
    struct Inputs{
        ha:PathBuf,hb:PathBuf,sa:PathBuf,sb:PathBuf,
        signed:SignedSuccession,policy:SuccessionPolicy,journal:PathBuf,
    }
    fn prepared(f:&Fixture)->Inputs{
        let ha=f.dir.join("596-highwater-a.json");
        let hb=f.dir.join("596-highwater-b.json");
        let sa=f.dir.join("596-succession-a.json");
        let sb=f.dir.join("596-succession-b.json");
        let journal=f.dir.join("596-consumption.jsonl");
        let highwater=serde_json::to_vec(&f.signed).unwrap();
        fs::write(&ha,&highwater).unwrap();fs::write(&hb,&highwater).unwrap();
        let public=successor_jwk();
        let key_sha=sha256_hex(&serde_json::to_vec(&public).unwrap());
        let record=Succession{
            schema:SUCCESSION_SCHEMA.into(),
            old_custodian_id:f.policy.expected_custodian_id.clone(),
            new_custodian_id:"synthetic-successor-596".into(),
            new_control_root:"successor-control-596".into(),
            new_key_sha256:key_sha.clone(),
            inherited_highwater_sha256:sha256_hex(&highwater),
            predecessor_succession_sha256:"a".repeat(64),
            challenge_nonce:"challenge-596".into(),epoch:1,
        };
        let sig:Signature=successor().sign(&serde_json::to_vec(&record).unwrap());
        let signed=SignedSuccession{
            record:record.clone(),signature_hex:hex::encode(sig.to_bytes())};
        let bytes=serde_json::to_vec(&signed).unwrap();
        fs::write(&sa,&bytes).unwrap();fs::write(&sb,&bytes).unwrap();
        let policy=SuccessionPolicy{
            successor_key:public,pinned_successor_key_sha256:key_sha,
            expected_new_custodian_id:record.new_custodian_id.clone(),
            expected_new_control_root:record.new_control_root.clone(),
            expected_challenge_nonce:record.challenge_nonce.clone(),
            used_challenges:vec![],expected_epoch:1,
            pinned_highwater_bytes_sha256:sha256_hex(&highwater),
            pinned_succession_sha256:succession_595::succession_hash(&record).unwrap(),
            pinned_predecessor_succession_sha256:record.predecessor_succession_sha256,
        };
        Inputs{ha,hb,sa,sb,signed,policy,journal}
    }
    fn republish(i:&mut Inputs){
        let sig:Signature=successor().sign(&serde_json::to_vec(&i.signed.record).unwrap());
        i.signed.signature_hex=hex::encode(sig.to_bytes());
        i.policy.pinned_succession_sha256=
            succession_595::succession_hash(&i.signed.record).unwrap();
        let bytes=serde_json::to_vec(&i.signed).unwrap();
        fs::write(&i.sa,&bytes).unwrap();fs::write(&i.sb,&bytes).unwrap();
    }
    fn consume(f:&Fixture,i:&Inputs,prior:&str,used:&[String])->consume_596::Verdict{
        consume_596::consume(&f.journal,&i.ha,&i.hb,&i.sa,&i.sb,
            &f.policy,&i.policy,used,&i.journal,prior)
    }
    fn reject(v:consume_596::Verdict,needle:&str){
        assert!(!v.documentary_consistent&&!v.consumed,"{:?}",v.reasons);
        assert!(v.reasons.iter().any(|s|s.contains(needle)),"{:?}",v.reasons);
        assert!(!v.independent_historical_custody);
        assert_eq!(v.operational_authority,"HOLD");
        assert!(!v.physical_act_allowed&&!v.may_recover);
    }
    #[test]fn valid_frozen_succession_consumed_once_stays_hold(){
        let f=fixture();let i=prepared(&f);
        let result=consume(&f,&i,LOCAL_GENESIS,&[]);
        assert!(result.documentary_consistent&&result.consumed,"{:?}",result.reasons);
        assert_eq!(consume_596::inspect(&i.journal).unwrap().0,1);
        assert!(!result.independent_historical_custody);
        assert_eq!(result.operational_authority,"HOLD");
    }
    #[test]fn challenge_replay_after_reopen_rejected(){
        let f=fixture();let i=prepared(&f);
        let first=consume(&f,&i,LOCAL_GENESIS,&[]);
        assert!(first.consumed);
        reject(consume(&f,&i,first.local_head_sha256.as_deref().unwrap(),&[]),
            "PERSISTENT_SUCCESSION_CHALLENGE_REPLAY");
    }
    #[test]fn external_consumed_challenge_rejected(){
        let f=fixture();let i=prepared(&f);
        reject(consume(&f,&i,LOCAL_GENESIS,&["challenge-596".into()]),
            "EXTERNAL_SUCCESSION_CHALLENGE_REPLAY");
    }
    #[test]fn stale_prior_head_rejected(){
        let f=fixture();let i=prepared(&f);
        assert!(consume(&f,&i,LOCAL_GENESIS,&[]).consumed);
        reject(consume(&f,&i,LOCAL_GENESIS,&[]),"SUCCESSION_PRIOR_HEAD_MISMATCH");
    }
    #[test]fn invalid_initial_tip_rejected_without_append(){
        let f=fixture();let i=prepared(&f);
        reject(consume(&f,&i,&"c".repeat(64),&[]),"SUCCESSION_PRIOR_HEAD_MISMATCH");
        assert!(!i.journal.exists());
    }
    #[test]fn differing_frozen_succession_copy_rejected(){
        let f=fixture();let i=prepared(&f);
        fs::write(&i.sb,b"substitution").unwrap();
        reject(consume(&f,&i,LOCAL_GENESIS,&[]),
            "SUCCESSION_595_FAILED:SUCCESSION_READBACK_DIVERGENCE");
    }
    #[test]fn differing_frozen_highwater_copy_rejected(){
        let f=fixture();let i=prepared(&f);
        fs::write(&i.hb,b"substitution").unwrap();
        reject(consume(&f,&i,LOCAL_GENESIS,&[]),
            "SUCCESSION_595_FAILED:HIGHWATER_READBACK_DIVERGENCE");
    }
    #[test]fn forged_successor_signature_rejected(){
        let f=fixture();let mut i=prepared(&f);
        i.signed.signature_hex="00".repeat(64);
        let bytes=serde_json::to_vec(&i.signed).unwrap();
        fs::write(&i.sa,&bytes).unwrap();fs::write(&i.sb,&bytes).unwrap();
        reject(consume(&f,&i,LOCAL_GENESIS,&[]),
            "SUCCESSION_595_FAILED:SUCCESSION_SIGNATURE_INVALID");
    }
    #[test]fn successor_predecessor_substitution_rejected_596(){
        let f=fixture();let mut i=prepared(&f);
        i.signed.record.predecessor_succession_sha256="d".repeat(64);
        republish(&mut i);
        reject(consume(&f,&i,LOCAL_GENESIS,&[]),
            "SUCCESSION_595_FAILED:SUCCESSION_PREDECESSOR_MISMATCH");
    }
    #[test]fn historical_consumption_rollback_rejected(){
        let f=fixture();let i=prepared(&f);
        fs::remove_file(&f.journal).unwrap();
        reject(consume(&f,&i,LOCAL_GENESIS,&[]),
            "SUCCESSION_595_FAILED:HIGHWATER_594:CONSUMPTION_ROLLBACK_BELOW_HIGHWATER");
    }
    #[test]fn torn_local_history_rejected(){
        let f=fixture();let i=prepared(&f);
        assert!(consume(&f,&i,LOCAL_GENESIS,&[]).consumed);
        use std::io::Write;
        let mut file=fs::OpenOptions::new().append(true).open(&i.journal).unwrap();
        file.write_all(b"torn").unwrap();
        reject(consume(&f,&i,LOCAL_GENESIS,&[]),"SUCCESSION_JOURNAL_TORN_TAIL");
    }
    #[test]fn corrupt_local_history_rejected(){
        let f=fixture();let i=prepared(&f);
        assert!(consume(&f,&i,LOCAL_GENESIS,&[]).consumed);
        let altered=fs::read_to_string(&i.journal).unwrap()
            .replace("challenge-596","challenge-forged");
        fs::write(&i.journal,altered).unwrap();
        reject(consume(&f,&i,LOCAL_GENESIS,&[]),"SUCCESSION_JOURNAL_CHAIN_CORRUPTION");
    }
    #[test]fn competing_writer_lock_rejected(){
        let f=fixture();let i=prepared(&f);
        fs::write(i.journal.with_extension("aether596.lock"),b"another-writer").unwrap();
        reject(consume(&f,&i,LOCAL_GENESIS,&[]),"SUCCESSION_WRITER_LOCK_UNAVAILABLE");
    }
    #[test]fn oversized_history_rejected(){
        let f=fixture();let i=prepared(&f);
        fs::write(&i.journal,vec![b'x';1_048_577]).unwrap();
        reject(consume(&f,&i,LOCAL_GENESIS,&[]),"SUCCESSION_JOURNAL_CAPACITY_EXCEEDED");
    }
}
