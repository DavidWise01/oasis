//! RESTITUTION-110: pinned synthetic interruption observations; no settlement. .dlw
use sha2::{Digest,Sha256};
use std::{io::Read,path::Path};
type R<T>=Result<T,Box<dyn std::error::Error>>;
const D:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/v1\0";
const HEAD:&str="631f1d0196735f4afb6ea3e50c9a15a5c350070479a5d1846ddae655d4ed236f";
const ARCHIVE:&str="6ad60031782168c4d0db7c12158711ef75629cc8040c1285c4f950931594556b";
const ISSUED:&str="20fca31354d42422cebbabefaafc28c1ebddb4e12e3ed4009501405911dcee78";
const EMPTY:&str="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855";
const PARTIAL:&str="e3e5b601e541c960cdf2207da9970606f90814e57ab96aac719dc515532be379";
const COMPLETE:&str="363479fd4ce0ad34209a79a02de93ac129cf4e5b4953f88b79b1ee95f7df080b";
fn unhex(s:&str)->[u8;32]{let mut b=[0;32];for i in 0..32{b[i]=u8::from_str_radix(&s[2*i..2*i+2],16).unwrap();}b}
fn genesis()->[u8;32]{let mut h=Sha256::new();h.update(D);h.update(unhex(ARCHIVE));h.update(unhex(ISSUED));h.update([3u8;32]);h.finalize().into()}
fn step(h:[u8;32],i:u64,r:&[u8])->[u8;32]{let mut x=Sha256::new();x.update(D);x.update(h);x.update(i.to_be_bytes());x.update(r);x.finalize().into()}
fn row(i:u8)->Vec<u8>{let mut r=46302589960u64.to_be_bytes().to_vec();r.push(i);r.push(if i==0{0}else if i<3{1}else{2});r.extend([0u32,0,201,403,403,403][i as usize].to_be_bytes());r.extend(match i{0=>[0;32],1=>unhex(EMPTY),2=>unhex(PARTIAL),_=>unhex(COMPLETE)});r}
fn build()->Vec<u8>{let mut b=b"R110CHN1".to_vec();let mut h=genesis();for i in 0..6{let r=row(i);h=step(h,i as u64+1,&r);b.extend(r);b.extend(h);}b}
fn verify(b:&[u8])->bool{if b.len()!=476||!b.starts_with(b"R110CHN1"){return false}let mut h=genesis();for(i,f)in b[8..].chunks_exact(78).enumerate(){if f[..46]!=row(i as u8){return false}h=step(h,i as u64+1,&f[..46]);if h!=f[46..]{return false}}h==unhex(HEAD)}
fn decision(b:&[u8],slot:u8)->&'static str{if !verify(b)||slot>=6{return "HISTORY_INVALID_HOLD"}match slot{0=>"NO_RECEIPT_OBSERVED_HOLD",1|2=>"QUARANTINE_HOLD",_=>"VALID_CONSUMPTION_HOLD"}}
fn load(p:&Path)->R<Vec<u8>>{let mut b=Vec::new();std::fs::File::open(p)?.take(477).read_to_end(&mut b)?;Ok(b)}

const SD:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/SUCCESSOR/v1\0";
const SF:usize=104;
const LIMIT:usize=64;
fn successor_step(prev:[u8;32],seq:u64,id:[u8;32],evidence:[u8;32])->[u8;32]{
 let mut h=Sha256::new();h.update(SD);h.update(prev);h.update(seq.to_be_bytes());h.update(id);h.update(evidence);h.finalize().into()
}
fn succession(b:&[u8])->&'static str{
 if b.len()<476||b.len()>476+SF*LIMIT||(b.len()-476)%SF!=0||!verify(&b[..476]){return "HISTORY_INVALID_HOLD"}
 let mut prev=unhex(HEAD);let mut seen=std::collections::BTreeSet::new();
 for(i,f)in b[476..].chunks_exact(SF).enumerate(){
 let seq=u64::from_be_bytes(f[..8].try_into().unwrap());
 let id:[u8;32]=f[8..40].try_into().unwrap();let evidence:[u8;32]=f[40..72].try_into().unwrap();
 if seq!=7+i as u64||id==[0;32]||evidence==[0;32]||!seen.insert(id){return "SUCCESSOR_INVALID_HOLD"}
 prev=successor_step(prev,seq,id,evidence);if prev!=f[72..]{return "SUCCESSOR_INVALID_HOLD"}
 }
 if b.len()==476{"PINNED_HISTORY_HOLD"}else{"UNAUTHORIZED_SUCCESSOR_HOLD"}
}

const CD:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/CERTIFICATE/v1\0";
const DENIED:[&str;6]=["34cee7697aa8f06067e3ed2c9e29dc7549f8f15cff9593e3b335af3bfafba8ad","eddbeb8580be968205af8b00db47f987b72ecc92c626d582aa1b666a1960e752","eec42e1bc9e114ef3dbaaf3a7116756d23e3745486ebb185a7434e5165ce8442","c58c668c977e949fed8ddb954b987b5404d24a52f9e91fe5ba16105be0774cb8","3fbb7eb4231ee872e1ed4ebb9d27390b5326e212944c8f6af5f645a2abbca7f2","6d78a1e4e63757c8ab75fb1e8221783e0e871d1644e3a9d5b36632b102546b39"];
fn hex(b:&[u8])->String{b.iter().map(|x|format!("{x:02x}")).collect()}
fn context(b:&[u8],roots:[[u8;32];3])->Vec<u8>{
 let mut m=CD.to_vec();m.extend(unhex(HEAD));m.extend(Sha256::digest(b));m.extend(&b[b.len()-32..]);m.extend((6+((b.len()-476)/SF) as u64).to_be_bytes());for root in roots{m.extend(root);}m
}
fn certificate(b:&[u8],cert:&[u8],roots:[[u8;32];3],scratch:&Path)->R<&'static str>{
 if succession(b)!="UNAUTHORIZED_SUCCESSOR_HOLD"||cert.len()!=324{return Ok("INVALID_EXTENSION_HOLD")}
 if roots[0]==roots[1]||roots[0]==roots[2]||roots[1]==roots[2]||roots.contains(&[0;32]){return Ok("INVALID_REGISTRY_HOLD")}
 if roots.iter().any(|r|DENIED.contains(&hex(r).as_str())){return Ok("SYNTHETIC_IDENTITY_HOLD")}
 let common=context(b,roots);
 let tmp=scratch.join(format!("r114-{}-{}",std::process::id(),std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)?.as_nanos()));std::fs::create_dir(&tmp)?;
 let verified=(||->R<bool>{
 for i in 0..3{let off=i*108;let key=&cert[off..off+44];let sig=&cert[off+44..off+108];
 if key[..12]!=[0x30,0x2a,0x30,0x05,0x06,0x03,0x2b,0x65,0x70,0x03,0x21,0x00]||Sha256::digest(key)[..]!=roots[i]{return Ok(false)}
 let mut msg=common.clone();msg.push((i+1) as u8);
 std::fs::write(tmp.join("key"),key)?;std::fs::write(tmp.join("sig"),sig)?;std::fs::write(tmp.join("msg"),msg)?;
 if !std::process::Command::new("openssl").args(["pkeyutl","-verify","-pubin","-keyform","DER","-inkey"]).arg(tmp.join("key")).args(["-rawin","-in"]).arg(tmp.join("msg")).arg("-sigfile").arg(tmp.join("sig")).output()?.status.success(){return Ok(false)}
 }Ok(true)})();std::fs::remove_dir_all(tmp)?;
 Ok(if verified?{"CRYPTOGRAPHICALLY_VALID_CUSTODY_HOLD"}else{"SIGNATURE_INVALID_HOLD"})
}
const PD:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/PORTABLE/v1\0";
fn digest(b:&[u8])->[u8;32]{let mut h=Sha256::new();h.update(PD);h.update(b);h.finalize().into()}
fn pack(b:&[u8],cert:&[u8],roots:[[u8;32];3],scratch:&Path)->R<Vec<u8>>{
 if certificate(b,cert,roots,scratch)?!="CRYPTOGRAPHICALLY_VALID_CUSTODY_HOLD"{return Err("invalid certificate".into())}
 let mut out=b"R115CAP1".to_vec();out.extend((b.len() as u32).to_be_bytes());out.extend(b);out.extend(cert);for r in roots{out.extend(r);}let h=digest(&out);out.extend(h);Ok(out)
}
fn inspect(b:&[u8],roots:[[u8;32];3],scratch:&Path)->R<&'static str>{
 if b.len()<1044||b.len()>7596||!b.starts_with(b"R115CAP1"){return Ok("CAPSULE_INVALID_HOLD")}
 let n=u32::from_be_bytes(b[8..12].try_into()?) as usize;
 if !(580..=7132).contains(&n)||b.len()!=n+464||digest(&b[..b.len()-32])!=b[b.len()-32..]{return Ok("CAPSULE_INVALID_HOLD")}
 for i in 0..3{if b[12+n+324+32*i..12+n+356+32*i]!=roots[i]{return Ok("REGISTRY_MISMATCH_HOLD")}}
 certificate(&b[12..12+n],&b[12+n..12+n+324],roots,scratch)
}

const ED:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/EPOCH/v1\0";
const ORIGIN_ARCHIVE:&str="9cdc4a53a261fc70be0b10ce35e46527e603d9b36142106308f66c6e2145aea2";
fn epoch(capsule:&[u8],roots:[[u8;32];3],scratch:&Path,archive:[u8;32])->R<Vec<u8>>{
 if archive!=unhex(ORIGIN_ARCHIVE)||capsule.len()!=7596||inspect(capsule,roots,scratch)?!="CRYPTOGRAPHICALLY_VALID_CUSTODY_HOLD"{return Err("epoch admission hold".into())}
 let mut b=b"R117EPO1".to_vec();b.extend(1u64.to_be_bytes());b.extend(70u64.to_be_bytes());b.extend(archive);b.extend(Sha256::digest(capsule));b.extend(&capsule[12+7132-32..12+7132]);for r in roots{b.extend(r);}
 let mut h=Sha256::new();h.update(ED);h.update(&b);b.extend(h.finalize());Ok(b)
}
fn verify_epoch(record:&[u8],capsule:&[u8],roots:[[u8;32];3],scratch:&Path,archive:[u8;32])->R<&'static str>{
 if record.len()!=248{return Ok("EPOCH_INVALID_HOLD")}
 Ok(match epoch(capsule,roots,scratch,archive){Ok(expected) if expected==record=>"EPOCH_CANDIDATE_HOLD",_=>"EPOCH_INVALID_HOLD"})
}

const ID_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/EPOCH-IDENTITY/v1\0";
fn identity_head(epoch_record:&[u8],ids:&std::collections::BTreeSet<[u8;32]>)->[u8;32]{
 let mut h=Sha256::new();h.update(ID_DOMAIN);h.update(Sha256::digest(epoch_record));h.update((ids.len() as u64).to_be_bytes());for id in ids{h.update(id);}h.finalize().into()
}
fn inherited(record:&[u8],capsule:&[u8],roots:[[u8;32];3],scratch:&Path)->R<std::collections::BTreeSet<[u8;32]>>{
 if verify_epoch(record,capsule,roots,scratch,unhex(ORIGIN_ARCHIVE))?!="EPOCH_CANDIDATE_HOLD"{return Err("invalid epoch ancestry".into())}
 let mut ids=std::collections::BTreeSet::new();for f in capsule[12+476..12+7132].chunks_exact(104){let id:[u8;32]=f[8..40].try_into()?;if !ids.insert(id){return Err("duplicate ancestral identity".into())}}
 if ids.len()!=64{return Err("invalid inherited capacity".into())}Ok(ids)
}
fn observe(ids:&mut std::collections::BTreeSet<[u8;32]>,id:[u8;32])->&'static str{
 if id==[0;32]{return "INVALID_IDENTITY_HOLD"}if ids.contains(&id){return "DUPLICATE_IDENTITY_HOLD"}if ids.len()>=128{return "CAPACITY_HOLD"}ids.insert(id);"NEW_OBSERVATION_HOLD"
}

fn recover(record:&[u8],blob:&[u8],ancestral:&std::collections::BTreeSet<[u8;32]>,pinned:[u8;32])->R<&'static str>{
 if ancestral.len()!=64||blob.len()!=4160{return Ok("REGISTRY_INVALID_HOLD")}
 if blob[..32]!=identity_head(record,ancestral)||blob[32..64]!=pinned{return Ok("REGISTRY_HIGHWATER_HOLD")}
 let mut ids=std::collections::BTreeSet::new();let mut prev=[0;32];
 for f in blob[64..].chunks_exact(32){let id:[u8;32]=f.try_into()?;if id<=prev||!ids.insert(id){return Ok("REGISTRY_INVALID_HOLD")}prev=id;}
 if !ancestral.is_subset(&ids)||ids.len()!=128||identity_head(record,&ids)!=pinned{return Ok("REGISTRY_HIGHWATER_HOLD")}
 Ok("REGISTRY_RECOVERED_HOLD")
}
fn read_registry(p:&Path)->R<Vec<u8>>{if !std::fs::symlink_metadata(p)?.is_file(){return Err("nonregular registry".into())}let mut b=Vec::new();std::fs::File::open(p)?.take(4161).read_to_end(&mut b)?;Ok(b)}


const AD:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/EXTERNAL-ANCHOR/v1\0";
fn anchor_message(epoch:&[u8],registry:&[u8],archive:[u8;32],slot:u8,root:[u8;32])->R<Vec<u8>>{
 if epoch.len()!=248||registry.len()!=4160||!(1..=3).contains(&slot)||root==[0;32]||archive==[0;32]{return Err("anchor framing hold".into())}
 let mut m=AD.to_vec();m.extend(Sha256::digest(epoch));m.extend(Sha256::digest(registry));m.extend(&registry[32..64]);m.extend(128u64.to_be_bytes());m.extend(archive);m.push(slot);m.extend(root);Ok(m)
}
fn anchor_verify(epoch:&[u8],registry:&[u8],archive:[u8;32],roots:[[u8;32];3],receipts:&[u8],scratch:&Path)->R<&'static str>{
 if receipts.len()!=324||roots.contains(&[0;32])||roots[0]==roots[1]||roots[0]==roots[2]||roots[1]==roots[2]{return Ok("ANCHOR_REGISTRY_INVALID_HOLD")}
 if roots.iter().any(|r|DENIED.contains(&hex(r).as_str())){return Ok("SYNTHETIC_IDENTITY_HOLD")}
 let tmp=scratch.join(format!("r123-{}-{}",std::process::id(),std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)?.as_nanos()));std::fs::create_dir(&tmp)?;
 let valid=(||->R<bool>{for i in 0..3{
 let key=&receipts[i*108..i*108+44];let sig=&receipts[i*108+44..i*108+108];
 if key[..12]!=[0x30,0x2a,0x30,0x05,0x06,0x03,0x2b,0x65,0x70,0x03,0x21,0x00]||Sha256::digest(key)[..]!=roots[i]{return Ok(false)}
 let msg=anchor_message(epoch,registry,archive,(i+1) as u8,roots[i])?;
 std::fs::write(tmp.join("key"),key)?;std::fs::write(tmp.join("sig"),sig)?;std::fs::write(tmp.join("msg"),msg)?;
 if !std::process::Command::new("openssl").args(["pkeyutl","-verify","-pubin","-keyform","DER","-inkey"]).arg(tmp.join("key")).args(["-rawin","-in"]).arg(tmp.join("msg")).arg("-sigfile").arg(tmp.join("sig")).output()?.status.success(){return Ok(false)}
 }Ok(true)})();std::fs::remove_dir_all(tmp)?;
 Ok(if valid?{"SIGNED_ANCHORS_CUSTODY_UNVERIFIED_HOLD"}else{"ANCHOR_MISMATCH_HOLD"})
}

const BD:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/ANCHOR-BUNDLE/v1\0";
fn bundle_digest(b:&[u8])->[u8;32]{let mut h=Sha256::new();h.update(BD);h.update(b);h.finalize().into()}
fn admission(b:&[u8],expected_archive:[u8;32],expected_epoch:[u8;32],expected_registry:[u8;32],roots:[[u8;32];3],scratch:&Path)->R<&'static str>{
 if b.len()!=4900||!b.starts_with(b"R124ANC1")||bundle_digest(&b[..4868])!=b[4868..]{return Ok("BUNDLE_INVALID_HOLD")}
 if b[8..40]!=expected_archive||Sha256::digest(&b[40..288])[..]!=expected_epoch||Sha256::digest(&b[288..4448])[..]!=expected_registry{return Ok("HISTORICAL_ANCHOR_MISMATCH_HOLD")}
 for i in 0..3{if b[4448+32*i..4480+32*i]!=roots[i]{return Ok("WITNESS_REGISTRY_MISMATCH_HOLD")}}
 anchor_verify(&b[40..288],&b[288..4448],expected_archive,roots,&b[4544..4868],scratch)
}
fn read_bundle(p:&Path)->R<Vec<u8>>{if !std::fs::symlink_metadata(p)?.is_file(){return Err("nonregular bundle".into())}let mut b=Vec::new();std::fs::File::open(p)?.take(4901).read_to_end(&mut b)?;Ok(b)}

const EXCLUSION_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/SYNTHETIC-EXCLUSION/v1\0";
fn exclusion_head(roots:&[[u8;32]])->[u8;32]{let mut h=Sha256::new();h.update(EXCLUSION_DOMAIN);h.update((roots.len() as u64).to_be_bytes());for r in roots{h.update(r);}h.finalize().into()}
fn exclusion_set(raw:&[u8])->R<Vec<[u8;32]>>{
 if raw.len()!=96{return Err("missing synthetic evidence".into())}
 let mut roots:Vec<[u8;32]>=DENIED.iter().map(|s|unhex(s)).collect();
 for f in raw.chunks_exact(32){let r:[u8;32]=f.try_into()?;if r==[0;32]||roots.contains(&r){return Err("invalid synthetic evidence".into())}roots.push(r);}
 roots.sort();roots.dedup();if roots.len()!=9{return Err("invalid exclusion count".into())}Ok(roots)
}
fn provisioning(candidates:[[u8;32];3],admins:[[u8;32];3],excluded:&[[u8;32]],pin:[u8;32])->&'static str{
 if excluded.len()!=9||excluded.windows(2).any(|w|w[0]>=w[1])||exclusion_head(excluded)!=pin{return "EXCLUSION_EVIDENCE_HOLD"}
 if candidates.contains(&[0;32]){return "UNPROVISIONED_HOLD"}
 if candidates.iter().any(|k|excluded.contains(k)){return "SYNTHETIC_IDENTITY_HOLD"}
 if candidates[0]==candidates[1]||candidates[0]==candidates[2]||candidates[1]==candidates[2]{return "DUPLICATE_KEY_HOLD"}
 if admins.contains(&[0;32])||admins[0]==admins[1]||admins[0]==admins[2]||admins[1]==admins[2]{return "ADMINISTRATIVE_SEPARATION_HOLD"}
 "INDEPENDENT_REVIEW_REQUIRED_HOLD"
}

const SUCCESSION_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/EXCLUSION-SUCCESSION/v1\0";
fn genesis_exclusions(b:&[u8],pin:[u8;32])->R<Vec<[u8;32]>>{
 if b.len()!=320||b[..32]!=pin{return Err("genesis framing hold".into())}
 let roots:Vec<[u8;32]>=b[32..].chunks_exact(32).map(|f|f.try_into().unwrap()).collect();
 if roots.contains(&[0;32])||roots.windows(2).any(|w|w[0]>=w[1])||exclusion_head(&roots)!=pin{return Err("genesis commitment hold".into())}Ok(roots)
}
fn succession_head(prior:[u8;32],seq:u64,key:[u8;32])->[u8;32]{let mut h=Sha256::new();h.update(SUCCESSION_DOMAIN);h.update(prior);h.update(seq.to_be_bytes());h.update(key);h.finalize().into()}
fn append_exclusion(b:&[u8],pin:[u8;32],frames:&[u8])->R<(Vec<[u8;32]>,[u8;32])>{
 let mut roots=genesis_exclusions(b,pin)?;if frames.len()%72!=0||frames.len()>72*64{return Err("succession capacity hold".into())}
 let mut head=pin;
 for (i,f) in frames.chunks_exact(72).enumerate(){let seq=u64::from_be_bytes(f[..8].try_into()?);let key:[u8;32]=f[8..40].try_into()?;let next=succession_head(head,seq,key);
 if seq!=10+i as u64||key==[0;32]||roots.contains(&key)||f[40..]!=next{return Err("succession invalid hold".into())}
 roots.push(key);head=next;}
 Ok((roots,head))
}

fn terminal_admission(b:&[u8],genesis:[u8;32],frames:&[u8],expected_count:usize,expected_head:[u8;32])->R<&'static str>{
 let (roots,head)=append_exclusion(b,genesis,frames)?;
 Ok(if roots.len()==expected_count&&head==expected_head{"TERMINAL_MATCH_CUSTODY_HOLD"}else{"TERMINAL_ROLLBACK_OR_FORK_HOLD"})
}

const EXCLUSION_CAPSULE_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/EXCLUSION-CAPSULE/v1\0";
fn capsule_digest(b:&[u8])->[u8;32]{let mut h=Sha256::new();h.update(EXCLUSION_CAPSULE_DOMAIN);h.update(b);h.finalize().into()}
fn seal_exclusions(b:&[u8],frames:&[u8],genesis:[u8;32],terminal:[u8;32],archive:[u8;32])->R<Vec<u8>>{
 if archive==[0;32]||terminal_admission(b,genesis,frames,73,terminal)?!="TERMINAL_MATCH_CUSTODY_HOLD"{return Err("terminal seal hold".into())}
 let mut out=b"R131EXC1".to_vec();out.extend(archive);out.extend(73u64.to_be_bytes());out.extend(b);out.extend(frames);out.extend(terminal);let digest=capsule_digest(&out);out.extend(digest);Ok(out)
}
fn verify_capsule(b:&[u8],genesis:[u8;32],terminal:[u8;32],archive:[u8;32])->R<&'static str>{
 if b.len()!=5040||!b.starts_with(b"R131EXC1")||b[8..40]!=archive||b[40..48]!=73u64.to_be_bytes()||b[4976..5008]!=terminal||capsule_digest(&b[..5008])!=b[5008..]{return Ok("CAPSULE_INVALID_HOLD")}
 match terminal_admission(&b[48..368],genesis,&b[368..4976],73,terminal){Ok("TERMINAL_MATCH_CUSTODY_HOLD")=>Ok("CAPSULE_VALID_CUSTODY_UNVERIFIED_HOLD"),_=>Ok("CAPSULE_HISTORY_MISMATCH_HOLD")}
}
fn main(){println!("EXTERNAL_CUSTODY_UNPROVISIONED_HOLD");std::process::exit(1)}
fn expanded_provisioning(cap:&[u8],genesis:[u8;32],terminal:[u8;32],archive:[u8;32],keys:[[u8;32];3],admins:[[u8;32];3])->R<&'static str>{
 if verify_capsule(cap,genesis,terminal,archive)?!="CAPSULE_VALID_CUSTODY_UNVERIFIED_HOLD"{return Ok("EXCLUSION_EVIDENCE_HOLD")}
 let (roots,_)=append_exclusion(&cap[48..368],genesis,&cap[368..4976])?;
 if keys.contains(&[0;32]){return Ok("UNPROVISIONED_HOLD")}
 if keys.iter().any(|k|roots.contains(k)){return Ok("SYNTHETIC_IDENTITY_HOLD")}
 if keys[0]==keys[1]||keys[0]==keys[2]||keys[1]==keys[2]{return Ok("DUPLICATE_KEY_HOLD")}
 if admins.contains(&[0;32])||admins[0]==admins[1]||admins[0]==admins[2]||admins[1]==admins[2]{return Ok("ADMINISTRATIVE_SEPARATION_HOLD")}
 Ok("INDEPENDENT_REVIEW_REQUIRED_HOLD")
}
const CHALLENGE_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/EXTERNAL-CHALLENGE/v1\0";
fn custody_challenge(cap:&[u8],genesis:[u8;32],terminal:[u8;32],archive:[u8;32],candidate:[u8;32],admin:[u8;32],slot:u8,nonce:[u8;32])->R<Vec<u8>>{
 if verify_capsule(cap,genesis,terminal,archive)?!="CAPSULE_VALID_CUSTODY_UNVERIFIED_HOLD"||!(1..=3).contains(&slot)||nonce==[0;32]||candidate==[0;32]||admin==[0;32]{return Err("challenge input hold".into())}
 let (roots,_)=append_exclusion(&cap[48..368],genesis,&cap[368..4976])?;if roots.contains(&candidate){return Err("synthetic identity hold".into())}
 let mut out=b"R135CHL1".to_vec();out.extend(Sha256::digest(cap));out.extend(genesis);out.extend(terminal);out.extend(archive);out.extend(candidate);out.extend(admin);out.push(slot);out.extend(nonce);
 let mut h=Sha256::new();h.update(CHALLENGE_DOMAIN);h.update(&out);out.extend(h.finalize());Ok(out)
}
#[cfg(test)]mod challenge_tests{
 use super::*;
 #[test]fn binding(){
 let d=std::path::PathBuf::from(std::env::var("R135_DIR").unwrap());let cap=std::fs::read(d.join("exclusion-capsule.bin")).unwrap();
 let g=cap[48..80].try_into().unwrap();let t=cap[4976..5008].try_into().unwrap();let a=unhex("ab783d690847a9800e5a609e2f0011b5b21dc03af94688484a66e394be32c25e");
 let k=[201;32];let admin=[101;32];let n=[77;32];
 let ch=custody_challenge(&cap,g,t,a,k,admin,1,n).unwrap();assert_eq!(ch.len(),265);
 let mut all=Vec::new();for slot in 1..=3{let x=custody_challenge(&cap,g,t,a,k,admin,slot,n).unwrap();assert!(!all.contains(&x));all.push(x);}
 for slot in [0,4,255]{assert!(custody_challenge(&cap,g,t,a,k,admin,slot,n).is_err());}
 let (roots,_)=append_exclusion(&cap[48..368],g,&cap[368..4976]).unwrap();for root in roots{for slot in 1..=3{assert!(custody_challenge(&cap,g,t,a,root,admin,slot,n).is_err());}}
 assert!(custody_challenge(&cap,g,t,a,[0;32],admin,1,n).is_err());assert!(custody_challenge(&cap,g,t,a,k,[0;32],1,n).is_err());assert!(custody_challenge(&cap,g,t,a,k,admin,1,[0;32]).is_err());
 assert_ne!(ch,custody_challenge(&cap,g,t,a,k,admin,1,[78;32]).unwrap());assert_ne!(ch,custody_challenge(&cap,g,t,a,[202;32],admin,1,n).unwrap());assert_ne!(ch,custody_challenge(&cap,g,t,a,k,[102;32],1,n).unwrap());
 let mut x=cap.clone();x[100]^=1;assert!(custody_challenge(&x,g,t,a,k,admin,1,n).is_err());
 std::fs::write(d.join("challenge.bin"),ch).unwrap();
 }
}

const RESPONSE_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/EXTERNAL-RESPONSE/v1\0";
fn response_message(ch:&[u8])->Vec<u8>{let mut m=RESPONSE_DOMAIN.to_vec();m.extend(ch);m}
fn consume_response(expected:&[u8],presented:&[u8],receipt:&[u8],used:&mut std::collections::BTreeSet<[u8;32]>,scratch:&Path)->R<&'static str>{
 if expected.len()!=265||expected!=presented||!expected.starts_with(b"R135CHL1")||receipt.len()!=108{return Ok("RESPONSE_FRAMING_HOLD")}
 let mut h=Sha256::new();h.update(CHALLENGE_DOMAIN);h.update(&expected[..233]);if h.finalize()[..]!=expected[233..]{return Ok("CHALLENGE_INVALID_HOLD")}
 let nonce:[u8;32]=expected[201..233].try_into()?;if nonce==[0;32]{return Ok("CHALLENGE_INVALID_HOLD")}
 if used.contains(&nonce){return Ok("REPLAY_HOLD")}if used.len()>=64{return Ok("REPLAY_CAPACITY_HOLD")}
 let key=&receipt[..44];if key[..12]!=[0x30,0x2a,0x30,0x05,0x06,0x03,0x2b,0x65,0x70,0x03,0x21,0x00]||Sha256::digest(key)[..]!=expected[136..168]{return Ok("RESPONSE_KEY_MISMATCH_HOLD")}
 let tmp=scratch.join(format!("r136-{}-{}",std::process::id(),std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)?.as_nanos()));std::fs::create_dir(&tmp)?;
 let valid=(||->R<bool>{std::fs::write(tmp.join("key"),key)?;std::fs::write(tmp.join("sig"),&receipt[44..])?;std::fs::write(tmp.join("msg"),response_message(expected))?;
 Ok(std::process::Command::new("openssl").args(["pkeyutl","-verify","-pubin","-keyform","DER","-inkey"]).arg(tmp.join("key")).args(["-rawin","-in"]).arg(tmp.join("msg")).arg("-sigfile").arg(tmp.join("sig")).output()?.status.success())})();std::fs::remove_dir_all(tmp)?;
 if !valid?{return Ok("RESPONSE_SIGNATURE_HOLD")}used.insert(nonce);Ok("RESPONSE_AUTHENTICATED_CUSTODY_UNVERIFIED_HOLD")
}
#[cfg(test)]mod response_tests{
 use super::*;
 #[test]fn response(){
 let d=std::path::PathBuf::from(std::env::var("R135_DIR").unwrap());let cap=std::fs::read(d.join("exclusion-capsule.bin")).unwrap();let g=cap[48..80].try_into().unwrap();let t=cap[4976..5008].try_into().unwrap();let a=unhex("ab783d690847a9800e5a609e2f0011b5b21dc03af94688484a66e394be32c25e");
 let tmp=d.join("response-fixture");std::fs::create_dir(&tmp).unwrap();let cmd=|args:&[&str]|assert!(std::process::Command::new("openssl").current_dir(&tmp).args(args).output().unwrap().status.success());
 cmd(&["genpkey","-algorithm","ED25519","-out","private.pem"]);cmd(&["pkey","-in","private.pem","-pubout","-outform","DER","-out","key.der"]);
 let key=std::fs::read(tmp.join("key.der")).unwrap();let fingerprint=Sha256::digest(&key).into();
 let ch=custody_challenge(&cap,g,t,a,fingerprint,[101;32],1,[77;32]).unwrap();
 std::fs::write(tmp.join("message"),response_message(&ch)).unwrap();cmd(&["pkeyutl","-sign","-inkey","private.pem","-rawin","-in","message","-out","sig"]);std::fs::remove_file(tmp.join("private.pem")).unwrap();
 let mut receipt=key;receipt.extend(std::fs::read(tmp.join("sig")).unwrap());let mut used=std::collections::BTreeSet::new();
 let mut bad=receipt.clone();bad[107]^=1;assert_eq!(consume_response(&ch,&ch,&bad,&mut used,&tmp).unwrap(),"RESPONSE_SIGNATURE_HOLD");assert!(used.is_empty());
 let mut bad=receipt.clone();bad[43]^=1;assert_eq!(consume_response(&ch,&ch,&bad,&mut used,&tmp).unwrap(),"RESPONSE_KEY_MISMATCH_HOLD");
 for n in 0..108{assert_eq!(consume_response(&ch,&ch,&receipt[..n],&mut used,&tmp).unwrap(),"RESPONSE_FRAMING_HOLD");}
 let other=custody_challenge(&cap,g,t,a,fingerprint,[101;32],2,[77;32]).unwrap();assert_eq!(consume_response(&ch,&other,&receipt,&mut used,&tmp).unwrap(),"RESPONSE_FRAMING_HOLD");
 assert_eq!(consume_response(&ch,&ch,&receipt,&mut used,&tmp).unwrap(),"RESPONSE_AUTHENTICATED_CUSTODY_UNVERIFIED_HOLD");
 assert_eq!(consume_response(&ch,&ch,&receipt,&mut used,&tmp).unwrap(),"REPLAY_HOLD");assert_eq!(used.len(),1);
 std::fs::write(d.join("response-challenge.bin"),ch).unwrap();std::fs::write(d.join("response-receipt.bin"),receipt).unwrap();std::fs::remove_dir_all(tmp).unwrap();
 }
}

const NONCE_LEDGER_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/NONCE-LEDGER/v1\0";
fn nonce_head(prior:[u8;32],seq:u64,nonce:[u8;32])->[u8;32]{let mut h=Sha256::new();h.update(NONCE_LEDGER_DOMAIN);h.update(prior);h.update(seq.to_be_bytes());h.update(nonce);h.finalize().into()}
fn recover_nonces(bytes:&[u8],genesis:[u8;32],count:usize,pin:[u8;32])->R<std::collections::BTreeSet<[u8;32]>>{
 if count>64||bytes.len()!=count*72{return Err("nonce ledger length hold".into())}
 let mut used=std::collections::BTreeSet::new();let mut head=genesis;
 for (i,f) in bytes.chunks_exact(72).enumerate(){let seq=u64::from_be_bytes(f[..8].try_into()?);let nonce:[u8;32]=f[8..40].try_into()?;head=nonce_head(head,seq,nonce);if seq!=i as u64+1||nonce==[0;32]||!used.insert(nonce)||f[40..]!=head{return Err("nonce ledger invalid hold".into())}}
 if head!=pin{return Err("nonce ledger rollback hold".into())}Ok(used)
}
fn persist_response(path:&Path,genesis:[u8;32],count:usize,pin:[u8;32],expected:&[u8],presented:&[u8],receipt:&[u8],scratch:&Path)->R<(&'static str,[u8;32])>{
 use std::io::Write;
 if !std::fs::symlink_metadata(path)?.is_file(){return Err("nonregular nonce ledger".into())}
 let mut b=Vec::new();std::fs::File::open(path)?.take(4609).read_to_end(&mut b)?;
 let mut used=recover_nonces(&b,genesis,count,pin)?;
 let decision=consume_response(expected,presented,receipt,&mut used,scratch)?;
 if decision!="RESPONSE_AUTHENTICATED_CUSTODY_UNVERIFIED_HOLD"{return Ok((decision,pin))}
 let nonce:[u8;32]=expected[201..233].try_into()?;let seq=count as u64+1;let head=nonce_head(pin,seq,nonce);
 let mut f=std::fs::OpenOptions::new().append(true).open(path)?;f.write_all(&seq.to_be_bytes())?;f.write_all(&nonce)?;f.write_all(&head)?;f.sync_all()?;Ok((decision,head))
}
#[cfg(test)]mod nonce_ledger_tests{
 use super::*;
 #[test]fn restart(){
 let d=std::path::PathBuf::from(std::env::var("R135_DIR").unwrap());
 // Separate fixture: response test produces its own files before this test is invoked by CI.
 let ch=std::fs::read(d.join("response-challenge.bin")).unwrap();let receipt=std::fs::read(d.join("response-receipt.bin")).unwrap();
 let g:[u8;32]=Sha256::digest(b"R137 nonce genesis").into();let p=d.join("nonce-ledger.bin");std::fs::OpenOptions::new().write(true).create_new(true).open(&p).unwrap();
 let (s,h)=persist_response(&p,g,0,g,&ch,&ch,&receipt,&d).unwrap();assert_eq!(s,"RESPONSE_AUTHENTICATED_CUSTODY_UNVERIFIED_HOLD");
 let b=std::fs::read(&p).unwrap();assert_eq!(b.len(),72);assert_eq!(recover_nonces(&b,g,1,h).unwrap().len(),1);
 assert_eq!(persist_response(&p,g,1,h,&ch,&ch,&receipt,&d).unwrap().0,"REPLAY_HOLD");assert_eq!(std::fs::read(&p).unwrap(),b);
 assert!(recover_nonces(&[],g,1,h).is_err());for i in 0..72{let mut x=b.clone();x[i]^=1;assert!(recover_nonces(&x,g,1,h).is_err());}
 for i in 0..72{assert!(recover_nonces(&b[..i],g,1,h).is_err());}
 std::fs::write(d.join("nonce-head.bin"),h).unwrap();
 }
}

struct NonceWriterGuard{path:std::path::PathBuf}
impl Drop for NonceWriterGuard{fn drop(&mut self){let _=std::fs::remove_file(&self.path);}}
fn acquire_nonce_writer(path:&Path)->R<NonceWriterGuard>{
 let mut name=path.as_os_str().to_os_string();name.push(".writer-lock");let p=std::path::PathBuf::from(name);
 std::fs::OpenOptions::new().write(true).create_new(true).open(&p)?.sync_all()?;
 Ok(NonceWriterGuard{path:p})
}
fn exclusive_response(path:&Path,genesis:[u8;32],count:usize,pin:[u8;32],expected:&[u8],presented:&[u8],receipt:&[u8],scratch:&Path)->R<(&'static str,[u8;32])>{
 let _guard=acquire_nonce_writer(path)?;
 persist_response(path,genesis,count,pin,expected,presented,receipt,scratch)
}
#[cfg(test)]mod exclusive_tests{
 use super::*;
 #[test]fn contention(){
 let d=std::path::PathBuf::from(std::env::var("R135_DIR").unwrap());
 let ch=std::fs::read(d.join("response-challenge.bin")).unwrap();let receipt=std::fs::read(d.join("response-receipt.bin")).unwrap();
 let g:[u8;32]=Sha256::digest(b"R138 exclusive nonce genesis").into();let p=d.join("exclusive-ledger.bin");std::fs::OpenOptions::new().write(true).create_new(true).open(&p).unwrap();
 let guard=acquire_nonce_writer(&p).unwrap();assert!(exclusive_response(&p,g,0,g,&ch,&ch,&receipt,&d).is_err());assert_eq!(std::fs::metadata(&p).unwrap().len(),0);drop(guard);
 let barrier=std::sync::Barrier::new(8);
 let results=std::thread::scope(|s|{let mut handles=Vec::new();for _ in 0..8{let (p,ch,receipt,d,barrier)=(&p,&ch,&receipt,&d,&barrier);handles.push(s.spawn(move||{barrier.wait();exclusive_response(p,g,0,g,ch,ch,receipt,d).ok()}));}handles.into_iter().map(|h|h.join().unwrap()).collect::<Vec<_>>()});
 assert_eq!(results.iter().filter(|r|matches!(r,Some(("RESPONSE_AUTHENTICATED_CUSTODY_UNVERIFIED_HOLD",_)))).count(),1);
 assert_eq!(results.iter().filter(|r|r.is_none()).count(),7);
 let bytes=std::fs::read(&p).unwrap();assert_eq!(bytes.len(),72);let h=bytes[40..72].try_into().unwrap();
 assert_eq!(exclusive_response(&p,g,1,h,&ch,&ch,&receipt,&d).unwrap().0,"REPLAY_HOLD");
 assert!(exclusive_response(&p,g,0,g,&ch,&ch,&receipt,&d).is_err());assert_eq!(std::fs::read(&p).unwrap(),bytes);
 std::fs::write(d.join("exclusive-head.bin"),h).unwrap();
 }
}

fn interrupted_nonce_state(bytes:&[u8],genesis:[u8;32],count:usize,pin:[u8;32],lock_present:bool)->&'static str{
 if count>64||bytes.len()>4608{return "CAPACITY_OR_FRAMING_HOLD"}
 let size=count*72;
 if bytes.len()<size{return "ROLLBACK_OR_TRUNCATION_HOLD"}
 if recover_nonces(&bytes[..size],genesis,count,pin).is_err(){return "PINNED_HISTORY_MISMATCH_HOLD"}
 if bytes.len()==size{return if lock_present{"RETAINED_WRITER_LOCK_HOLD"}else{"PINNED_HISTORY_MATCH_HOLD"}}
 let tail=&bytes[size..];
 if tail.len()<72{return "PARTIAL_APPEND_QUARANTINE_HOLD"}
 if tail.len()!=72{return "UNEXPECTED_SUCCESSION_QUARANTINE_HOLD"}
 let n:[u8;32]=tail[8..40].try_into().unwrap();let h=nonce_head(pin,count as u64+1,n);
 if recover_nonces(bytes,genesis,count+1,h).is_err(){return "INVALID_APPEND_QUARANTINE_HOLD"}
 "COMPLETE_UNPINNED_APPEND_QUARANTINE_HOLD"
}
#[cfg(test)]mod interruption_tests{
 use super::*;
 #[test]fn boundaries(){
 let g:[u8;32]=Sha256::digest(b"R139 interruption genesis").into();
 let n=[19;32];let h=nonce_head(g,1,n);let mut f=1u64.to_be_bytes().to_vec();f.extend(n);f.extend(h);
 for lock in [false,true]{
 assert_eq!(interrupted_nonce_state(&[],g,0,g,lock),if lock{"RETAINED_WRITER_LOCK_HOLD"}else{"PINNED_HISTORY_MATCH_HOLD"});
 for i in 1..72{assert_eq!(interrupted_nonce_state(&f[..i],g,0,g,lock),"PARTIAL_APPEND_QUARANTINE_HOLD");}
 assert_eq!(interrupted_nonce_state(&f,g,0,g,lock),"COMPLETE_UNPINNED_APPEND_QUARANTINE_HOLD");
 assert_eq!(interrupted_nonce_state(&f,g,1,h,lock),if lock{"RETAINED_WRITER_LOCK_HOLD"}else{"PINNED_HISTORY_MATCH_HOLD"});
 for i in 0..72{assert_eq!(interrupted_nonce_state(&f[..i],g,1,h,lock),"ROLLBACK_OR_TRUNCATION_HOLD");let mut x=f.clone();x[i]^=1;assert_eq!(interrupted_nonce_state(&x,g,1,h,lock),"PINNED_HISTORY_MISMATCH_HOLD");assert_eq!(interrupted_nonce_state(&x,g,0,g,lock),"INVALID_APPEND_QUARANTINE_HOLD");}
 let mut x=f.clone();x.extend(&f);assert_eq!(interrupted_nonce_state(&x,g,0,g,lock),"UNEXPECTED_SUCCESSION_QUARANTINE_HOLD");
 assert_eq!(interrupted_nonce_state(&vec![0;4609],g,0,g,lock),"CAPACITY_OR_FRAMING_HOLD");
 }
 }
}

const INTENT_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/NONCE-INTENT/v1\0";
fn intent_digest(b:&[u8])->[u8;32]{let mut h=Sha256::new();h.update(INTENT_DOMAIN);h.update(b);h.finalize().into()}
fn prepare_nonce_intent(bytes:&[u8],genesis:[u8;32],count:usize,pin:[u8;32],expected:&[u8],receipt:&[u8],scratch:&Path)->R<Vec<u8>>{
 let mut used=recover_nonces(bytes,genesis,count,pin)?;
 if consume_response(expected,expected,receipt,&mut used,scratch)?!="RESPONSE_AUTHENTICATED_CUSTODY_UNVERIFIED_HOLD"{return Err("intent authentication hold".into())}
 let nonce:[u8;32]=expected[201..233].try_into()?;let seq=count as u64+1;let head=nonce_head(pin,seq,nonce);
 let mut out=b"R140INT1".to_vec();out.extend(genesis);out.extend(pin);out.extend(seq.to_be_bytes());out.extend(nonce);out.extend(head);out.extend(Sha256::digest(expected));out.extend(Sha256::digest(receipt));let h=intent_digest(&out);out.extend(h);Ok(out)
}
fn inspect_nonce_intent(intent:&[u8],trusted:&[u8],bytes:&[u8],genesis:[u8;32],count:usize,pin:[u8;32])->&'static str{
 if count>=64||intent.len()!=240||intent!=trusted||!intent.starts_with(b"R140INT1")||intent[8..40]!=genesis||intent[40..72]!=pin||intent[72..80]!=(count as u64+1).to_be_bytes()||intent_digest(&intent[..208])!=intent[208..]{return "INTENT_MISMATCH_HOLD"}
 let n:[u8;32]=intent[80..112].try_into().unwrap();let h=nonce_head(pin,count as u64+1,n);
 if intent[112..144]!=h{return "INTENT_SUCCESSOR_MISMATCH_HOLD"}
 let size=count*72;if bytes.len()<size||recover_nonces(&bytes[..size],genesis,count,pin).is_err(){return "INTENT_ANCESTRY_MISMATCH_HOLD"}
 let mut frame=(count as u64+1).to_be_bytes().to_vec();frame.extend(n);frame.extend(h);
 let tail=&bytes[size..];if tail.len()>72||!frame.starts_with(tail){return "INTENT_APPEND_MISMATCH_HOLD"}
 if tail.is_empty(){return "INTENT_PREAPPEND_HOLD"}if tail.len()<72{return "INTENT_PARTIAL_APPEND_HOLD"}
 if recover_nonces(bytes,genesis,count+1,h).is_err(){return "INTENT_APPEND_MISMATCH_HOLD"}
 "INTENT_COMPLETE_UNANCHORED_HOLD"
}
#[cfg(test)]mod intent_tests{
 use super::*;
 #[test]fn intent(){
 let d=std::path::PathBuf::from(std::env::var("R140_DIR").unwrap());let ch=std::fs::read(d.join("response-challenge.bin")).unwrap();let receipt=std::fs::read(d.join("response-receipt.bin")).unwrap();let g:[u8;32]=Sha256::digest(b"R140 intent genesis").into();
 let i=prepare_nonce_intent(&[],g,0,g,&ch,&receipt,&d).unwrap();assert_eq!(i.len(),240);
 let mut f=1u64.to_be_bytes().to_vec();f.extend(&i[80..144]);
 let p=d.join("nonce-intent.bin");use std::io::Write;let mut file=std::fs::OpenOptions::new().write(true).create_new(true).open(&p).unwrap();file.write_all(&i).unwrap();file.sync_all().unwrap();drop(file);assert_eq!(std::fs::read(&p).unwrap(),i);
 assert_eq!(inspect_nonce_intent(&i,&i,&[],g,0,g),"INTENT_PREAPPEND_HOLD");
 for n in 1..72{assert_eq!(inspect_nonce_intent(&i,&i,&f[..n],g,0,g),"INTENT_PARTIAL_APPEND_HOLD");}
 assert_eq!(inspect_nonce_intent(&i,&i,&f,g,0,g),"INTENT_COMPLETE_UNANCHORED_HOLD");
 for n in 0..240{let mut x=i.clone();x[n]^=1;assert_eq!(inspect_nonce_intent(&x,&i,&f,g,0,g),"INTENT_MISMATCH_HOLD");}
 for n in 0..72{let mut x=f.clone();x[n]^=1;assert_eq!(inspect_nonce_intent(&i,&i,&x,g,0,g),"INTENT_APPEND_MISMATCH_HOLD");}
 let mut bad=receipt.clone();bad[107]^=1;assert!(prepare_nonce_intent(&[],g,0,g,&ch,&bad,&d).is_err());
 std::fs::write(d.join("intended-frame.bin"),f).unwrap();
 }
}

fn intent_transaction(path:&Path,intent_path:&Path,genesis:[u8;32],count:usize,pin:[u8;32],ch:&[u8],receipt:&[u8],scratch:&Path)->R<(&'static str,[u8;32])>{
 use std::io::Write;
 let _guard=acquire_nonce_writer(path)?;
 if !std::fs::symlink_metadata(path)?.is_file(){return Err("nonregular ledger hold".into())}
 let mut b=Vec::new();std::fs::File::open(path)?.take(4609).read_to_end(&mut b)?;
 let i=prepare_nonce_intent(&b,genesis,count,pin,ch,receipt,scratch)?;
 let mut f=std::fs::OpenOptions::new().write(true).create_new(true).open(intent_path)?;
 f.write_all(&i)?;f.sync_all()?;drop(f);
 let parent=intent_path.parent().filter(|p|!p.as_os_str().is_empty()).unwrap_or(Path::new("."));
 std::fs::File::open(parent)?.sync_all()?;
 let mut observed=Vec::new();std::fs::File::open(intent_path)?.take(241).read_to_end(&mut observed)?;
 if inspect_nonce_intent(&observed,&i,&b,genesis,count,pin)!="INTENT_PREAPPEND_HOLD"{return Err("intent readback hold".into())}
 let mut frame=(count as u64+1).to_be_bytes().to_vec();frame.extend(&i[80..144]);
 let mut file=std::fs::OpenOptions::new().append(true).open(path)?;file.write_all(&frame)?;file.sync_all()?;drop(file);
 let mut after=Vec::new();std::fs::File::open(path)?.take(4609).read_to_end(&mut after)?;
 if inspect_nonce_intent(&observed,&i,&after,genesis,count,pin)!="INTENT_COMPLETE_UNANCHORED_HOLD"{return Err("postappend quarantine hold".into())}
 Ok(("INTENT_COMPLETE_UNANCHORED_HOLD",i[112..144].try_into()?))
}
#[cfg(test)]mod transaction_tests{
 use super::*;
 #[test]fn integrated(){
 let d=std::path::PathBuf::from(std::env::var("R140_DIR").unwrap());let ch=std::fs::read(d.join("response-challenge.bin")).unwrap();let receipt=std::fs::read(d.join("response-receipt.bin")).unwrap();
 let g:[u8;32]=Sha256::digest(b"R141 transaction genesis").into();let p=d.join("transaction-ledger.bin");let ip=d.join("transaction-intent.bin");std::fs::OpenOptions::new().write(true).create_new(true).open(&p).unwrap();
 let mut bad=receipt.clone();bad[107]^=1;assert!(intent_transaction(&p,&ip,g,0,g,&ch,&bad,&d).is_err());assert!(!ip.exists());assert_eq!(std::fs::metadata(&p).unwrap().len(),0);
 let guard=acquire_nonce_writer(&p).unwrap();assert!(intent_transaction(&p,&ip,g,0,g,&ch,&receipt,&d).is_err());assert!(!ip.exists());drop(guard);
 let (s,h)=intent_transaction(&p,&ip,g,0,g,&ch,&receipt,&d).unwrap();assert_eq!(s,"INTENT_COMPLETE_UNANCHORED_HOLD");
 let b=std::fs::read(&p).unwrap();let i=std::fs::read(&ip).unwrap();assert_eq!(b.len(),72);assert_eq!(i.len(),240);assert_eq!(recover_nonces(&b,g,1,h).unwrap().len(),1);
 assert!(intent_transaction(&p,&ip,g,0,g,&ch,&receipt,&d).is_err());assert!(intent_transaction(&p,&ip,g,1,h,&ch,&receipt,&d).is_err());assert_eq!(std::fs::read(&p).unwrap(),b);assert_eq!(std::fs::read(&ip).unwrap(),i);
 let p2=d.join("transaction-blocked.bin");std::fs::OpenOptions::new().write(true).create_new(true).open(&p2).unwrap();assert!(intent_transaction(&p2,&ip,g,0,g,&ch,&receipt,&d).is_err());assert_eq!(std::fs::metadata(&p2).unwrap().len(),0);
 std::fs::write(d.join("transaction-head.bin"),h).unwrap();
 }
}

const POSTAPPEND_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/POSTAPPEND-RECEIPT/v1\0";
fn postappend_digest(b:&[u8])->[u8;32]{let mut h=Sha256::new();h.update(POSTAPPEND_DOMAIN);h.update(b);h.finalize().into()}
fn postappend_receipt(intent:&[u8],trusted:&[u8],ledger:&[u8],genesis:[u8;32],count:usize,pin:[u8;32],archive:[u8;32])->R<Vec<u8>>{
 if archive==[0;32]||inspect_nonce_intent(intent,trusted,ledger,genesis,count,pin)!="INTENT_COMPLETE_UNANCHORED_HOLD"{return Err("postappend evidence hold".into())}
 let mut out=b"R142PST1".to_vec();out.extend(archive);out.extend(genesis);out.extend(pin);out.extend(((count+1) as u64).to_be_bytes());out.extend(Sha256::digest(intent));out.extend(Sha256::digest(&ledger[count*72..]));out.extend(&intent[112..144]);out.extend(Sha256::digest(ledger));let h=postappend_digest(&out);out.extend(h);Ok(out)
}
fn verify_postappend(receipt:&[u8],intent:&[u8],trusted:&[u8],ledger:&[u8],genesis:[u8;32],count:usize,pin:[u8;32],archive:[u8;32])->R<&'static str>{
 if receipt.len()!=272{return Ok("POSTAPPEND_FRAMING_HOLD")}
 match postappend_receipt(intent,trusted,ledger,genesis,count,pin,archive){Ok(x) if x==receipt=>Ok("POSTAPPEND_OBSERVED_UNANCHORED_HOLD"),_=>Ok("POSTAPPEND_EVIDENCE_MISMATCH_HOLD")}
}
#[cfg(test)]mod postappend_tests{
 use super::*;
 #[test]fn portable(){
 let d=std::path::PathBuf::from(std::env::var("R142_DIR").unwrap());let i=std::fs::read(d.join("transaction-intent.bin")).unwrap();let b=std::fs::read(d.join("transaction-ledger.bin")).unwrap();
 let g:[u8;32]=Sha256::digest(b"R141 transaction genesis").into();let a=unhex("5d2659d154a5782ba99ea248fddf9ef7d62efc475a300b9d33c9e810d1dd1e01");
 let r=postappend_receipt(&i,&i,&b,g,0,g,a).unwrap();assert_eq!(r.len(),272);
 let check=|x:&[u8]|verify_postappend(x,&i,&i,&b,g,0,g,a).unwrap();
 assert_eq!(check(&r),"POSTAPPEND_OBSERVED_UNANCHORED_HOLD");
 for n in 0..272{let mut x=r.clone();x[n]^=1;assert_eq!(check(&x),"POSTAPPEND_EVIDENCE_MISMATCH_HOLD");assert_eq!(check(&r[..n]),"POSTAPPEND_FRAMING_HOLD");}
 for n in 0..240{let mut x=i.clone();x[n]^=1;assert!(postappend_receipt(&x,&i,&b,g,0,g,a).is_err());}
 for n in 0..72{let mut x=b.clone();x[n]^=1;assert!(postappend_receipt(&i,&i,&x,g,0,g,a).is_err());assert!(postappend_receipt(&i,&i,&b[..n],g,0,g,a).is_err());}
 let mut x=r.clone();x[8]^=1;let h=postappend_digest(&x[..240]);x[240..].copy_from_slice(&h);assert_eq!(check(&x),"POSTAPPEND_EVIDENCE_MISMATCH_HOLD");
 assert!(postappend_receipt(&i,&i,&b,g,0,g,[0;32]).is_err());
 std::fs::write(d.join("postappend-receipt.bin"),r).unwrap();
 }
}

const WITNESS_POST_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/POSTAPPEND-WITNESS/v1\0";
fn postappend_witness(receipt:&[u8],intent:&[u8],trusted:&[u8],ledger:&[u8],genesis:[u8;32],count:usize,pin:[u8;32],archive:[u8;32],slot:u8,key:[u8;32],admin:[u8;32])->R<Vec<u8>>{
 if !(1..=3).contains(&slot)||key==[0;32]||admin==[0;32]||verify_postappend(receipt,intent,trusted,ledger,genesis,count,pin,archive)?!="POSTAPPEND_OBSERVED_UNANCHORED_HOLD"{return Err("witness message hold".into())}
 let mut m=b"R143WIT1".to_vec();m.extend(Sha256::digest(receipt));m.extend(archive);m.extend(genesis);m.extend(pin);m.extend(((count+1)as u64).to_be_bytes());m.extend(&intent[112..144]);m.push(slot);m.extend(key);m.extend(admin);
 let mut h=Sha256::new();h.update(WITNESS_POST_DOMAIN);h.update(&m);m.extend(h.finalize());Ok(m)
}
#[cfg(test)]mod post_witness_tests{
 use super::*;
 #[test]fn binding(){
 let d=std::path::PathBuf::from(std::env::var("R142_DIR").unwrap());let i=std::fs::read(d.join("transaction-intent.bin")).unwrap();let b=std::fs::read(d.join("transaction-ledger.bin")).unwrap();
 let g:[u8;32]=Sha256::digest(b"R141 transaction genesis").into();let a=unhex("5d2659d154a5782ba99ea248fddf9ef7d62efc475a300b9d33c9e810d1dd1e01");
 let r=postappend_receipt(&i,&i,&b,g,0,g,a).unwrap();
 let make=|r:&[u8],slot:u8,k:[u8;32],ad:[u8;32]|postappend_witness(r,&i,&i,&b,g,0,g,a,slot,k,ad);
 let mut all=Vec::new();for slot in 1..=3{let m=make(&r,slot,[201;32],[101;32]).unwrap();assert_eq!(m.len(),273);assert!(!all.contains(&m));all.push(m);}
 for slot in [0,4,255]{assert!(make(&r,slot,[201;32],[101;32]).is_err());}
 assert!(make(&r,1,[0;32],[101;32]).is_err());assert!(make(&r,1,[201;32],[0;32]).is_err());
 assert_ne!(all[0],make(&r,1,[202;32],[101;32]).unwrap());assert_ne!(all[0],make(&r,1,[201;32],[102;32]).unwrap());
 for n in 0..272{let mut x=r.clone();x[n]^=1;assert!(make(&x,1,[201;32],[101;32]).is_err());}
 std::fs::write(d.join("postappend-witness.bin"),all.concat()).unwrap();
 }
}

fn verify_three_postappend(receipt:&[u8],intent:&[u8],ledger:&[u8],genesis:[u8;32],pin:[u8;32],archive:[u8;32],cap:&[u8],cg:[u8;32],ct:[u8;32],ca:[u8;32],keys:[[u8;32];3],admins:[[u8;32];3],signed:&[u8],scratch:&Path)->R<&'static str>{
 if signed.len()!=324{return Ok("WITNESS_FRAMING_HOLD")}
 if expanded_provisioning(cap,cg,ct,ca,keys,admins)?!="INDEPENDENT_REVIEW_REQUIRED_HOLD"{return Ok("WITNESS_PROVISIONING_HOLD")}
 for idx in 0..3{
 let m=postappend_witness(receipt,intent,intent,ledger,genesis,0,pin,archive,idx as u8+1,keys[idx],admins[idx])?;
 let r=&signed[idx*108..(idx+1)*108];let key=&r[..44];
 if key[..12]!=[0x30,0x2a,0x30,0x05,0x06,0x03,0x2b,0x65,0x70,0x03,0x21,0x00]||Sha256::digest(key)[..]!=keys[idx]{return Ok("WITNESS_KEY_HOLD")}
 let tmp=scratch.join(format!("r144-{}-{}-{}",std::process::id(),idx,std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)?.as_nanos()));std::fs::create_dir(&tmp)?;
 let valid=(||->R<bool>{std::fs::write(tmp.join("key"),key)?;std::fs::write(tmp.join("sig"),&r[44..])?;std::fs::write(tmp.join("msg"),m)?;
 Ok(std::process::Command::new("openssl").args(["pkeyutl","-verify","-pubin","-keyform","DER","-inkey"]).arg(tmp.join("key")).args(["-rawin","-in"]).arg(tmp.join("msg")).arg("-sigfile").arg(tmp.join("sig")).output()?.status.success())})();std::fs::remove_dir_all(tmp)?;
 if !valid?{return Ok("WITNESS_SIGNATURE_HOLD")}
 }
 Ok("THREE_SIGNATURES_VALID_INDEPENDENT_CUSTODY_HOLD")
}
#[cfg(test)]mod three_post_tests{
 use super::*;
 #[test]fn constitution(){
 let d=std::path::PathBuf::from(std::env::var("R144_DIR").unwrap());
 let cap=std::fs::read(d.join("exclusion-capsule.bin")).unwrap();let cg=cap[48..80].try_into().unwrap();let ct=cap[4976..5008].try_into().unwrap();let ca=unhex("ab783d690847a9800e5a609e2f0011b5b21dc03af94688484a66e394be32c25e");
 let i=std::fs::read(d.join("transaction-intent.bin")).unwrap();let b=std::fs::read(d.join("transaction-ledger.bin")).unwrap();let r=std::fs::read(d.join("postappend-receipt.bin")).unwrap();let g:[u8;32]=Sha256::digest(b"R141 transaction genesis").into();let a=unhex("5d2659d154a5782ba99ea248fddf9ef7d62efc475a300b9d33c9e810d1dd1e01");
 let admins=[[101;32],[102;32],[103;32]];let mut keys=[[0;32];3];let mut signed=Vec::new();let mut messages=Vec::new();
 for idx in 0..3{let tmp=d.join(format!("synthetic-witness-{idx}"));std::fs::create_dir(&tmp).unwrap();let cmd=|args:&[&str]|assert!(std::process::Command::new("openssl").current_dir(&tmp).args(args).output().unwrap().status.success());
 cmd(&["genpkey","-algorithm","ED25519","-out","private.pem"]);cmd(&["pkey","-in","private.pem","-pubout","-outform","DER","-out","key.der"]);let key=std::fs::read(tmp.join("key.der")).unwrap();keys[idx]=Sha256::digest(&key).into();
 let m=postappend_witness(&r,&i,&i,&b,g,0,g,a,idx as u8+1,keys[idx],admins[idx]).unwrap();std::fs::write(tmp.join("msg"),&m).unwrap();cmd(&["pkeyutl","-sign","-inkey","private.pem","-rawin","-in","msg","-out","sig"]);std::fs::remove_file(tmp.join("private.pem")).unwrap();signed.extend(key);signed.extend(std::fs::read(tmp.join("sig")).unwrap());messages.extend(m);std::fs::remove_dir_all(tmp).unwrap();}
 let check=|s:&[u8],k,ad|verify_three_postappend(&r,&i,&b,g,g,a,&cap,cg,ct,ca,k,ad,s,&d).unwrap();
 assert_eq!(check(&signed,keys,admins),"THREE_SIGNATURES_VALID_INDEPENDENT_CUSTODY_HOLD");
 for n in 0..324{assert_eq!(check(&signed[..n],keys,admins),"WITNESS_FRAMING_HOLD");}
 for idx in 0..3{let mut x=signed.clone();x[idx*108+107]^=1;assert_eq!(check(&x,keys,admins),"WITNESS_SIGNATURE_HOLD");let mut x=signed.clone();x[idx*108+43]^=1;assert_eq!(check(&x,keys,admins),"WITNESS_KEY_HOLD");}
 for (x,y) in [(0,1),(0,2),(1,2)]{let mut k=keys;k[y]=k[x];assert_eq!(check(&signed,k,admins),"WITNESS_PROVISIONING_HOLD");let mut ad=admins;ad[y]=ad[x];assert_eq!(check(&signed,keys,ad),"WITNESS_PROVISIONING_HOLD");}
 let (roots,_)=append_exclusion(&cap[48..368],cg,&cap[368..4976]).unwrap();for root in roots{for idx in 0..3{let mut k=keys;k[idx]=root;assert_eq!(check(&signed,k,admins),"WITNESS_PROVISIONING_HOLD");}}
 let mut swapped=signed.clone();swapped[..108].copy_from_slice(&signed[108..216]);swapped[108..216].copy_from_slice(&signed[..108]);assert_eq!(check(&swapped,keys,admins),"WITNESS_KEY_HOLD");
 std::fs::write(d.join("three-signatures.bin"),signed).unwrap();std::fs::write(d.join("three-messages.bin"),messages).unwrap();std::fs::write(d.join("three-fingerprints.bin"),keys.concat()).unwrap();
 }
}

const EXCLUSION_EPOCH2_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/EXCLUSION-EPOCH2/v1\0";
fn epoch2_digest(b:&[u8])->[u8;32]{let mut h=Sha256::new();h.update(EXCLUSION_EPOCH2_DOMAIN);h.update(b);h.finalize().into()}
fn exclusion_epoch2(cap:&[u8],g:[u8;32],t:[u8;32],a:[u8;32],witness_archive:[u8;32],signed:&[u8],fingerprints:&[u8])->R<Vec<u8>>{
 if witness_archive==[0;32]||signed.len()!=324||fingerprints.len()!=96||verify_capsule(cap,g,t,a)?!="CAPSULE_VALID_CUSTODY_UNVERIFIED_HOLD"{return Err("epoch ancestry hold".into())}
 let (mut roots,_)=append_exclusion(&cap[48..368],g,&cap[368..4976])?;
 for idx in 0..3{let key=&signed[idx*108..idx*108+44];let fp:[u8;32]=Sha256::digest(key).into();if key[..12]!=[0x30,0x2a,0x30,0x05,0x06,0x03,0x2b,0x65,0x70,0x03,0x21,0x00]||fp!=fingerprints[idx*32..(idx+1)*32]||fp==[0;32]||roots.contains(&fp){return Err("epoch fingerprint hold".into())}roots.push(fp);}
 let mut out=b"R146EP02".to_vec();out.extend(Sha256::digest(cap));out.extend(t);out.extend(witness_archive);out.extend(Sha256::digest(signed));out.extend(73u64.to_be_bytes());out.extend(76u64.to_be_bytes());out.extend(fingerprints);let h=epoch2_digest(&out);out.extend(h);Ok(out)
}
fn verify_epoch2(epoch:&[u8],cap:&[u8],g:[u8;32],t:[u8;32],a:[u8;32],wa:[u8;32],signed:&[u8],fingerprints:&[u8],pin:[u8;32])->R<&'static str>{
 if epoch.len()!=280||epoch[248..]!=pin||epoch2_digest(&epoch[..248])!=pin{return Ok("EPOCH2_PIN_MISMATCH_HOLD")}
 match exclusion_epoch2(cap,g,t,a,wa,signed,fingerprints){Ok(x)if x==epoch=>Ok("EPOCH2_VALID_CUSTODY_UNVERIFIED_HOLD"),_=>Ok("EPOCH2_ANCESTRY_MISMATCH_HOLD")}
}
#[cfg(test)]mod epoch2_tests{
 use super::*;
 #[test]fn succession(){
 let d=std::path::PathBuf::from(std::env::var("R146_DIR").unwrap());let cap=std::fs::read(d.join("exclusion-capsule.bin")).unwrap();let g=cap[48..80].try_into().unwrap();let t=cap[4976..5008].try_into().unwrap();let a=unhex("ab783d690847a9800e5a609e2f0011b5b21dc03af94688484a66e394be32c25e");let wa=unhex("f373ead7b1b2e03885ba567c1e334a56135970ae8255b36384a205bcc7d91424");
 let s=std::fs::read(d.join("three-signatures.bin")).unwrap();let fp=std::fs::read(d.join("three-fingerprints.bin")).unwrap();
 let e=exclusion_epoch2(&cap,g,t,a,wa,&s,&fp).unwrap();assert_eq!(e.len(),280);let pin=e[248..].try_into().unwrap();
 let check=|x:&[u8]|verify_epoch2(x,&cap,g,t,a,wa,&s,&fp,pin).unwrap();
 assert_eq!(check(&e),"EPOCH2_VALID_CUSTODY_UNVERIFIED_HOLD");
 for n in 0..280{let mut x=e.clone();x[n]^=1;assert_eq!(check(&x),"EPOCH2_PIN_MISMATCH_HOLD");assert_eq!(check(&e[..n]),"EPOCH2_PIN_MISMATCH_HOLD");}
 for n in 0..96{let mut x=fp.clone();x[n]^=1;assert!(exclusion_epoch2(&cap,g,t,a,wa,&s,&x).is_err());}
 let mut x=s.clone();x[108..216].copy_from_slice(&s[..108]);let mut f=fp.clone();f[32..64].copy_from_slice(&fp[..32]);assert!(exclusion_epoch2(&cap,g,t,a,wa,&x,&f).is_err());
 let (mut roots,_)=append_exclusion(&cap[48..368],g,&cap[368..4976]).unwrap();let original=roots.clone();roots.extend(fp.chunks_exact(32).map(|f|<[u8;32]>::try_from(f).unwrap()));assert_eq!(roots.len(),76);assert_eq!(&roots[..73],&original);assert_eq!(roots.iter().collect::<std::collections::BTreeSet<_>>().len(),76);
 std::fs::write(d.join("exclusion-epoch2.bin"),e).unwrap();std::fs::write(d.join("exclusion-epoch2-head.bin"),pin).unwrap();std::fs::write(d.join("exclusion-epoch2-roots.bin"),roots.concat()).unwrap();
 }
}

const EPOCH2_ADMISSION_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/EPOCH2-ADMISSION/v1\0";
fn epoch2_inventory(epoch:&[u8],cap:&[u8],g:[u8;32],t:[u8;32],a:[u8;32],wa:[u8;32],signed:&[u8],fp:&[u8],pin:[u8;32])->R<Vec<[u8;32]>>{
 if verify_epoch2(epoch,cap,g,t,a,wa,signed,fp,pin)?!="EPOCH2_VALID_CUSTODY_UNVERIFIED_HOLD"{return Err("epoch2 inventory hold".into())}
 let (mut roots,_)=append_exclusion(&cap[48..368],g,&cap[368..4976])?;
 roots.extend(fp.chunks_exact(32).map(|f|<[u8;32]>::try_from(f).unwrap()));
 if roots.len()!=76||roots.iter().collect::<std::collections::BTreeSet<_>>().len()!=76{return Err("inventory cardinality hold".into())}Ok(roots)
}
fn epoch2_candidate_challenge(epoch:&[u8],cap:&[u8],g:[u8;32],t:[u8;32],a:[u8;32],wa:[u8;32],signed:&[u8],fp:&[u8],pin:[u8;32],keys:[[u8;32];3],admins:[[u8;32];3],slot:u8,nonce:[u8;32])->R<Vec<u8>>{
 let roots=epoch2_inventory(epoch,cap,g,t,a,wa,signed,fp,pin)?;
 if !(1..=3).contains(&slot)||nonce==[0;32]||keys.iter().any(|k|*k==[0;32]||roots.contains(k))||admins.contains(&[0;32])||keys.iter().collect::<std::collections::BTreeSet<_>>().len()!=3||admins.iter().collect::<std::collections::BTreeSet<_>>().len()!=3{return Err("epoch2 candidate admission hold".into())}
 let mut out=b"R148ADM1".to_vec();out.extend(pin);out.extend(Sha256::digest(epoch));out.extend(Sha256::digest(cap));out.extend(wa);out.extend(keys.concat());out.extend(admins.concat());out.push(slot);out.extend(nonce);let mut h=Sha256::new();h.update(EPOCH2_ADMISSION_DOMAIN);h.update(&out);out.extend(h.finalize());Ok(out)
}
#[cfg(test)]mod epoch2_admission_tests{
 use super::*;
 #[test]fn cross_slot(){
 let d=std::path::PathBuf::from(std::env::var("R148_DIR").unwrap());
 let cap=std::fs::read(d.join("exclusion-capsule.bin")).unwrap();let g=cap[48..80].try_into().unwrap();let t=cap[4976..5008].try_into().unwrap();let a=unhex("ab783d690847a9800e5a609e2f0011b5b21dc03af94688484a66e394be32c25e");let wa=unhex("f373ead7b1b2e03885ba567c1e334a56135970ae8255b36384a205bcc7d91424");
 let s=std::fs::read(d.join("three-signatures.bin")).unwrap();let fp=std::fs::read(d.join("three-fingerprints.bin")).unwrap();let e=std::fs::read(d.join("exclusion-epoch2.bin")).unwrap();let pin=std::fs::read(d.join("exclusion-epoch2-head.bin")).unwrap().try_into().unwrap();
 let roots=epoch2_inventory(&e,&cap,g,t,a,wa,&s,&fp,pin).unwrap();assert_eq!(roots.concat(),std::fs::read(d.join("exclusion-epoch2-roots.bin")).unwrap());
 let keys=[[201;32],[202;32],[203;32]];let admins=[[101;32],[102;32],[103;32]];
 let make=|k,ad,slot,nonce|epoch2_candidate_challenge(&e,&cap,g,t,a,wa,&s,&fp,pin,k,ad,slot,nonce);
 let mut messages=Vec::new();for slot in 1..=3{let m=make(keys,admins,slot,[7;32]).unwrap();assert_eq!(m.len(),393);assert!(!messages.contains(&m));messages.push(m);}
 for root in roots{for idx in 0..3{let mut k=keys;k[idx]=root;assert!(make(k,admins,idx as u8+1,[7;32]).is_err());}}
 for idx in 0..3{let mut k=keys;k[idx]=[0;32];assert!(make(k,admins,idx as u8+1,[7;32]).is_err());let mut ad=admins;ad[idx]=[0;32];assert!(make(keys,ad,idx as u8+1,[7;32]).is_err());}
 for (x,y) in [(0,1),(0,2),(1,2)]{let mut k=keys;k[y]=k[x];assert!(make(k,admins,1,[7;32]).is_err());let mut ad=admins;ad[y]=ad[x];assert!(make(keys,ad,1,[7;32]).is_err());}
 for slot in [0,4,255]{assert!(make(keys,admins,slot,[7;32]).is_err());}assert!(make(keys,admins,1,[0;32]).is_err());assert_ne!(messages[0],make(keys,admins,1,[8;32]).unwrap());
 let mut bad=pin;bad[0]^=1;assert!(epoch2_inventory(&e,&cap,g,t,a,wa,&s,&fp,bad).is_err());
 std::fs::write(d.join("epoch2-admission-challenges.bin"),messages.concat()).unwrap();
 }
}

const EPOCH2_RESPONSE_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/EPOCH2-RESPONSE/v1\0";
fn epoch2_response_message(ch:&[u8])->R<Vec<u8>>{
 if ch.len()!=393||!ch.starts_with(b"R148ADM1")||!(1..=3).contains(&ch[328])||ch[329..361]==[0;32]{return Err("epoch2 challenge framing hold".into())}
 let mut h=Sha256::new();h.update(EPOCH2_ADMISSION_DOMAIN);h.update(&ch[..361]);if h.finalize()[..]!=ch[361..]{return Err("epoch2 challenge digest hold".into())}
 let mut msg=EPOCH2_RESPONSE_DOMAIN.to_vec();msg.extend(ch);Ok(msg)
}
fn consume_epoch2_response(expected:&[u8],presented:&[u8],receipt:&[u8],used:&mut std::collections::BTreeSet<[u8;32]>,scratch:&Path)->R<&'static str>{
 if expected!=presented||receipt.len()!=108{return Ok("EPOCH2_RESPONSE_FRAMING_HOLD")}
 let msg=match epoch2_response_message(expected){Ok(m)=>m,Err(_)=>return Ok("EPOCH2_CHALLENGE_HOLD")};
 let nonce:[u8;32]=expected[329..361].try_into()?;
 if used.contains(&nonce){return Ok("EPOCH2_REPLAY_HOLD")}if used.len()>=64{return Ok("EPOCH2_CAPACITY_HOLD")}
 let slot=expected[328] as usize-1;let key=&receipt[..44];
 if key[..12]!=[0x30,0x2a,0x30,0x05,0x06,0x03,0x2b,0x65,0x70,0x03,0x21,0x00]||Sha256::digest(key)[..]!=expected[136+32*slot..168+32*slot]{return Ok("EPOCH2_KEY_HOLD")}
 let tmp=scratch.join(format!("r150-{}-{}",std::process::id(),std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)?.as_nanos()));std::fs::create_dir(&tmp)?;
 let valid=(||->R<bool>{std::fs::write(tmp.join("key"),key)?;std::fs::write(tmp.join("sig"),&receipt[44..])?;std::fs::write(tmp.join("msg"),msg)?;
 Ok(std::process::Command::new("openssl").args(["pkeyutl","-verify","-pubin","-keyform","DER","-inkey"]).arg(tmp.join("key")).args(["-rawin","-in"]).arg(tmp.join("msg")).arg("-sigfile").arg(tmp.join("sig")).output()?.status.success())})();std::fs::remove_dir_all(tmp)?;
 if !valid?{return Ok("EPOCH2_SIGNATURE_HOLD")}used.insert(nonce);Ok("EPOCH2_RESPONSE_AUTHENTICATED_CUSTODY_UNVERIFIED_HOLD")
}
#[cfg(test)]mod epoch2_response_tests{
 use super::*;
 #[test]fn signed_response(){
 let d=std::path::PathBuf::from(std::env::var("R150_DIR").unwrap());let cap=std::fs::read(d.join("exclusion-capsule.bin")).unwrap();let g=cap[48..80].try_into().unwrap();let t=cap[4976..5008].try_into().unwrap();let a=unhex("ab783d690847a9800e5a609e2f0011b5b21dc03af94688484a66e394be32c25e");let wa=unhex("f373ead7b1b2e03885ba567c1e334a56135970ae8255b36384a205bcc7d91424");
 let s=std::fs::read(d.join("three-signatures.bin")).unwrap();let fp=std::fs::read(d.join("three-fingerprints.bin")).unwrap();let e=std::fs::read(d.join("exclusion-epoch2.bin")).unwrap();let pin=std::fs::read(d.join("exclusion-epoch2-head.bin")).unwrap().try_into().unwrap();
 let tmp=d.join("r150-synthetic");std::fs::create_dir(&tmp).unwrap();let cmd=|args:&[&str]|assert!(std::process::Command::new("openssl").current_dir(&tmp).args(args).output().unwrap().status.success());
 cmd(&["genpkey","-algorithm","ED25519","-out","private.pem"]);cmd(&["pkey","-in","private.pem","-pubout","-outform","DER","-out","key.der"]);let key=std::fs::read(tmp.join("key.der")).unwrap();let keys=[Sha256::digest(&key).into(),[202;32],[203;32]];let admins=[[101;32],[102;32],[103;32]];
 let ch=epoch2_candidate_challenge(&e,&cap,g,t,a,wa,&s,&fp,pin,keys,admins,1,[17;32]).unwrap();
 std::fs::write(tmp.join("msg"),epoch2_response_message(&ch).unwrap()).unwrap();cmd(&["pkeyutl","-sign","-inkey","private.pem","-rawin","-in","msg","-out","sig"]);std::fs::remove_file(tmp.join("private.pem")).unwrap();let mut receipt=key;receipt.extend(std::fs::read(tmp.join("sig")).unwrap());std::fs::remove_dir_all(tmp).unwrap();
 let mut used=std::collections::BTreeSet::new();
 for n in 0..393{let mut x=ch.clone();x[n]^=1;assert_eq!(consume_epoch2_response(&ch,&x,&receipt,&mut used,&d).unwrap(),"EPOCH2_RESPONSE_FRAMING_HOLD");}
 for n in 0..108{assert_eq!(consume_epoch2_response(&ch,&ch,&receipt[..n],&mut used,&d).unwrap(),"EPOCH2_RESPONSE_FRAMING_HOLD");}
 let mut bad=receipt.clone();bad[107]^=1;assert_eq!(consume_epoch2_response(&ch,&ch,&bad,&mut used,&d).unwrap(),"EPOCH2_SIGNATURE_HOLD");
 let other=epoch2_candidate_challenge(&e,&cap,g,t,a,wa,&s,&fp,pin,keys,admins,2,[17;32]).unwrap();assert_eq!(consume_epoch2_response(&other,&other,&receipt,&mut used,&d).unwrap(),"EPOCH2_KEY_HOLD");
 assert!(used.is_empty());assert_eq!(consume_epoch2_response(&ch,&ch,&receipt,&mut used,&d).unwrap(),"EPOCH2_RESPONSE_AUTHENTICATED_CUSTODY_UNVERIFIED_HOLD");assert_eq!(consume_epoch2_response(&ch,&ch,&receipt,&mut used,&d).unwrap(),"EPOCH2_REPLAY_HOLD");assert_eq!(used.len(),1);
 std::fs::write(d.join("epoch2-response-challenge.bin"),ch).unwrap();std::fs::write(d.join("epoch2-response-receipt.bin"),receipt).unwrap();
 }
}

fn epoch2_intent_transaction(path:&Path,ip:&Path,genesis:[u8;32],count:usize,pin:[u8;32],expected:&[u8],presented:&[u8],receipt:&[u8],scratch:&Path)->R<(&'static str,[u8;32])>{
 use std::io::Write;
 let _guard=acquire_nonce_writer(path)?;
 if !std::fs::symlink_metadata(path)?.is_file(){return Err("nonregular ledger hold".into())}
 let mut b=Vec::new();std::fs::File::open(path)?.take(4609).read_to_end(&mut b)?;
 let mut used=recover_nonces(&b,genesis,count,pin)?;
 let status=consume_epoch2_response(expected,presented,receipt,&mut used,scratch)?;
 if status!="EPOCH2_RESPONSE_AUTHENTICATED_CUSTODY_UNVERIFIED_HOLD"{return Ok((status,pin))}
 let nonce:[u8;32]=expected[329..361].try_into()?;let seq=count as u64+1;let head=nonce_head(pin,seq,nonce);
 let mut i=b"R140INT1".to_vec();i.extend(genesis);i.extend(pin);i.extend(seq.to_be_bytes());i.extend(nonce);i.extend(head);i.extend(Sha256::digest(expected));i.extend(Sha256::digest(receipt));let h=intent_digest(&i);i.extend(h);
 let mut f=std::fs::OpenOptions::new().write(true).create_new(true).open(ip)?;f.write_all(&i)?;f.sync_all()?;drop(f);
 std::fs::File::open(ip.parent().filter(|p|!p.as_os_str().is_empty()).unwrap_or(Path::new(".")))?.sync_all()?;
 let mut observed=Vec::new();std::fs::File::open(ip)?.take(241).read_to_end(&mut observed)?;
 if inspect_nonce_intent(&observed,&i,&b,genesis,count,pin)!="INTENT_PREAPPEND_HOLD"{return Err("epoch2 intent readback hold".into())}
 let mut frame=seq.to_be_bytes().to_vec();frame.extend(nonce);frame.extend(head);
 let mut f=std::fs::OpenOptions::new().append(true).open(path)?;f.write_all(&frame)?;f.sync_all()?;drop(f);
 let mut after=Vec::new();std::fs::File::open(path)?.take(4609).read_to_end(&mut after)?;
 if inspect_nonce_intent(&observed,&i,&after,genesis,count,pin)!="INTENT_COMPLETE_UNANCHORED_HOLD"{return Err("epoch2 postappend quarantine hold".into())}
 Ok(("EPOCH2_INTENT_COMPLETE_UNANCHORED_HOLD",head))
}
#[cfg(test)]mod epoch2_persistence_tests{
 use super::*;
 #[test]fn integrate(){
 let d=std::path::PathBuf::from(std::env::var("R150_DIR").unwrap());let ch=std::fs::read(d.join("epoch2-response-challenge.bin")).unwrap();let r=std::fs::read(d.join("epoch2-response-receipt.bin")).unwrap();
 let g:[u8;32]=Sha256::digest(b"R151 epoch2 nonce genesis").into();let p=d.join("epoch2-nonce-ledger.bin");let ip=d.join("epoch2-nonce-intent.bin");std::fs::OpenOptions::new().write(true).create_new(true).open(&p).unwrap();
 let mut bad=r.clone();bad[107]^=1;assert_eq!(epoch2_intent_transaction(&p,&ip,g,0,g,&ch,&ch,&bad,&d).unwrap().0,"EPOCH2_SIGNATURE_HOLD");assert!(!ip.exists());assert_eq!(std::fs::metadata(&p).unwrap().len(),0);
 let (s,h)=epoch2_intent_transaction(&p,&ip,g,0,g,&ch,&ch,&r,&d).unwrap();assert_eq!(s,"EPOCH2_INTENT_COMPLETE_UNANCHORED_HOLD");
 let b=std::fs::read(&p).unwrap();let i=std::fs::read(&ip).unwrap();assert_eq!(b.len(),72);assert_eq!(i.len(),240);assert_eq!(recover_nonces(&b,g,1,h).unwrap().len(),1);
 assert_eq!(epoch2_intent_transaction(&p,&ip,g,1,h,&ch,&ch,&r,&d).unwrap().0,"EPOCH2_REPLAY_HOLD");assert!(epoch2_intent_transaction(&p,&ip,g,0,g,&ch,&ch,&r,&d).is_err());assert_eq!(std::fs::read(&p).unwrap(),b);assert_eq!(std::fs::read(&ip).unwrap(),i);
 std::fs::write(d.join("epoch2-nonce-head.bin"),h).unwrap();
 }
}

#[cfg(test)]mod cross_epoch_tests{
 use super::*;
 #[test]fn conservation(){
 let d=std::path::PathBuf::from(std::env::var("R152_DIR").unwrap());
 let cap=std::fs::read(d.join("exclusion-capsule.bin")).unwrap();let cg=cap[48..80].try_into().unwrap();let ct=cap[4976..5008].try_into().unwrap();let ca=unhex("ab783d690847a9800e5a609e2f0011b5b21dc03af94688484a66e394be32c25e");
 let wa=unhex("f373ead7b1b2e03885ba567c1e334a56135970ae8255b36384a205bcc7d91424");
 let s=std::fs::read(d.join("three-signatures.bin")).unwrap();let fp=std::fs::read(d.join("three-fingerprints.bin")).unwrap();let e=std::fs::read(d.join("exclusion-epoch2.bin")).unwrap();let ep=std::fs::read(d.join("exclusion-epoch2-head.bin")).unwrap().try_into().unwrap();
 let tmp=d.join("cross-epoch-synthetic");std::fs::create_dir(&tmp).unwrap();let cmd=|args:&[&str]|assert!(std::process::Command::new("openssl").current_dir(&tmp).args(args).output().unwrap().status.success());
 cmd(&["genpkey","-algorithm","ED25519","-out","private.pem"]);cmd(&["pkey","-in","private.pem","-pubout","-outform","DER","-out","key.der"]);let key=std::fs::read(tmp.join("key.der")).unwrap();let k:[u8;32]=Sha256::digest(&key).into();
 let sign=|m:Vec<u8>|{std::fs::write(tmp.join("msg"),m).unwrap();cmd(&["pkeyutl","-sign","-inkey","private.pem","-rawin","-in","msg","-out","sig"]);let mut r=key.clone();r.extend(std::fs::read(tmp.join("sig")).unwrap());r};
 let old= custody_challenge(&cap,cg,ct,ca,k,[101;32],1,[17;32]).unwrap();let ro=sign(response_message(&old));
 let old2=custody_challenge(&cap,cg,ct,ca,k,[101;32],1,[18;32]).unwrap();let ro2=sign(response_message(&old2));
 let make=|n|epoch2_candidate_challenge(&e,&cap,cg,ct,ca,wa,&s,&fp,ep,[k,[202;32],[203;32]],[[101;32],[102;32],[103;32]],1,[n;32]).unwrap();
 let new=make(17);let rn=sign(epoch2_response_message(&new).unwrap());let new2=make(18);let rn2=sign(epoch2_response_message(&new2).unwrap());
 std::fs::remove_file(tmp.join("private.pem")).unwrap();std::fs::remove_dir_all(tmp).unwrap();
 let mut empty=std::collections::BTreeSet::new();assert_eq!(consume_epoch2_response(&new,&new,&rn,&mut empty,&d).unwrap(),"EPOCH2_RESPONSE_AUTHENTICATED_CUSTODY_UNVERIFIED_HOLD");empty.clear();assert_eq!(consume_response(&old2,&old2,&ro2,&mut empty,&d).unwrap(),"RESPONSE_AUTHENTICATED_CUSTODY_UNVERIFIED_HOLD");
 let g:[u8;32]=Sha256::digest(b"R152 shared nonce genesis").into();let p=d.join("cross-epoch-ledger.bin");let i1=d.join("cross-epoch-old-intent.bin");let i2=d.join("cross-epoch-new-intent.bin");let blocked=d.join("cross-epoch-blocked-intent.bin");std::fs::OpenOptions::new().write(true).create_new(true).open(&p).unwrap();
 let (_,h1)=intent_transaction(&p,&i1,g,0,g,&old,&ro,&d).unwrap();let b1=std::fs::read(&p).unwrap();assert_eq!(recover_nonces(&b1,g,1,h1).unwrap().len(),1);
 assert_eq!(epoch2_intent_transaction(&p,&blocked,g,1,h1,&new,&new,&rn,&d).unwrap().0,"EPOCH2_REPLAY_HOLD");assert!(!blocked.exists());assert_eq!(std::fs::read(&p).unwrap(),b1);
 let (_,h2)=epoch2_intent_transaction(&p,&i2,g,1,h1,&new2,&new2,&rn2,&d).unwrap();let b2=std::fs::read(&p).unwrap();assert_eq!(b2.len(),144);assert_eq!(&b2[..72],&b1);let mut used=recover_nonces(&b2,g,2,h2).unwrap();assert_eq!(used.len(),2);
 assert_eq!(consume_response(&old2,&old2,&ro2,&mut used,&d).unwrap(),"REPLAY_HOLD");assert!(intent_transaction(&p,&blocked,g,2,h2,&old2,&ro2,&d).is_err());assert!(!blocked.exists());
 assert!(epoch2_intent_transaction(&p,&blocked,g,1,h1,&new2,&new2,&rn2,&d).is_err());assert_eq!(std::fs::read(&p).unwrap(),b2);
 for (name,data) in [("cross-epoch-old-challenge.bin",old),("cross-epoch-old-response.bin",ro),("cross-epoch-old-replay-challenge.bin",old2),("cross-epoch-old-replay-response.bin",ro2),("cross-epoch-new-replay-challenge.bin",new),("cross-epoch-new-replay-response.bin",rn),("cross-epoch-new-challenge.bin",new2),("cross-epoch-new-response.bin",rn2),("cross-epoch-head.bin",h2.to_vec())]{std::fs::write(d.join(name),data).unwrap();}
 }
}

#[cfg(test)]mod shared_capacity_tests{
 use super::*;
 #[test]fn exhaustion(){
 let d=std::path::PathBuf::from(std::env::var("R154_DIR").unwrap());
 let cap=std::fs::read(d.join("exclusion-capsule.bin")).unwrap();let cg=cap[48..80].try_into().unwrap();let ct=cap[4976..5008].try_into().unwrap();let ca=unhex("ab783d690847a9800e5a609e2f0011b5b21dc03af94688484a66e394be32c25e");
 let wa=unhex("f373ead7b1b2e03885ba567c1e334a56135970ae8255b36384a205bcc7d91424");
 let s=std::fs::read(d.join("three-signatures.bin")).unwrap();let fp=std::fs::read(d.join("three-fingerprints.bin")).unwrap();let e=std::fs::read(d.join("exclusion-epoch2.bin")).unwrap();let ep=std::fs::read(d.join("exclusion-epoch2-head.bin")).unwrap().try_into().unwrap();
 let tmp=d.join("capacity-synthetic");std::fs::create_dir(&tmp).unwrap();let cmd=|args:&[&str]|assert!(std::process::Command::new("openssl").current_dir(&tmp).args(args).output().unwrap().status.success());
 cmd(&["genpkey","-algorithm","ED25519","-out","private.pem"]);cmd(&["pkey","-in","private.pem","-pubout","-outform","DER","-out","key.der"]);let key=std::fs::read(tmp.join("key.der")).unwrap();let k:[u8;32]=Sha256::digest(&key).into();
 let make=|n:u8,v:u8|{let ch=if v==1{custody_challenge(&cap,cg,ct,ca,k,[101;32],1,[n;32]).unwrap()}else{epoch2_candidate_challenge(&e,&cap,cg,ct,ca,wa,&s,&fp,ep,[k,[202;32],[203;32]],[[101;32],[102;32],[103;32]],1,[n;32]).unwrap()};let msg=if v==1{response_message(&ch)}else{epoch2_response_message(&ch).unwrap()};std::fs::write(tmp.join("msg"),msg).unwrap();cmd(&["pkeyutl","-sign","-inkey","private.pem","-rawin","-in","msg","-out","sig"]);let mut r=key.clone();r.extend(std::fs::read(tmp.join("sig")).unwrap());(ch,r)};
 let g:[u8;32]=Sha256::digest(b"R154 shared capacity genesis").into();let p=d.join("capacity-ledger.bin");std::fs::OpenOptions::new().write(true).create_new(true).open(&p).unwrap();let mut head=g;let mut prior=Vec::new();
 let evidence=d.join("capacity-evidence");std::fs::create_dir(&evidence).unwrap();
 for n in 1u8..=64{let v=if n%2==1{1}else{2};let (ch,r)=make(n,v);let ip=evidence.join(format!("{n:02}-intent.bin"));let (status,h)=if v==1{intent_transaction(&p,&ip,g,n as usize-1,head,&ch,&r,&d).unwrap()}else{epoch2_intent_transaction(&p,&ip,g,n as usize-1,head,&ch,&ch,&r,&d).unwrap()};assert_eq!(status,if v==1{"INTENT_COMPLETE_UNANCHORED_HOLD"}else{"EPOCH2_INTENT_COMPLETE_UNANCHORED_HOLD"});head=h;
 let b=std::fs::read(&p).unwrap();assert_eq!(b.len(),72*n as usize);assert_eq!(&b[..prior.len()],prior.as_slice());assert_eq!(recover_nonces(&b,g,n as usize,head).unwrap().len(),n as usize);prior=b;
 std::fs::write(evidence.join(format!("{n:02}-challenge.bin")),ch).unwrap();std::fs::write(evidence.join(format!("{n:02}-response.bin")),r).unwrap();}
 let blocked=d.join("capacity-blocked-intent.bin");
 for v in [1,2]{let(ch,r)=make(65,v);let mut fresh=std::collections::BTreeSet::new();assert_eq!(if v==1{consume_response(&ch,&ch,&r,&mut fresh,&d).unwrap()}else{consume_epoch2_response(&ch,&ch,&r,&mut fresh,&d).unwrap()},if v==1{"RESPONSE_AUTHENTICATED_CUSTODY_UNVERIFIED_HOLD"}else{"EPOCH2_RESPONSE_AUTHENTICATED_CUSTODY_UNVERIFIED_HOLD"});let mut used=recover_nonces(&prior,g,64,head).unwrap();assert_eq!(if v==1{consume_response(&ch,&ch,&r,&mut used,&d).unwrap()}else{consume_epoch2_response(&ch,&ch,&r,&mut used,&d).unwrap()},if v==1{"REPLAY_CAPACITY_HOLD"}else{"EPOCH2_CAPACITY_HOLD"});if v==1{assert!(intent_transaction(&p,&blocked,g,64,head,&ch,&r,&d).is_err());}else{assert_eq!(epoch2_intent_transaction(&p,&blocked,g,64,head,&ch,&ch,&r,&d).unwrap().0,"EPOCH2_CAPACITY_HOLD");}assert!(!blocked.exists());assert_eq!(std::fs::read(&p).unwrap(),prior);std::fs::write(evidence.join(format!("overflow-{v}-challenge.bin")),ch).unwrap();std::fs::write(evidence.join(format!("overflow-{v}-response.bin")),r).unwrap();}
 for n in 1u8..=64{for v in [1,2]{let(ch,r)=make(n,v);let mut used=recover_nonces(&prior,g,64,head).unwrap();assert_eq!(if v==1{consume_response(&ch,&ch,&r,&mut used,&d).unwrap()}else{consume_epoch2_response(&ch,&ch,&r,&mut used,&d).unwrap()},if v==1{"REPLAY_HOLD"}else{"EPOCH2_REPLAY_HOLD"});assert_eq!(used.len(),64);}}
 assert_eq!(std::fs::read(&p).unwrap(),prior);assert_eq!(prior.len(),4608);
 std::fs::remove_file(tmp.join("private.pem")).unwrap();std::fs::remove_dir_all(tmp).unwrap();std::fs::write(d.join("capacity-head.bin"),head).unwrap();
 }
}

const NONCE_EPOCH2_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/NONCE-EPOCH2/v1\0";
fn nonce_epoch2_genesis(old:&[u8],genesis:[u8;32],old_pin:[u8;32],archive:[u8;32])->R<[u8;32]>{
 if archive==[0;32]{return Err("archive commitment hold".into())}
 recover_nonces(old,genesis,64,old_pin)?;
 let mut h=Sha256::new();h.update(NONCE_EPOCH2_DOMAIN);h.update(archive);h.update(genesis);h.update(old_pin);h.update(Sha256::digest(old));h.update(64u64.to_be_bytes());h.update(128u64.to_be_bytes());Ok(h.finalize().into())
}
fn recover_nonce_epoch2(old:&[u8],genesis:[u8;32],old_pin:[u8;32],archive:[u8;32],successor:&[u8],count:usize,pin:[u8;32])->R<std::collections::BTreeSet<[u8;32]>>{
 let mut used=recover_nonces(old,genesis,64,old_pin)?;
 let mut head=nonce_epoch2_genesis(old,genesis,old_pin,archive)?;
 if count>64||successor.len()!=count*72{return Err("successor capacity hold".into())}
 for (i,f) in successor.chunks_exact(72).enumerate(){let seq=u64::from_be_bytes(f[..8].try_into()?);let n:[u8;32]=f[8..40].try_into()?;if seq!=65+i as u64||n==[0;32]||!used.insert(n){return Err("successor identity hold".into())}head=nonce_head(head,seq,n);if f[40..]!=head{return Err("successor chain hold".into())}}
 if head!=pin{return Err("successor highwater hold".into())}Ok(used)
}
// Observation-only proposal: no response authentication or filesystem mutation.
fn propose_nonce_epoch2(old:&[u8],genesis:[u8;32],old_pin:[u8;32],archive:[u8;32],successor:&[u8],count:usize,pin:[u8;32],nonce:[u8;32])->R<Vec<u8>>{
 let used=recover_nonce_epoch2(old,genesis,old_pin,archive,successor,count,pin)?;
 if nonce==[0;32]||used.contains(&nonce){return Err("historical nonce hold".into())}if count==64{return Err("successor capacity exhausted hold".into())}
 let seq=65+count as u64;let mut f=seq.to_be_bytes().to_vec();f.extend(nonce);f.extend(nonce_head(pin,seq,nonce));Ok(f)
}
#[cfg(test)]mod nonce_epoch2_tests{
 use super::*;
 #[test]fn conservation(){
 let d=std::path::PathBuf::from(std::env::var("R157_DIR").unwrap());
 let old=std::fs::read(d.join("capacity-ledger.bin")).unwrap();let g:[u8;32]=Sha256::digest(b"R154 shared capacity genesis").into();let old_pin=std::fs::read(d.join("capacity-head.bin")).unwrap().try_into().unwrap();let archive=unhex("4cd2978384015b2aebc2d2ed3ed0a58b115a4591ef24d551580fe20a9d237421");
 let genesis=nonce_epoch2_genesis(&old,g,old_pin,archive).unwrap();let mut h=genesis;let mut b=Vec::new();
 for count in 0..64{for n in 1u8..=64{assert!(propose_nonce_epoch2(&old,g,old_pin,archive,&b,count,h,[n;32]).is_err());}
 let f=propose_nonce_epoch2(&old,g,old_pin,archive,&b,count,h,[(65+count) as u8;32]).unwrap();assert_eq!(f.len(),72);h=f[40..].try_into().unwrap();b.extend(f);assert_eq!(recover_nonce_epoch2(&old,g,old_pin,archive,&b,count+1,h).unwrap().len(),65+count);}
 for n in 1u8..=128{assert!(propose_nonce_epoch2(&old,g,old_pin,archive,&b,64,h,[n;32]).is_err());}
 assert!(propose_nonce_epoch2(&old,g,old_pin,archive,&b,64,h,[129;32]).is_err());
 assert!(recover_nonce_epoch2(&old,g,old_pin,archive,&b[..4536],63,h).is_err());
 assert!(recover_nonce_epoch2(&old,g,old_pin,archive,&b,64,genesis).is_err());
 for i in 0..4608{let mut x=old.clone();x[i]^=1;assert!(recover_nonce_epoch2(&x,g,old_pin,archive,&b,64,h).is_err());}
 for i in 0..4608{let mut x=b.clone();x[i]^=1;assert!(recover_nonce_epoch2(&old,g,old_pin,archive,&x,64,h).is_err());}
 assert_eq!(std::fs::read(d.join("capacity-ledger.bin")).unwrap(),old);
 std::fs::write(d.join("nonce-epoch2-genesis.bin"),genesis).unwrap();std::fs::write(d.join("nonce-epoch2-successor.bin"),b).unwrap();std::fs::write(d.join("nonce-epoch2-head.bin"),h).unwrap();
 }
}

fn authenticated_successor_proposal(old:&[u8],genesis:[u8;32],old_pin:[u8;32],archive:[u8;32],successor:&[u8],count:usize,pin:[u8;32],expected:&[u8],presented:&[u8],receipt:&[u8],scratch:&Path)->R<Vec<u8>>{
 let used=recover_nonce_epoch2(old,genesis,old_pin,archive,successor,count,pin)?;
 if expected!=presented{return Err("successor challenge mismatch hold".into())}
 let (version,nonce)=match expected.len(){265=>(1,<[u8;32]>::try_from(&expected[201..233])?),393=>(2,<[u8;32]>::try_from(&expected[329..361])?),_=>return Err("successor framing hold".into())};
 if nonce==[0;32]||used.contains(&nonce)||count==64{return Err("successor replay or capacity hold".into())}
 // The legacy verifiers have a 64-entry ceiling. Authenticate in a fresh
 // scratch set only after checking the full combined historical inventory.
 let mut local=std::collections::BTreeSet::new();
 let status=if version==1{consume_response(expected,presented,receipt,&mut local,scratch)?}else{consume_epoch2_response(expected,presented,receipt,&mut local,scratch)?};
 let required=if version==1{"RESPONSE_AUTHENTICATED_CUSTODY_UNVERIFIED_HOLD"}else{"EPOCH2_RESPONSE_AUTHENTICATED_CUSTODY_UNVERIFIED_HOLD"};
 if status!=required||local.len()!=1||!local.contains(&nonce){return Err("successor authentication hold".into())}
 propose_nonce_epoch2(old,genesis,old_pin,archive,successor,count,pin,nonce)
}
#[cfg(test)]mod authenticated_successor_tests{
 use super::*;
 #[test]fn admission(){
 let d=std::path::PathBuf::from(std::env::var("R159_DIR").unwrap());let old=std::fs::read(d.join("capacity-ledger.bin")).unwrap();let g:[u8;32]=Sha256::digest(b"R154 shared capacity genesis").into();let op=std::fs::read(d.join("capacity-head.bin")).unwrap().try_into().unwrap();let archive=unhex("4cd2978384015b2aebc2d2ed3ed0a58b115a4591ef24d551580fe20a9d237421");
 let h=nonce_epoch2_genesis(&old,g,op,archive).unwrap();let ev=d.join("capacity-evidence");
 let mut b=Vec::new();let mut head=h;
 for v in [1,2]{let ch=std::fs::read(ev.join(format!("overflow-{v}-challenge.bin"))).unwrap();let r=std::fs::read(ev.join(format!("overflow-{v}-response.bin"))).unwrap();let p=authenticated_successor_proposal(&old,g,op,archive,&[],0,h,&ch,&ch,&r,&d).unwrap();assert_eq!(p.len(),72);assert_eq!(&p[..8],&65u64.to_be_bytes());assert_eq!(&p[8..40],&[65;32]);
 let mut bad=r.clone();bad[107]^=1;assert!(authenticated_successor_proposal(&old,g,op,archive,&[],0,h,&ch,&ch,&bad,&d).is_err());
 let mut badch=ch.clone();badch[0]^=1;assert!(authenticated_successor_proposal(&old,g,op,archive,&[],0,h,&ch,&badch,&r,&d).is_err());
 if v==1{head=p[40..].try_into().unwrap();b=p;}else{assert_eq!(p,b);assert!(authenticated_successor_proposal(&old,g,op,archive,&b,1,head,&ch,&ch,&r,&d).is_err());}}
 for n in 1..=64{let ch=std::fs::read(ev.join(format!("{n:02}-challenge.bin"))).unwrap();let r=std::fs::read(ev.join(format!("{n:02}-response.bin"))).unwrap();assert!(authenticated_successor_proposal(&old,g,op,archive,&[],0,h,&ch,&ch,&r,&d).is_err());}
 assert_eq!(recover_nonce_epoch2(&old,g,op,archive,&b,1,head).unwrap().len(),65);assert_eq!(std::fs::read(d.join("capacity-ledger.bin")).unwrap(),old);
 std::fs::write(d.join("authenticated-successor-proposal.bin"),b).unwrap();
 }
}

const SUCCESSOR_SIGN_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/SUCCESSOR-SIGN/v1\0";
fn successor_signing_message(old:&[u8],genesis:[u8;32],old_pin:[u8;32],archive:[u8;32],successor:&[u8],count:usize,pin:[u8;32],expected:&[u8])->R<Vec<u8>>{
 let used=recover_nonce_epoch2(old,genesis,old_pin,archive,successor,count,pin)?;
 let (v,n)=match expected.len(){265=>(1u8,<[u8;32]>::try_from(&expected[201..233])?),393=>(2u8,<[u8;32]>::try_from(&expected[329..361])?),_=>return Err("successor challenge framing hold".into())};
 if count>=64||n==[0;32]||used.contains(&n){return Err("successor replay or capacity hold".into())}
 let mut m=SUCCESSOR_SIGN_DOMAIN.to_vec();m.extend(nonce_epoch2_genesis(old,genesis,old_pin,archive)?);m.extend(pin);m.extend((65+count as u64).to_be_bytes());m.push(v);m.extend(Sha256::digest(expected));m.extend(n);Ok(m)
}
fn bound_successor_proposal(old:&[u8],genesis:[u8;32],old_pin:[u8;32],archive:[u8;32],successor:&[u8],count:usize,pin:[u8;32],expected:&[u8],presented:&[u8],receipt:&[u8],binding:&[u8],scratch:&Path)->R<Vec<u8>>{
 if binding.len()!=64{return Err("successor binding framing hold".into())}
 let f=authenticated_successor_proposal(old,genesis,old_pin,archive,successor,count,pin,expected,presented,receipt,scratch)?;
 let m=successor_signing_message(old,genesis,old_pin,archive,successor,count,pin,expected)?;
 let tmp=scratch.join(format!("r160-{}-{}",std::process::id(),std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)?.as_nanos()));std::fs::create_dir(&tmp)?;
 let valid=(||->R<bool>{std::fs::write(tmp.join("key"),&receipt[..44])?;std::fs::write(tmp.join("sig"),binding)?;std::fs::write(tmp.join("msg"),m)?;Ok(std::process::Command::new("openssl").args(["pkeyutl","-verify","-pubin","-keyform","DER","-inkey"]).arg(tmp.join("key")).args(["-rawin","-in"]).arg(tmp.join("msg")).arg("-sigfile").arg(tmp.join("sig")).output()?.status.success())})();std::fs::remove_dir_all(tmp)?;
 if !valid?{return Err("successor temporal signature hold".into())}Ok(f)
}
#[cfg(test)]mod successor_binding_tests{
 use super::*;
 #[test]fn binding(){
 let d=std::path::PathBuf::from(std::env::var("R159_DIR").unwrap());let old=std::fs::read(d.join("capacity-ledger.bin")).unwrap();let g:[u8;32]=Sha256::digest(b"R154 shared capacity genesis").into();let op=std::fs::read(d.join("capacity-head.bin")).unwrap().try_into().unwrap();let archive=unhex("4cd2978384015b2aebc2d2ed3ed0a58b115a4591ef24d551580fe20a9d237421");
 let cap=std::fs::read(d.join("exclusion-capsule.bin")).unwrap();let cg=cap[48..80].try_into().unwrap();let ct=cap[4976..5008].try_into().unwrap();let ca=unhex("ab783d690847a9800e5a609e2f0011b5b21dc03af94688484a66e394be32c25e");
 let h=nonce_epoch2_genesis(&old,g,op,archive).unwrap();let tmp=d.join("r160-synthetic");std::fs::create_dir(&tmp).unwrap();let cmd=|args:&[&str]|assert!(std::process::Command::new("openssl").current_dir(&tmp).args(args).output().unwrap().status.success());
 cmd(&["genpkey","-algorithm","ED25519","-out","private.pem"]);cmd(&["pkey","-in","private.pem","-pubout","-outform","DER","-out","key.der"]);let key=std::fs::read(tmp.join("key.der")).unwrap();let k:[u8;32]=Sha256::digest(&key).into();
 let ch=custody_challenge(&cap,cg,ct,ca,k,[101;32],1,[66;32]).unwrap();
 let sign=|m:&[u8]|{std::fs::write(tmp.join("msg"),m).unwrap();cmd(&["pkeyutl","-sign","-inkey","private.pem","-rawin","-in","msg","-out","sig"]);std::fs::read(tmp.join("sig")).unwrap()};
 let mut r=key;r.extend(sign(&response_message(&ch)));let msg=successor_signing_message(&old,g,op,archive,&[],0,h,&ch).unwrap();let sig=sign(&msg);std::fs::remove_file(tmp.join("private.pem")).unwrap();std::fs::remove_dir_all(tmp).unwrap();
 let f=bound_successor_proposal(&old,g,op,archive,&[],0,h,&ch,&ch,&r,&sig,&d).unwrap();assert_eq!(f.len(),72);
 for n in 0..64{let mut x=sig.clone();x[n]^=1;assert!(bound_successor_proposal(&old,g,op,archive,&[],0,h,&ch,&ch,&r,&x,&d).is_err());}
 let other=propose_nonce_epoch2(&old,g,op,archive,&[],0,h,[65;32]).unwrap();let oh=other[40..].try_into().unwrap();assert!(bound_successor_proposal(&old,g,op,archive,&other,1,oh,&ch,&ch,&r,&sig,&d).is_err());
 assert_eq!(std::fs::read(d.join("capacity-ledger.bin")).unwrap(),old);
 for (name,b) in [("bound-challenge.bin",ch),("bound-response.bin",r),("bound-message.bin",msg),("bound-signature.bin",sig),("bound-frame.bin",f)]{std::fs::write(d.join(name),b).unwrap();}
 }
}

const SUCCESSOR_INTENT_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/SUCCESSOR-INTENT/v1\0";
fn successor_read(path:&Path,limit:u64)->R<Vec<u8>>{
 if !std::fs::symlink_metadata(path)?.is_file(){return Err("nonregular successor evidence hold".into())}
 let mut b=Vec::new();std::fs::File::open(path)?.take(limit).read_to_end(&mut b)?;Ok(b)
}
fn bound_successor_transaction(old_path:&Path,path:&Path,ip:&Path,g:[u8;32],op:[u8;32],archive:[u8;32],count:usize,pin:[u8;32],expected:&[u8],presented:&[u8],receipt:&[u8],binding:&[u8],scratch:&Path)->R<(&'static str,[u8;32])>{
 use std::io::Write;
 let _guard=acquire_nonce_writer(path)?;
 let old=successor_read(old_path,4609)?;let before=successor_read(path,4609)?;
 let frame=bound_successor_proposal(&old,g,op,archive,&before,count,pin,expected,presented,receipt,binding,scratch)?;
 let next:[u8;32]=frame[40..].try_into()?;
 let mut i=b"R161INT1".to_vec();i.extend(nonce_epoch2_genesis(&old,g,op,archive)?);i.extend(pin);i.extend(&frame);i.extend(Sha256::digest(expected));i.extend(Sha256::digest(receipt));i.extend(Sha256::digest(binding));let mut h=Sha256::new();h.update(SUCCESSOR_INTENT_DOMAIN);h.update(&i);i.extend(h.finalize());
 let mut f=std::fs::OpenOptions::new().write(true).create_new(true).open(ip)?;f.write_all(&i)?;f.sync_all()?;drop(f);
 std::fs::File::open(ip.parent().filter(|p|!p.as_os_str().is_empty()).unwrap_or(Path::new(".")))?.sync_all()?;
 if successor_read(ip,273)?!=i||successor_read(path,4609)?!=before||successor_read(old_path,4609)?!=old{return Err("successor preappend quarantine hold".into())}
 let mut f=std::fs::OpenOptions::new().append(true).open(path)?;f.write_all(&frame)?;f.sync_all()?;drop(f);
 let after=successor_read(path,4609)?;let mut intended=before;intended.extend(&frame);
 if after!=intended||successor_read(ip,273)?!=i||successor_read(old_path,4609)?!=old{return Err("successor postappend quarantine hold".into())}
 recover_nonce_epoch2(&old,g,op,archive,&after,count+1,next)?;
 Ok(("BOUND_SUCCESSOR_COMPLETE_UNANCHORED_HOLD",next))
}
#[cfg(test)]mod bound_successor_transaction_tests{
 use super::*;
 #[test]fn persistent(){
 let d=std::path::PathBuf::from(std::env::var("R161_DIR").unwrap());let old_path=d.join("capacity-ledger.bin");let old=std::fs::read(&old_path).unwrap();let g:[u8;32]=Sha256::digest(b"R154 shared capacity genesis").into();let op=std::fs::read(d.join("capacity-head.bin")).unwrap().try_into().unwrap();let archive=unhex("4cd2978384015b2aebc2d2ed3ed0a58b115a4591ef24d551580fe20a9d237421");let pin=nonce_epoch2_genesis(&old,g,op,archive).unwrap();
 let ch=std::fs::read(d.join("bound-challenge.bin")).unwrap();let r=std::fs::read(d.join("bound-response.bin")).unwrap();let sig=std::fs::read(d.join("bound-signature.bin")).unwrap();let p=d.join("bound-successor-ledger.bin");let ip=d.join("bound-successor-intent.bin");let blocked=d.join("blocked-successor-intent.bin");
 std::fs::OpenOptions::new().write(true).create_new(true).open(&p).unwrap();let guard=acquire_nonce_writer(&p).unwrap();assert!(bound_successor_transaction(&old_path,&p,&ip,g,op,archive,0,pin,&ch,&ch,&r,&sig,&d).is_err());drop(guard);
 let mut bad=sig.clone();bad[0]^=1;assert!(bound_successor_transaction(&old_path,&p,&ip,g,op,archive,0,pin,&ch,&ch,&r,&bad,&d).is_err());assert!(!ip.exists());assert_eq!(std::fs::metadata(&p).unwrap().len(),0);
 std::fs::write(&blocked,b"retained").unwrap();assert!(bound_successor_transaction(&old_path,&p,&blocked,g,op,archive,0,pin,&ch,&ch,&r,&sig,&d).is_err());assert_eq!(std::fs::read(&blocked).unwrap(),b"retained");assert_eq!(std::fs::metadata(&p).unwrap().len(),0);
 let (status,h)=bound_successor_transaction(&old_path,&p,&ip,g,op,archive,0,pin,&ch,&ch,&r,&sig,&d).unwrap();assert_eq!(status,"BOUND_SUCCESSOR_COMPLETE_UNANCHORED_HOLD");
 let b=std::fs::read(&p).unwrap();let i=std::fs::read(&ip).unwrap();assert_eq!(i.len(),272);assert_eq!(b,std::fs::read(d.join("bound-frame.bin")).unwrap());assert_eq!(recover_nonce_epoch2(&old,g,op,archive,&b,1,h).unwrap().len(),65);
 let replay=d.join("replay-successor-intent.bin");assert!(bound_successor_transaction(&old_path,&p,&replay,g,op,archive,1,h,&ch,&ch,&r,&sig,&d).is_err());assert!(bound_successor_transaction(&old_path,&p,&replay,g,op,archive,0,pin,&ch,&ch,&r,&sig,&d).is_err());assert!(!replay.exists());assert_eq!(std::fs::read(&p).unwrap(),b);assert_eq!(std::fs::read(&ip).unwrap(),i);assert_eq!(std::fs::read(&old_path).unwrap(),old);
 std::fs::write(d.join("bound-successor-head.bin"),h).unwrap();
 }
}

#[cfg(test)]mod multi_protocol_rebinding_tests{
 use super::*;
 #[test]fn successor66(){
 let d=std::path::PathBuf::from(std::env::var("R163_DIR").unwrap());
 let old_path=d.join("capacity-ledger.bin");let old=std::fs::read(&old_path).unwrap();let g:[u8;32]=Sha256::digest(b"R154 shared capacity genesis").into();let op=std::fs::read(d.join("capacity-head.bin")).unwrap().try_into().unwrap();let archive=unhex("4cd2978384015b2aebc2d2ed3ed0a58b115a4591ef24d551580fe20a9d237421");
 let cap=std::fs::read(d.join("exclusion-capsule.bin")).unwrap();let cg=cap[48..80].try_into().unwrap();let ct=cap[4976..5008].try_into().unwrap();let ca=unhex("ab783d690847a9800e5a609e2f0011b5b21dc03af94688484a66e394be32c25e");let wa=unhex("f373ead7b1b2e03885ba567c1e334a56135970ae8255b36384a205bcc7d91424");
 let s=std::fs::read(d.join("three-signatures.bin")).unwrap();let fp=std::fs::read(d.join("three-fingerprints.bin")).unwrap();let e=std::fs::read(d.join("exclusion-epoch2.bin")).unwrap();let ep=std::fs::read(d.join("exclusion-epoch2-head.bin")).unwrap().try_into().unwrap();
 let p=d.join("bound-successor-ledger.bin");let prior=std::fs::read(&p).unwrap();let h1=std::fs::read(d.join("bound-successor-head.bin")).unwrap().try_into().unwrap();let i1=d.join("bound-successor-intent.bin");let retained=std::fs::read(&i1).unwrap();assert_eq!(retained.len(),272);assert_eq!(recover_nonce_epoch2(&old,g,op,archive,&prior,1,h1).unwrap().len(),65);
 let h0=nonce_epoch2_genesis(&old,g,op,archive).unwrap();let tmp=d.join("r163-synthetic");std::fs::create_dir(&tmp).unwrap();let cmd=|args:&[&str]|assert!(std::process::Command::new("openssl").current_dir(&tmp).args(args).output().unwrap().status.success());
 cmd(&["genpkey","-algorithm","ED25519","-out","private.pem"]);cmd(&["pkey","-in","private.pem","-pubout","-outform","DER","-out","key.der"]);let key=std::fs::read(tmp.join("key.der")).unwrap();let k:[u8;32]=Sha256::digest(&key).into();
 let ch=epoch2_candidate_challenge(&e,&cap,cg,ct,ca,wa,&s,&fp,ep,[k,[202;32],[203;32]],[[101;32],[102;32],[103;32]],1,[67;32]).unwrap();
 let sign=|m:&[u8]|{std::fs::write(tmp.join("msg"),m).unwrap();cmd(&["pkeyutl","-sign","-inkey","private.pem","-rawin","-in","msg","-out","sig"]);std::fs::read(tmp.join("sig")).unwrap()};
 let mut r=key;r.extend(sign(&epoch2_response_message(&ch).unwrap()));let stale_msg=successor_signing_message(&old,g,op,archive,&[],0,h0,&ch).unwrap();let stale=sign(&stale_msg);let msg=successor_signing_message(&old,g,op,archive,&prior,1,h1,&ch).unwrap();let sig=sign(&msg);assert_ne!(msg,stale_msg);std::fs::remove_file(tmp.join("private.pem")).unwrap();std::fs::remove_dir_all(tmp).unwrap();
 let i2=d.join("rebound-successor-intent.bin");assert!(bound_successor_transaction(&old_path,&p,&i2,g,op,archive,1,h1,&ch,&ch,&r,&stale,&d).is_err());assert!(!i2.exists());assert_eq!(std::fs::read(&p).unwrap(),prior);
 let (status,h2)=bound_successor_transaction(&old_path,&p,&i2,g,op,archive,1,h1,&ch,&ch,&r,&sig,&d).unwrap();assert_eq!(status,"BOUND_SUCCESSOR_COMPLETE_UNANCHORED_HOLD");assert_ne!(h1,h2);
 let after=std::fs::read(&p).unwrap();assert_eq!(after.len(),144);assert_eq!(&after[..72],prior.as_slice());assert_eq!(&after[72..80],&66u64.to_be_bytes());assert_eq!(recover_nonce_epoch2(&old,g,op,archive,&after,2,h2).unwrap().len(),66);assert_eq!(std::fs::read(&i1).unwrap(),retained);assert_eq!(std::fs::metadata(&i2).unwrap().len(),272);
 let blocked=d.join("rebound-blocked-intent.bin");assert!(bound_successor_transaction(&old_path,&p,&blocked,g,op,archive,2,h2,&ch,&ch,&r,&sig,&d).is_err());assert!(bound_successor_transaction(&old_path,&p,&blocked,g,op,archive,1,h1,&ch,&ch,&r,&sig,&d).is_err());assert!(!blocked.exists());assert_eq!(std::fs::read(&p).unwrap(),after);assert_eq!(std::fs::read(&old_path).unwrap(),old);
 for (name,b) in [("rebound-challenge.bin",ch),("rebound-response.bin",r),("rebound-stale-message.bin",stale_msg),("rebound-stale-signature.bin",stale),("rebound-message.bin",msg),("rebound-signature.bin",sig),("rebound-head.bin",h2.to_vec())]{std::fs::write(d.join(name),b).unwrap();}
 }
}

fn classify_successor_interruption(old:&[u8],g:[u8;32],op:[u8;32],archive:[u8;32],before:&[u8],count:usize,pin:[u8;32],observed:&[u8],intent:&[u8],trusted_intent:&[u8])->R<&'static str>{
 recover_nonce_epoch2(old,g,op,archive,before,count,pin)?;
 if count>=64||intent.len()!=272||intent!=trusted_intent{return Ok("INTENT_UNTRUSTED_HOLD")}
 if &intent[..8]!=b"R161INT1"||intent[8..40]!=nonce_epoch2_genesis(old,g,op,archive)?||intent[40..72]!=pin{return Ok("INTENT_ANCESTRY_HOLD")}
 let mut h=Sha256::new();h.update(SUCCESSOR_INTENT_DOMAIN);h.update(&intent[..240]);if intent[240..]!=h.finalize()[..]{return Ok("INTENT_DIGEST_HOLD")}
 let nonce:[u8;32]=intent[80..112].try_into()?;
 let frame=match propose_nonce_epoch2(old,g,op,archive,before,count,pin,nonce){Ok(f)=>f,Err(_)=>return Ok("INTENT_FRAME_HOLD")};
 if intent[72..144]!=frame{return Ok("INTENT_FRAME_HOLD")}
 if observed.len()<before.len()||!observed.starts_with(before){return Ok("SUCCESSOR_ANCESTRY_HOLD")}
 let tail=&observed[before.len()..];
 if tail.is_empty(){return Ok("SUCCESSOR_PREAPPEND_HOLD")}
 if tail.len()<72&&frame.starts_with(tail){return Ok("SUCCESSOR_PARTIAL_APPEND_HOLD")}
 if tail==frame{let next=frame[40..].try_into()?;recover_nonce_epoch2(old,g,op,archive,observed,count+1,next)?;return Ok("SUCCESSOR_COMPLETE_UNANCHORED_HOLD")}
 Ok("SUCCESSOR_INCONSISTENT_APPEND_HOLD")
}
#[cfg(test)]mod successor_interruption_tests{
 use super::*;
 #[test]fn classify(){
 let d=std::path::PathBuf::from(std::env::var("R165_DIR").unwrap());
 let old=std::fs::read(d.join("capacity-ledger.bin")).unwrap();let g:[u8;32]=Sha256::digest(b"R154 shared capacity genesis").into();let op=std::fs::read(d.join("capacity-head.bin")).unwrap().try_into().unwrap();let archive=unhex("4cd2978384015b2aebc2d2ed3ed0a58b115a4591ef24d551580fe20a9d237421");
 let ledger=std::fs::read(d.join("bound-successor-ledger.bin")).unwrap();let i=std::fs::read(d.join("rebound-successor-intent.bin")).unwrap();let pin=std::fs::read(d.join("bound-successor-head.bin")).unwrap().try_into().unwrap();let before=&ledger[..72];
 let check=|b:&[u8],x:&[u8]|classify_successor_interruption(&old,g,op,archive,before,1,pin,b,x,&i).unwrap();
 assert_eq!(ledger.len(),144);assert_eq!(i.len(),272);
 assert_eq!(check(before,&i),"SUCCESSOR_PREAPPEND_HOLD");
 for n in 1..72{assert_eq!(check(&ledger[..72+n],&i),"SUCCESSOR_PARTIAL_APPEND_HOLD");}
 assert_eq!(check(&ledger,&i),"SUCCESSOR_COMPLETE_UNANCHORED_HOLD");
 for n in 0..272{let mut x=i.clone();x[n]^=1;assert_eq!(check(&ledger,&x),"INTENT_UNTRUSTED_HOLD");}
 for n in 0..272{assert_eq!(check(&ledger,&i[..n]),"INTENT_UNTRUSTED_HOLD");}
 for n in 0..144{let mut x=ledger.clone();x[n]^=1;assert_eq!(check(&x,&i),if n<72{"SUCCESSOR_ANCESTRY_HOLD"}else{"SUCCESSOR_INCONSISTENT_APPEND_HOLD"});}
 for n in 0..72{assert_eq!(check(&ledger[..n],&i),"SUCCESSOR_ANCESTRY_HOLD");}
 let mut extra=ledger.clone();extra.push(0);assert_eq!(check(&extra,&i),"SUCCESSOR_INCONSISTENT_APPEND_HOLD");
 assert_eq!(std::fs::read(d.join("bound-successor-ledger.bin")).unwrap(),ledger);assert_eq!(std::fs::read(d.join("rebound-successor-intent.bin")).unwrap(),i);assert_eq!(std::fs::read(d.join("capacity-ledger.bin")).unwrap(),old);
 }
}

const RECONCILIATION_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/RECONCILIATION/v1\0";
fn reconciliation_receipt(old:&[u8],g:[u8;32],op:[u8;32],archive:[u8;32],before:&[u8],count:usize,pin:[u8;32],observed:&[u8],intent:&[u8],trusted:&[u8],source:[u8;32])->R<Vec<u8>>{
 if source==[0;32]||observed.len()>4609||intent.len()>273||trusted.len()!=272{return Err("reconciliation evidence bounds hold".into())}
 let class=classify_successor_interruption(old,g,op,archive,before,count,pin,observed,intent,trusted)?;
 let code=match class{"INTENT_UNTRUSTED_HOLD"=>1,"INTENT_ANCESTRY_HOLD"=>2,"INTENT_DIGEST_HOLD"=>3,"INTENT_FRAME_HOLD"=>4,"SUCCESSOR_ANCESTRY_HOLD"=>5,"SUCCESSOR_PREAPPEND_HOLD"=>6,"SUCCESSOR_PARTIAL_APPEND_HOLD"=>7,"SUCCESSOR_COMPLETE_UNANCHORED_HOLD"=>8,"SUCCESSOR_INCONSISTENT_APPEND_HOLD"=>9,_=>return Err("unknown classification hold".into())};
 let mut b=b"R167REC1".to_vec();b.extend(source);b.extend(archive);b.extend(nonce_epoch2_genesis(old,g,op,archive)?);b.extend(pin);b.extend((count as u64).to_be_bytes());b.extend(Sha256::digest(old));b.extend(Sha256::digest(before));b.extend(Sha256::digest(trusted));b.extend(Sha256::digest(intent));b.extend(Sha256::digest(observed));b.extend((intent.len() as u64).to_be_bytes());b.extend((observed.len() as u64).to_be_bytes());b.push(code);
 let mut h=Sha256::new();h.update(RECONCILIATION_DOMAIN);h.update(&b);b.extend(h.finalize());Ok(b)
}
fn verify_reconciliation_receipt(receipt:&[u8],old:&[u8],g:[u8;32],op:[u8;32],archive:[u8;32],before:&[u8],count:usize,pin:[u8;32],observed:&[u8],intent:&[u8],trusted:&[u8],source:[u8;32])->R<&'static str>{
 let expected=reconciliation_receipt(old,g,op,archive,before,count,pin,observed,intent,trusted,source)?;
 if receipt!=expected{return Err("reconciliation receipt mismatch hold".into())}Ok("RECONCILIATION_OBSERVED_UNANCHORED_HOLD")
}
#[cfg(test)]mod reconciliation_tests{
 use super::*;
 #[test]fn receipts(){
 let d=std::path::PathBuf::from(std::env::var("R167_DIR").unwrap());let old=std::fs::read(d.join("capacity-ledger.bin")).unwrap();let g:[u8;32]=Sha256::digest(b"R154 shared capacity genesis").into();let op=std::fs::read(d.join("capacity-head.bin")).unwrap().try_into().unwrap();let archive=unhex("4cd2978384015b2aebc2d2ed3ed0a58b115a4591ef24d551580fe20a9d237421");let source:[u8;32]=std::fs::read(d.join("reconciliation-source.bin")).unwrap().try_into().unwrap();
 let ledger=std::fs::read(d.join("bound-successor-ledger.bin")).unwrap();let i=std::fs::read(d.join("rebound-successor-intent.bin")).unwrap();let pin=std::fs::read(d.join("bound-successor-head.bin")).unwrap().try_into().unwrap();let before=&ledger[..72];
 let make=|b:&[u8],x:&[u8]|reconciliation_receipt(&old,g,op,archive,before,1,pin,b,x,&i,source).unwrap();
 let mut all=Vec::new();for n in 0..=72{let b=&ledger[..72+n];let r=make(b,&i);assert_eq!(r.len(),353);assert_eq!(r[320],if n==0{6}else if n==72{8}else{7});assert_eq!(verify_reconciliation_receipt(&r,&old,g,op,archive,before,1,pin,b,&i,&i,source).unwrap(),"RECONCILIATION_OBSERVED_UNANCHORED_HOLD");all.extend(r);}
 let r=make(&ledger,&i);for n in 0..r.len(){let mut x=r.clone();x[n]^=1;assert!(verify_reconciliation_receipt(&x,&old,g,op,archive,before,1,pin,&ledger,&i,&i,source).is_err());}
 for n in 0..r.len(){assert!(verify_reconciliation_receipt(&r[..n],&old,g,op,archive,before,1,pin,&ledger,&i,&i,source).is_err());}
 let mut wrong=source;wrong[0]^=1;assert!(verify_reconciliation_receipt(&r,&old,g,op,archive,before,1,pin,&ledger,&i,&i,wrong).is_err());
 assert!(verify_reconciliation_receipt(&r,&old,g,op,archive,before,1,pin,before,&i,&i,source).is_err());
 let mut bad=i.clone();bad[0]^=1;assert_eq!(make(&ledger,&bad)[320],1);let mut bad=ledger.clone();bad[0]^=1;assert_eq!(make(&bad,&i)[320],5);let mut bad=ledger.clone();bad.push(0);assert_eq!(make(&bad,&i)[320],9);
 assert_eq!(std::fs::read(d.join("capacity-ledger.bin")).unwrap(),old);assert_eq!(std::fs::read(d.join("bound-successor-ledger.bin")).unwrap(),ledger);assert_eq!(std::fs::read(d.join("rebound-successor-intent.bin")).unwrap(),i);
 std::fs::write(d.join("reconciliation-receipts.bin"),all).unwrap();
 }
}

const RECON_WITNESS_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/RECONCILIATION-WITNESS/v1\0";
fn recon_witness_message(corpus:&[u8],source:[u8;32],qualified:[u8;32],corpus_pin:[u8;32],keys:[[u8;32];3],admins:[[u8;32];3],slot:u8)->R<Vec<u8>>{
 if corpus.len()!=25769||source==[0;32]||qualified==[0;32]||<[u8;32]>::from(Sha256::digest(corpus))!=corpus_pin||!(1..=3).contains(&slot){return Err("witness corpus commitment hold".into())}
 for ids in [&keys,&admins]{for i in 0..3{if ids[i]==[0;32]||ids[..i].contains(&ids[i]){return Err("witness identity hold".into())}}}
 for (n,f) in corpus.chunks_exact(353).enumerate(){let mut h=Sha256::new();h.update(RECONCILIATION_DOMAIN);h.update(&f[..321]);if &f[..8]!=b"R167REC1"||f[8..40]!=source||f[320]!=if n==0{6}else if n==72{8}else{7}||f[312..320]!=(72+n as u64).to_be_bytes()||f[321..]!=h.finalize()[..]{return Err("witness receipt structure hold".into())}}
 let mut m=RECON_WITNESS_DOMAIN.to_vec();m.extend(qualified);m.extend(source);m.extend(corpus_pin);m.extend(73u64.to_be_bytes());for k in keys{m.extend(k)}for a in admins{m.extend(a)}m.push(slot);Ok(m)
}
#[cfg(test)]mod recon_witness_tests{
 use super::*;
 #[test]fn messages(){
 let d=std::path::PathBuf::from(std::env::var("R169_DIR").unwrap());
 let corpus=std::fs::read(d.join("reconciliation-receipts.bin")).unwrap();let source=unhex("7b20c33d9cabc0c9f11a23c22282a46432ad9800eb98a0a74ea7916be4f176c5");let qualified=unhex("5a8c8095f723900a1b103af3010f9d8f17505b7f9ceb45823abc66bc212a9b78");let pin:[u8;32]=Sha256::digest(&corpus).into();let keys=[[201;32],[202;32],[203;32]];let admins=[[101;32],[102;32],[103;32]];
 let mut all=Vec::new();for slot in 1..=3{let m=recon_witness_message(&corpus,source,qualified,pin,keys,admins,slot).unwrap();assert_eq!(m.last(),Some(&slot));all.extend(m);}
 for n in 0..corpus.len(){let mut x=corpus.clone();x[n]^=1;assert!(recon_witness_message(&x,source,qualified,pin,keys,admins,1).is_err());}
 for slot in [0,4,255]{assert!(recon_witness_message(&corpus,source,qualified,pin,keys,admins,slot).is_err());}
 for i in 0..3{let mut k=keys;k[i]=[0;32];assert!(recon_witness_message(&corpus,source,qualified,pin,k,admins,1).is_err());let mut a=admins;a[i]=[0;32];assert!(recon_witness_message(&corpus,source,qualified,pin,keys,a,1).is_err());let mut k=keys;k[i]=keys[(i+1)%3];assert!(recon_witness_message(&corpus,source,qualified,pin,k,admins,1).is_err());let mut a=admins;a[i]=admins[(i+1)%3];assert!(recon_witness_message(&corpus,source,qualified,pin,keys,a,1).is_err());}
 assert_eq!(std::fs::read(d.join("reconciliation-receipts.bin")).unwrap(),corpus);
 std::fs::write(d.join("reconciliation-witness-messages.bin"),all).unwrap();
 }
}

fn verify_recon_witnesses(corpus:&[u8],source:[u8;32],qualified:[u8;32],pin:[u8;32],keys:[[u8;32];3],admins:[[u8;32];3],signed:&[u8],scratch:&Path)->R<&'static str>{
 if signed.len()!=324{return Err("witness signature framing hold".into())}
 let tmp=scratch.join(format!("r171-{}-{}",std::process::id(),std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)?.as_nanos()));std::fs::create_dir(&tmp)?;
 let result=(||->R<&'static str>{for i in 0..3{let r=&signed[i*108..(i+1)*108];let key=&r[..44];if key[..12]!=[0x30,0x2a,0x30,0x05,0x06,0x03,0x2b,0x65,0x70,0x03,0x21,0x00]||<[u8;32]>::from(Sha256::digest(key))!=keys[i]{return Err("witness key slot hold".into())}
 let m=recon_witness_message(corpus,source,qualified,pin,keys,admins,(i+1) as u8)?;
 std::fs::write(tmp.join("key"),key)?;std::fs::write(tmp.join("msg"),m)?;std::fs::write(tmp.join("sig"),&r[44..])?;
 if !std::process::Command::new("openssl").args(["pkeyutl","-verify","-pubin","-keyform","DER","-inkey"]).arg(tmp.join("key")).args(["-rawin","-in"]).arg(tmp.join("msg")).arg("-sigfile").arg(tmp.join("sig")).output()?.status.success(){return Err("witness signature hold".into())}}
 Ok("THREE_RECONCILIATION_SIGNATURES_VALID_CUSTODY_HOLD")})();std::fs::remove_dir_all(tmp)?;result
}
#[cfg(test)]mod signed_recon_witness_tests{
 use super::*;
 #[test]fn signatures(){
 let d=std::path::PathBuf::from(std::env::var("R171_DIR").unwrap());let corpus=std::fs::read(d.join("reconciliation-receipts.bin")).unwrap();let source=unhex("7b20c33d9cabc0c9f11a23c22282a46432ad9800eb98a0a74ea7916be4f176c5");let qualified=unhex("5a8c8095f723900a1b103af3010f9d8f17505b7f9ceb45823abc66bc212a9b78");let pin:[u8;32]=Sha256::digest(&corpus).into();let admins=[[101;32],[102;32],[103;32]];
 let tmp=d.join("r171-synthetic");std::fs::create_dir(&tmp).unwrap();let cmd=|args:&[&str]|assert!(std::process::Command::new("openssl").current_dir(&tmp).args(args).output().unwrap().status.success());
 let mut keys=[[0u8;32];3];let mut ders=Vec::new();for i in 0..3{let p=format!("private-{i}.pem");cmd(&["genpkey","-algorithm","ED25519","-out",&p]);cmd(&["pkey","-in",&p,"-pubout","-outform","DER","-out","key.der"]);let der=std::fs::read(tmp.join("key.der")).unwrap();keys[i]=Sha256::digest(&der).into();ders.push(der);}
 let mut signed=Vec::new();let mut messages=Vec::new();for i in 0..3{let m=recon_witness_message(&corpus,source,qualified,pin,keys,admins,(i+1) as u8).unwrap();assert_eq!(m.len(),360);std::fs::write(tmp.join("msg"),&m).unwrap();let p=format!("private-{i}.pem");cmd(&["pkeyutl","-sign","-inkey",&p,"-rawin","-in","msg","-out","sig"]);signed.extend(&ders[i]);signed.extend(std::fs::read(tmp.join("sig")).unwrap());messages.extend(m);std::fs::remove_file(tmp.join(p)).unwrap();}
 std::fs::remove_dir_all(tmp).unwrap();
 let verify=|s:&[u8]|verify_recon_witnesses(&corpus,source,qualified,pin,keys,admins,s,&d);
 assert_eq!(verify(&signed).unwrap(),"THREE_RECONCILIATION_SIGNATURES_VALID_CUSTODY_HOLD");
 for n in 0..324{assert!(verify(&signed[..n]).is_err());}
 for n in 0..324{let mut x=signed.clone();x[n]^=1;assert!(verify(&x).is_err());}
 for i in 0..3{for j in 0..3{if i==j{continue}let mut x=signed.clone();x[i*108..(i+1)*108].copy_from_slice(&signed[j*108..(j+1)*108]);assert!(verify(&x).is_err());let mut x=signed.clone();x[i*108+44..(i+1)*108].copy_from_slice(&signed[j*108+44..(j+1)*108]);assert!(verify(&x).is_err());}}
 assert_eq!(std::fs::read(d.join("reconciliation-receipts.bin")).unwrap(),corpus);
 std::fs::write(d.join("reconciliation-signed-witnesses.bin"),signed).unwrap();std::fs::write(d.join("reconciliation-signed-messages.bin"),messages).unwrap();std::fs::write(d.join("reconciliation-signed-fingerprints.bin"),keys.concat()).unwrap();
 }
}

const RECON_IDENTITY_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/RECONCILIATION-IDENTITIES/v1\0";
fn recon_identity_pin(qualified:[u8;32],source:[u8;32],corpus:[u8;32],keys:[[u8;32];3],admins:[[u8;32];3])->[u8;32]{
 let mut h=Sha256::new();h.update(RECON_IDENTITY_DOMAIN);h.update(qualified);h.update(source);h.update(corpus);for k in keys{h.update(k)}for a in admins{h.update(a)}h.finalize().into()
}
fn verify_pinned_recon_witnesses(corpus:&[u8],source:[u8;32],qualified:[u8;32],pin:[u8;32],keys:[[u8;32];3],admins:[[u8;32];3],signed:&[u8],external:[u8;32],scratch:&Path)->R<&'static str>{
 if external==[0;32]||recon_identity_pin(qualified,source,pin,keys,admins)!=external{return Err("external witness identity commitment mismatch hold".into())}
 verify_recon_witnesses(corpus,source,qualified,pin,keys,admins,signed,scratch)?;
 Ok("PINNED_RECONCILIATION_SIGNATURES_VALID_INDEPENDENT_CUSTODY_HOLD")
}
#[cfg(test)]mod recon_repin_tests{
 use super::*;
 #[test]fn coordinated(){
 let d=std::path::PathBuf::from(std::env::var("R173_DIR").unwrap());let corpus=std::fs::read(d.join("reconciliation-receipts.bin")).unwrap();let source=unhex("7b20c33d9cabc0c9f11a23c22282a46432ad9800eb98a0a74ea7916be4f176c5");let qualified=unhex("5a8c8095f723900a1b103af3010f9d8f17505b7f9ceb45823abc66bc212a9b78");let pin:[u8;32]=Sha256::digest(&corpus).into();let admins=[[101;32],[102;32],[103;32]];
 let signed=std::fs::read(d.join("reconciliation-signed-witnesses.bin")).unwrap();let fp=std::fs::read(d.join("reconciliation-signed-fingerprints.bin")).unwrap();assert_eq!(fp.len(),96);let keys:[[u8;32];3]=std::array::from_fn(|i|fp[i*32..(i+1)*32].try_into().unwrap());
 let fixed=recon_identity_pin(qualified,source,pin,keys,admins);
 let verify=|k,a,s:&[u8],p|verify_pinned_recon_witnesses(&corpus,source,qualified,pin,k,a,s,p,&d);
 assert_eq!(verify(keys,admins,&signed,fixed).unwrap(),"PINNED_RECONCILIATION_SIGNATURES_VALID_INDEPENDENT_CUSTODY_HOLD");
 let tmp=d.join("r173-synthetic");std::fs::create_dir(&tmp).unwrap();let cmd=|args:&[&str]|assert!(std::process::Command::new("openssl").current_dir(&tmp).args(args).output().unwrap().status.success());
 let mut replacement=[[0u8;32];3];let mut ders=Vec::new();
 for i in 0..3{let p=format!("private-{i}.pem");cmd(&["genpkey","-algorithm","ED25519","-out",&p]);cmd(&["pkey","-in",&p,"-pubout","-outform","DER","-out","key.der"]);let der=std::fs::read(tmp.join("key.der")).unwrap();replacement[i]=Sha256::digest(&der).into();assert!(!keys.contains(&replacement[i]));ders.push(der);}
 let changed_admins=[[111;32],[112;32],[113;32]];
 let mut resigned=Vec::new();let mut messages=Vec::new();
 for i in 0..3{let m=recon_witness_message(&corpus,source,qualified,pin,replacement,changed_admins,(i+1) as u8).unwrap();let p=format!("private-{i}.pem");std::fs::write(tmp.join("msg"),&m).unwrap();cmd(&["pkeyutl","-sign","-inkey",&p,"-rawin","-in","msg","-out","sig"]);resigned.extend(&ders[i]);resigned.extend(std::fs::read(tmp.join("sig")).unwrap());messages.extend(m);std::fs::remove_file(tmp.join(p)).unwrap();}
 std::fs::remove_dir_all(tmp).unwrap();
 let repin=recon_identity_pin(qualified,source,pin,replacement,changed_admins);assert_ne!(repin,fixed);
 assert_eq!(verify_recon_witnesses(&corpus,source,qualified,pin,replacement,changed_admins,&resigned,&d).unwrap(),"THREE_RECONCILIATION_SIGNATURES_VALID_CUSTODY_HOLD");
 assert!(verify(replacement,changed_admins,&resigned,fixed).is_err());
 assert_eq!(verify(replacement,changed_admins,&resigned,repin).unwrap(),"PINNED_RECONCILIATION_SIGNATURES_VALID_INDEPENDENT_CUSTODY_HOLD");
 assert!(verify(keys,admins,&signed,repin).is_err());assert!(verify(keys,admins,&signed,[0;32]).is_err());assert!(verify(keys,admins,&resigned,fixed).is_err());assert!(verify(replacement,changed_admins,&signed,repin).is_err());
 for n in 0..32{let mut p=fixed;p[n]^=1;assert!(verify(keys,admins,&signed,p).is_err());}
 assert_eq!(std::fs::read(d.join("reconciliation-receipts.bin")).unwrap(),corpus);assert_eq!(std::fs::read(d.join("reconciliation-signed-witnesses.bin")).unwrap(),signed);
 for (name,b) in [("recon-original-identity-pin.bin",fixed.to_vec()),("recon-replacement-identity-pin.bin",repin.to_vec()),("recon-replacement-witnesses.bin",resigned),("recon-replacement-messages.bin",messages),("recon-replacement-fingerprints.bin",replacement.concat()),("recon-replacement-admins.bin",changed_admins.concat())]{std::fs::write(d.join(name),b).unwrap();}
 }
}

const CUSTODY_ANCHOR_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/RECONCILIATION-ANCHOR/v1\0";
fn portable_recon_anchor(corpus:&[u8],source:[u8;32],qualified:[u8;32],artifact:[u8;32],keys:[[u8;32];3],admins:[[u8;32];3],signed:&[u8],identity:[u8;32],scratch:&Path)->R<Vec<u8>>{
 if artifact==[0;32]||corpus.len()!=25769{return Err("anchor bounds hold".into())}
 let pin:[u8;32]=Sha256::digest(corpus).into();
 verify_pinned_recon_witnesses(corpus,source,qualified,pin,keys,admins,signed,identity,scratch)?;
 let last=&corpus[72*353..];let mut b=b"R175ANC1".to_vec();b.extend(artifact);b.extend(qualified);b.extend(source);b.extend(identity);b.extend(pin);b.extend(Sha256::digest(signed));b.extend(Sha256::digest(last));b.extend(73u64.to_be_bytes());b.extend(66u64.to_be_bytes());b.extend(144u64.to_be_bytes());let mut h=Sha256::new();h.update(CUSTODY_ANCHOR_DOMAIN);h.update(&b);b.extend(h.finalize());Ok(b)
}
fn verify_portable_recon_anchor(anchor:&[u8],external:[u8;32],corpus:&[u8],source:[u8;32],qualified:[u8;32],artifact:[u8;32],keys:[[u8;32];3],admins:[[u8;32];3],signed:&[u8],identity:[u8;32],scratch:&Path)->R<&'static str>{
 if anchor.len()!=288||external==[0;32]||<[u8;32]>::from(Sha256::digest(anchor))!=external{return Err("external anchor commitment mismatch hold".into())}
 if anchor!=portable_recon_anchor(corpus,source,qualified,artifact,keys,admins,signed,identity,scratch)?{return Err("anchor evidence reconstruction mismatch hold".into())}
 Ok("PORTABLE_RECONCILIATION_ANCHOR_VALID_INDEPENDENT_CUSTODY_HOLD")
}
#[cfg(test)]mod portable_recon_anchor_tests{
 use super::*;
 #[test]fn anchors(){
 let d=std::path::PathBuf::from(std::env::var("R175_DIR").unwrap());let corpus=std::fs::read(d.join("reconciliation-receipts.bin")).unwrap();let source=unhex("7b20c33d9cabc0c9f11a23c22282a46432ad9800eb98a0a74ea7916be4f176c5");let qualified=unhex("5a8c8095f723900a1b103af3010f9d8f17505b7f9ceb45823abc66bc212a9b78");let artifact=unhex("b322c8f7867d47ad2c6ab0c65ff249c3bd736a358334fdb17258509e60243f3d");
 let signed=std::fs::read(d.join("reconciliation-signed-witnesses.bin")).unwrap();let replacement=std::fs::read(d.join("recon-replacement-witnesses.bin")).unwrap();let fp=std::fs::read(d.join("reconciliation-signed-fingerprints.bin")).unwrap();let rp=std::fs::read(d.join("recon-replacement-fingerprints.bin")).unwrap();let keys:[[u8;32];3]=std::array::from_fn(|i|fp[i*32..(i+1)*32].try_into().unwrap());let rk:[[u8;32];3]=std::array::from_fn(|i|rp[i*32..(i+1)*32].try_into().unwrap());let admins=[[101;32],[102;32],[103;32]];let ra=[[111;32],[112;32],[113;32]];
 let identity=std::fs::read(d.join("recon-original-identity-pin.bin")).unwrap().try_into().unwrap();let ri=std::fs::read(d.join("recon-replacement-identity-pin.bin")).unwrap().try_into().unwrap();
 let original=portable_recon_anchor(&corpus,source,qualified,artifact,keys,admins,&signed,identity,&d).unwrap();let replaced=portable_recon_anchor(&corpus,source,qualified,artifact,rk,ra,&replacement,ri,&d).unwrap();assert_eq!(original.len(),288);assert_eq!(replaced.len(),288);
 let fixed:[u8;32]=Sha256::digest(&original).into();let repin:[u8;32]=Sha256::digest(&replaced).into();assert_ne!(fixed,repin);
 let check=|b:&[u8],p|verify_portable_recon_anchor(b,p,&corpus,source,qualified,artifact,keys,admins,&signed,identity,&d);
 assert_eq!(check(&original,fixed).unwrap(),"PORTABLE_RECONCILIATION_ANCHOR_VALID_INDEPENDENT_CUSTODY_HOLD");
 for n in 0..288{let mut b=original.clone();b[n]^=1;assert!(check(&b,fixed).is_err());assert!(check(&original[..n],fixed).is_err());}
 for n in 0..32{let mut p=fixed;p[n]^=1;assert!(check(&original,p).is_err());}
 assert!(check(&original,[0;32]).is_err());assert!(check(&replaced,repin).is_err());assert!(check(&replaced,fixed).is_err());
 assert!(verify_portable_recon_anchor(&replaced,fixed,&corpus,source,qualified,artifact,rk,ra,&replacement,ri,&d).is_err());
 assert_eq!(verify_portable_recon_anchor(&replaced,repin,&corpus,source,qualified,artifact,rk,ra,&replacement,ri,&d).unwrap(),"PORTABLE_RECONCILIATION_ANCHOR_VALID_INDEPENDENT_CUSTODY_HOLD");
 let mut forged=original.clone();forged[0]^=1;let forged_pin=Sha256::digest(&forged).into();assert!(check(&forged,forged_pin).is_err());
 assert_eq!(std::fs::read(d.join("reconciliation-receipts.bin")).unwrap(),corpus);assert_eq!(std::fs::read(d.join("reconciliation-signed-witnesses.bin")).unwrap(),signed);
 for (name,b) in [("recon-original-anchor.bin",original),("recon-replacement-anchor.bin",replaced),("recon-original-anchor-pin.bin",fixed.to_vec()),("recon-replacement-anchor-pin.bin",repin.to_vec())]{std::fs::write(d.join(name),b).unwrap();}
 }
}

const ANCHOR_SUCCESSION_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/ANCHOR-SUCCESSION/v1\0";
fn observe_anchor_successor(anchor:&[u8],trusted:[u8;32],qualified_artifact:[u8;32],history:&[u8],new_observation:[u8;32],tick:u64)->R<Vec<u8>>{
 if anchor.len()!=288||&anchor[..8]!=b"R175ANC1"||trusted==[0;32]||<[u8;32]>::from(Sha256::digest(anchor))!=trusted||qualified_artifact==[0;32]||new_observation==[0;32]||history.len()>64*144||history.len()%144!=0{return Err("anchor succession bounds hold".into())}
 let mut h=Sha256::new();h.update(CUSTODY_ANCHOR_DOMAIN);h.update(&anchor[..256]);if anchor[256..]!=h.finalize()[..]{return Err("genesis anchor digest hold".into())}
 let mut prior=trusted;let mut last=u64::from_be_bytes(anchor[240..248].try_into()?);let mut seen=std::collections::BTreeSet::new();seen.insert(<[u8;32]>::from(Sha256::digest(anchor)));
 for f in history.chunks_exact(144){if &f[..8]!=b"R177SUC1"||f[8..40]!=prior||f[40..72]!=qualified_artifact{return Err("successor ancestry hold".into())}let t=u64::from_be_bytes(f[72..80].try_into()?);let obs:[u8;32]=f[80..112].try_into()?;let mut h=Sha256::new();h.update(ANCHOR_SUCCESSION_DOMAIN);h.update(&f[..112]);if t<=last||obs==[0;32]||!seen.insert(obs)||f[112..]!=h.finalize()[..]{return Err("successor history hold".into())}last=t;prior=Sha256::digest(f).into();}
 if history.len()==64*144||tick<=last||seen.contains(&new_observation){return Err("successor regression or replay hold".into())}
 let mut b=b"R177SUC1".to_vec();b.extend(prior);b.extend(qualified_artifact);b.extend(tick.to_be_bytes());b.extend(new_observation);let mut h=Sha256::new();h.update(ANCHOR_SUCCESSION_DOMAIN);h.update(&b);b.extend(h.finalize());Ok(b)
}
fn pinned_anchor_successor(anchor:&[u8],trusted:[u8;32],artifact:[u8;32],history:&[u8],expected_head:[u8;32],expected_count:usize,observation:[u8;32],tick:u64)->R<Vec<u8>>{
 if expected_count>64||history.len()!=expected_count*144{return Err("history count mismatch hold".into())}
 let observed_head:[u8;32]=if history.is_empty(){trusted}else{Sha256::digest(&history[history.len()-144..]).into()};
 if observed_head!=expected_head{return Err("history head mismatch hold".into())}
 observe_anchor_successor(anchor,trusted,artifact,history,observation,tick)
}
#[cfg(test)]mod anchor_succession_tests{
 use super::*;
 #[test]fn monotonic(){
 let d=std::path::PathBuf::from(std::env::var("R177_DIR").unwrap());let anchor=std::fs::read(d.join("recon-original-anchor.bin")).unwrap();let trusted=std::fs::read(d.join("recon-original-anchor-pin.bin")).unwrap().try_into().unwrap();let replacement=std::fs::read(d.join("recon-replacement-anchor.bin")).unwrap();let artifact=unhex("10505d06d84255af7619960aa3797d4e6c3b543dc5b92a4c606fe83cedbdf8bc");
 let mut history=Vec::new();let mut head=trusted;
 for n in 1..=64u64{let obs:[u8;32]=Sha256::digest(n.to_be_bytes()).into();let f=pinned_anchor_successor(&anchor,trusted,artifact,&history,head,(n-1) as usize,obs,66+n).unwrap();assert_eq!(f.len(),144);head=Sha256::digest(&f).into();history.extend(f);}
 let before=history.clone();let obs:[u8;32]=Sha256::digest(b"fresh").into();
 assert!(pinned_anchor_successor(&anchor,trusted,artifact,&history,head,64,obs,131).is_err());
 let partial=&history[..63*144];let ph=Sha256::digest(&partial[62*144..]).into();
 assert!(pinned_anchor_successor(&anchor,trusted,artifact,partial,head,64,obs,131).is_err());
 assert!(pinned_anchor_successor(&anchor,trusted,artifact,partial,head,63,obs,131).is_err());
 for tick in [0,65,66,129]{assert!(pinned_anchor_successor(&anchor,trusted,artifact,partial,ph,63,obs,tick).is_err());}
 for n in 1..=63u64{let o=Sha256::digest(n.to_be_bytes()).into();assert!(pinned_anchor_successor(&anchor,trusted,artifact,partial,ph,63,o,130).is_err());}
 for n in 0..partial.len(){let mut x=partial.to_vec();x[n]^=1;assert!(pinned_anchor_successor(&anchor,trusted,artifact,&x,ph,63,obs,130).is_err());}
 assert!(pinned_anchor_successor(&replacement,trusted,artifact,&[],trusted,0,obs,67).is_err());
 assert!(pinned_anchor_successor(&anchor,trusted,artifact,&[],trusted,0,[0;32],67).is_err());
 assert_eq!(history,before);assert_eq!(std::fs::read(d.join("recon-original-anchor.bin")).unwrap(),anchor);
 std::fs::write(d.join("anchor-succession.bin"),history).unwrap();std::fs::write(d.join("anchor-succession-head.bin"),head).unwrap();
 }
}

const TERMINAL_CHECKPOINT_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/ANCHOR-TERMINAL/v1\0";
fn terminal_anchor_checkpoint(anchor:&[u8],trusted:[u8;32],artifact:[u8;32],qualified:[u8;32],history:&[u8],head:[u8;32])->R<Vec<u8>>{
 if anchor.len()!=288||history.len()!=9216||qualified==[0;32]||head==[0;32]{return Err("terminal checkpoint bounds hold".into())}
 let prefix=&history[..9072];let prior:[u8;32]=Sha256::digest(&prefix[8928..]).into();let last=&history[9072..];let tick=u64::from_be_bytes(last[72..80].try_into()?);let obs:[u8;32]=last[80..112].try_into()?;
 let expected=pinned_anchor_successor(anchor,trusted,artifact,prefix,prior,63,obs,tick)?;
 if last!=expected||<[u8;32]>::from(Sha256::digest(last))!=head{return Err("terminal history mismatch hold".into())}
 let mut b=b"R179CHK1".to_vec();b.extend(trusted);b.extend(artifact);b.extend(qualified);b.extend(Sha256::digest(history));b.extend(head);b.extend(64u64.to_be_bytes());b.extend(tick.to_be_bytes());b.extend(9216u64.to_be_bytes());let mut h=Sha256::new();h.update(TERMINAL_CHECKPOINT_DOMAIN);h.update(&b);b.extend(h.finalize());Ok(b)
}
fn verify_terminal_anchor_checkpoint(checkpoint:&[u8],external:[u8;32],anchor:&[u8],trusted:[u8;32],artifact:[u8;32],qualified:[u8;32],history:&[u8],head:[u8;32])->R<&'static str>{
 if checkpoint.len()!=224||external==[0;32]||<[u8;32]>::from(Sha256::digest(checkpoint))!=external{return Err("terminal external pin mismatch hold".into())}
 if checkpoint!=terminal_anchor_checkpoint(anchor,trusted,artifact,qualified,history,head)?{return Err("terminal reconstruction mismatch hold".into())}
 Ok("TERMINAL_ANCHOR_CHECKPOINT_VALID_INDEPENDENT_CUSTODY_HOLD")
}
#[cfg(test)]mod terminal_checkpoint_tests{
 use super::*;
 #[test]fn terminal(){
 let d=std::path::PathBuf::from(std::env::var("R179_DIR").unwrap());let anchor=std::fs::read(d.join("recon-original-anchor.bin")).unwrap();let trusted=std::fs::read(d.join("recon-original-anchor-pin.bin")).unwrap().try_into().unwrap();let history=std::fs::read(d.join("anchor-succession.bin")).unwrap();let head=std::fs::read(d.join("anchor-succession-head.bin")).unwrap().try_into().unwrap();
 let artifact=unhex("10505d06d84255af7619960aa3797d4e6c3b543dc5b92a4c606fe83cedbdf8bc");let qualified=unhex("a782dc0f20e466bd506829f77cb10628cf9f070df14e3fa0a7c8bb754d7eec61");
 let c=terminal_anchor_checkpoint(&anchor,trusted,artifact,qualified,&history,head).unwrap();assert_eq!(c.len(),224);assert_eq!(&c[176..184],&130u64.to_be_bytes());let pin=Sha256::digest(&c).into();
 let verify=|x:&[u8],p|verify_terminal_anchor_checkpoint(x,p,&anchor,trusted,artifact,qualified,&history,head);
 assert_eq!(verify(&c,pin).unwrap(),"TERMINAL_ANCHOR_CHECKPOINT_VALID_INDEPENDENT_CUSTODY_HOLD");
 for n in 0..224{let mut x=c.clone();x[n]^=1;assert!(verify(&x,pin).is_err());assert!(verify(&c[..n],pin).is_err());}
 for n in 0..32{let mut p:[u8;32]=pin;p[n]^=1;assert!(verify(&c,p).is_err());}
 for n in 0..history.len(){let mut x=history.clone();x[n]^=1;assert!(terminal_anchor_checkpoint(&anchor,trusted,artifact,qualified,&x,head).is_err());}
 assert!(terminal_anchor_checkpoint(&anchor,trusted,artifact,qualified,&history[..9072],head).is_err());assert!(terminal_anchor_checkpoint(&anchor,trusted,artifact,qualified,&history,[0;32]).is_err());assert!(terminal_anchor_checkpoint(&anchor,trusted,artifact,[0;32],&history,head).is_err());assert!(verify(&c,[0;32]).is_err());
 let mut x=c.clone();x[0]^=1;assert!(verify(&x,Sha256::digest(&x).into()).is_err());
 assert_eq!(std::fs::read(d.join("anchor-succession.bin")).unwrap(),history);assert_eq!(std::fs::read(d.join("recon-original-anchor.bin")).unwrap(),anchor);
 std::fs::write(d.join("terminal-anchor-checkpoint.bin"),c).unwrap();std::fs::write(d.join("terminal-anchor-checkpoint-pin.bin"),pin).unwrap();
 }
}

const SECOND_ANCHOR_EPOCH_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/ANCHOR-EPOCH2/v1\0";
fn second_anchor_epoch(checkpoint:&[u8],external:[u8;32],anchor:&[u8],trusted:[u8;32],artifact:[u8;32],qualified:[u8;32],history:&[u8],head:[u8;32],terminal_artifact:[u8;32])->R<Vec<u8>>{
 if terminal_artifact==[0;32]{return Err("terminal artifact commitment hold".into())}
 verify_terminal_anchor_checkpoint(checkpoint,external,anchor,trusted,artifact,qualified,history,head)?;
 let tick=u64::from_be_bytes(checkpoint[176..184].try_into()?);
 if tick==u64::MAX{return Err("temporal capacity exhausted hold".into())}
 let mut b=b"R181EPC2".to_vec();b.extend(external);b.extend(terminal_artifact);b.extend(trusted);b.extend(head);b.extend(Sha256::digest(history));b.extend(64u64.to_be_bytes());b.extend(tick.to_be_bytes());b.extend(64u64.to_be_bytes());let mut h=Sha256::new();h.update(SECOND_ANCHOR_EPOCH_DOMAIN);h.update(&b);b.extend(h.finalize());Ok(b)
}
fn observe_second_epoch(epoch:&[u8],epoch_pin:[u8;32],checkpoint:&[u8],external:[u8;32],anchor:&[u8],trusted:[u8;32],artifact:[u8;32],qualified:[u8;32],history:&[u8],head:[u8;32],terminal_artifact:[u8;32],obs:[u8;32],tick:u64)->R<Vec<u8>>{
 if epoch.len()!=224||epoch_pin==[0;32]||<[u8;32]>::from(Sha256::digest(epoch))!=epoch_pin||epoch!=second_anchor_epoch(checkpoint,external,anchor,trusted,artifact,qualified,history,head,terminal_artifact)?{return Err("second epoch genesis hold".into())}
 let last=u64::from_be_bytes(checkpoint[176..184].try_into()?);
 if obs==[0;32]||obs==trusted||obs==external||obs==epoch_pin||tick<=last||history.chunks_exact(144).any(|f|f[80..112]==obs){return Err("cross epoch replay or regression hold".into())}
 let mut b=b"R181SUC2".to_vec();b.extend(epoch_pin);b.extend(terminal_artifact);b.extend(tick.to_be_bytes());b.extend(obs);let mut h=Sha256::new();h.update(b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/ANCHOR-EPOCH2-SUCCESSOR/v1\0");h.update(&b);b.extend(h.finalize());Ok(b)
}
#[cfg(test)]mod second_anchor_epoch_tests{
 use super::*;
 #[test]fn inherit(){
 let d=std::path::PathBuf::from(std::env::var("R181_DIR").unwrap());let anchor=std::fs::read(d.join("recon-original-anchor.bin")).unwrap();let trusted=std::fs::read(d.join("recon-original-anchor-pin.bin")).unwrap().try_into().unwrap();let history=std::fs::read(d.join("anchor-succession.bin")).unwrap();let head=std::fs::read(d.join("anchor-succession-head.bin")).unwrap().try_into().unwrap();let checkpoint=std::fs::read(d.join("terminal-anchor-checkpoint.bin")).unwrap();let external=std::fs::read(d.join("terminal-anchor-checkpoint-pin.bin")).unwrap().try_into().unwrap();
 let artifact=unhex("10505d06d84255af7619960aa3797d4e6c3b543dc5b92a4c606fe83cedbdf8bc");let qualified=unhex("a782dc0f20e466bd506829f77cb10628cf9f070df14e3fa0a7c8bb754d7eec61");let terminal_artifact=unhex("54cda5e464ab483a70f635806e960f012fd5eb64dda58220d9ee9cd555d2e388");
 let e=second_anchor_epoch(&checkpoint,external,&anchor,trusted,artifact,qualified,&history,head,terminal_artifact).unwrap();assert_eq!(e.len(),224);let pin:[u8;32]=Sha256::digest(&e).into();
 let propose=|ep:&[u8],p,o,t|observe_second_epoch(ep,p,&checkpoint,external,&anchor,trusted,artifact,qualified,&history,head,terminal_artifact,o,t);
 let fresh:[u8;32]=Sha256::digest(b"R181 first second epoch observation").into();let f=propose(&e,pin,fresh,131).unwrap();assert_eq!(f.len(),144);
 for h in history.chunks_exact(144){assert!(propose(&e,pin,h[80..112].try_into().unwrap(),131).is_err());}
 for t in [0,66,129,130]{assert!(propose(&e,pin,fresh,t).is_err());}
 for o in [[0;32],trusted,external,pin]{assert!(propose(&e,pin,o,131).is_err());}
 for n in 0..224{let mut x=e.clone();x[n]^=1;assert!(propose(&x,pin,fresh,131).is_err());assert!(propose(&e[..n],pin,fresh,131).is_err());}
 for n in 0..32{let mut p=pin;p[n]^=1;assert!(propose(&e,p,fresh,131).is_err());}
 let mut x=e.clone();x[0]^=1;assert!(propose(&x,Sha256::digest(&x).into(),fresh,131).is_err());
 assert_eq!(std::fs::read(d.join("anchor-succession.bin")).unwrap(),history);assert_eq!(std::fs::read(d.join("terminal-anchor-checkpoint.bin")).unwrap(),checkpoint);
 std::fs::write(d.join("second-anchor-epoch.bin"),e).unwrap();std::fs::write(d.join("second-anchor-epoch-pin.bin"),pin).unwrap();std::fs::write(d.join("second-anchor-first-proposal.bin"),f).unwrap();
 }
}

const EPOCH2_SUCCESSOR_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/ANCHOR-EPOCH2-SUCCESSOR/v1\0";
fn unified_epoch2_proposal(epoch:&[u8],epoch_pin:[u8;32],checkpoint:&[u8],external:[u8;32],anchor:&[u8],trusted:[u8;32],artifact:[u8;32],qualified:[u8;32],history:&[u8],head:[u8;32],terminal_artifact:[u8;32],second:&[u8],expected_count:usize,expected_head:[u8;32],obs:[u8;32],tick:u64)->R<Vec<u8>>{
 if expected_count>64||second.len()!=expected_count*144{return Err("second epoch inventory hold".into())}
 // Validate genesis and inherited epoch even when the new epoch is empty.
 if epoch.len()!=224||epoch_pin==[0;32]||<[u8;32]>::from(Sha256::digest(epoch))!=epoch_pin||epoch!=second_anchor_epoch(checkpoint,external,anchor,trusted,artifact,qualified,history,head,terminal_artifact)?{return Err("second epoch genesis hold".into())}
 let mut used=std::collections::BTreeSet::new();for x in [trusted,external,epoch_pin,[0;32]]{used.insert(x);}
 for f in history.chunks_exact(144){used.insert(f[80..112].try_into().unwrap());}
 let mut prior=epoch_pin;let mut last=u64::from_be_bytes(checkpoint[176..184].try_into()?);
 for f in second.chunks_exact(144){let t=u64::from_be_bytes(f[72..80].try_into()?);let o:[u8;32]=f[80..112].try_into()?;let mut h=Sha256::new();h.update(EPOCH2_SUCCESSOR_DOMAIN);h.update(&f[..112]);if &f[..8]!=b"R181SUC2"||f[8..40]!=prior||f[40..72]!=terminal_artifact||t<=last||!used.insert(o)||f[112..]!=h.finalize()[..]{return Err("second epoch ancestry hold".into())}prior=Sha256::digest(f).into();last=t;}
 if prior!=expected_head||expected_count==64||tick<=last||used.contains(&obs){return Err("second epoch highwater replay or capacity hold".into())}
 let mut b=b"R181SUC2".to_vec();b.extend(prior);b.extend(terminal_artifact);b.extend(tick.to_be_bytes());b.extend(obs);let mut h=Sha256::new();h.update(EPOCH2_SUCCESSOR_DOMAIN);h.update(&b);b.extend(h.finalize());Ok(b)
}
#[cfg(test)]mod unified_epoch2_tests{
 use super::*;
 #[test]fn inventory(){
 let d=std::path::PathBuf::from(std::env::var("R183_DIR").unwrap());let read=|n:&str|std::fs::read(d.join(n)).unwrap();
 let anchor=read("recon-original-anchor.bin");let trusted=read("recon-original-anchor-pin.bin").try_into().unwrap();let history=read("anchor-succession.bin");let head=read("anchor-succession-head.bin").try_into().unwrap();let checkpoint=read("terminal-anchor-checkpoint.bin");let external=read("terminal-anchor-checkpoint-pin.bin").try_into().unwrap();let epoch=read("second-anchor-epoch.bin");let ep=read("second-anchor-epoch-pin.bin").try_into().unwrap();
 let artifact=unhex("10505d06d84255af7619960aa3797d4e6c3b543dc5b92a4c606fe83cedbdf8bc");let qualified=unhex("a782dc0f20e466bd506829f77cb10628cf9f070df14e3fa0a7c8bb754d7eec61");let terminal=unhex("54cda5e464ab483a70f635806e960f012fd5eb64dda58220d9ee9cd555d2e388");
 let p=|s:&[u8],c,h,o,t|unified_epoch2_proposal(&epoch,ep,&checkpoint,external,&anchor,trusted,artifact,qualified,&history,head,terminal,s,c,h,o,t);
 let mut second=Vec::new();let mut sh=ep;
 for n in 1..=64u64{let o=if n==1{Sha256::digest(b"R181 first second epoch observation").into()}else{Sha256::digest([b"R183 second epoch ".as_slice(),&n.to_be_bytes()].concat()).into()};let f=p(&second,(n-1)as usize,sh,o,130+n).unwrap();assert_eq!(f.len(),144);if n==1{assert_eq!(f,read("second-anchor-first-proposal.bin"));}sh=Sha256::digest(&f).into();second.extend(f);}
 let fresh=Sha256::digest(b"R183 fresh").into();let partial=&second[..9072];let ph=Sha256::digest(&partial[8928..]).into();
 assert!(p(&second,64,sh,fresh,195).is_err());assert!(p(partial,64,sh,fresh,195).is_err());assert!(p(partial,63,sh,fresh,195).is_err());
 for f in history.chunks_exact(144).chain(partial.chunks_exact(144)){assert!(p(partial,63,ph,f[80..112].try_into().unwrap(),194).is_err());}
 for t in [0,130,192,193]{assert!(p(partial,63,ph,fresh,t).is_err());}
 for o in [[0;32],trusted,external,ep]{assert!(p(partial,63,ph,o,194).is_err());}
 for n in 0..partial.len(){let mut x=partial.to_vec();x[n]^=1;assert!(p(&x,63,ph,fresh,194).is_err());}
 assert_eq!(read("anchor-succession.bin"),history);assert_eq!(read("second-anchor-epoch.bin"),epoch);
 std::fs::write(d.join("second-anchor-history.bin"),second).unwrap();std::fs::write(d.join("second-anchor-history-head.bin"),sh).unwrap();
 }
}

const DUAL_TERMINAL_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/DUAL-TERMINAL/v1\0";
fn dual_terminal_checkpoint(epoch:&[u8],ep:[u8;32],checkpoint:&[u8],external:[u8;32],anchor:&[u8],trusted:[u8;32],artifact:[u8;32],qualified:[u8;32],history:&[u8],head:[u8;32],terminal:[u8;32],second:&[u8],sh:[u8;32],dual_artifact:[u8;32])->R<Vec<u8>>{
 if second.len()!=9216||sh==[0;32]||dual_artifact==[0;32]{return Err("dual terminal bounds hold".into())}
 let prefix=&second[..9072];let prior:[u8;32]=Sha256::digest(&prefix[8928..]).into();let last=&second[9072..];let tick=u64::from_be_bytes(last[72..80].try_into()?);let obs:[u8;32]=last[80..112].try_into()?;
 let expected=unified_epoch2_proposal(epoch,ep,checkpoint,external,anchor,trusted,artifact,qualified,history,head,terminal,prefix,63,prior,obs,tick)?;
 if last!=expected||<[u8;32]>::from(Sha256::digest(last))!=sh{return Err("second terminal head mismatch hold".into())}
 let mut b=b"R185DUAL".to_vec();b.extend(trusted);b.extend(ep);b.extend(external);b.extend(dual_artifact);b.extend(Sha256::digest(history));b.extend(Sha256::digest(second));b.extend(head);b.extend(sh);b.extend(64u64.to_be_bytes());b.extend(64u64.to_be_bytes());b.extend(128u64.to_be_bytes());b.extend(u64::from_be_bytes(checkpoint[176..184].try_into()?).to_be_bytes());b.extend(tick.to_be_bytes());b.extend(18432u64.to_be_bytes());let mut h=Sha256::new();h.update(DUAL_TERMINAL_DOMAIN);h.update(&b);b.extend(h.finalize());Ok(b)
}
fn verify_dual_terminal_checkpoint(candidate:&[u8],pin:[u8;32],epoch:&[u8],ep:[u8;32],checkpoint:&[u8],external:[u8;32],anchor:&[u8],trusted:[u8;32],artifact:[u8;32],qualified:[u8;32],history:&[u8],head:[u8;32],terminal:[u8;32],second:&[u8],sh:[u8;32],dual_artifact:[u8;32])->R<&'static str>{
 if candidate.len()!=344||pin==[0;32]||<[u8;32]>::from(Sha256::digest(candidate))!=pin{return Err("dual terminal external pin hold".into())}
 if candidate!=dual_terminal_checkpoint(epoch,ep,checkpoint,external,anchor,trusted,artifact,qualified,history,head,terminal,second,sh,dual_artifact)?{return Err("dual terminal reconstruction hold".into())}
 Ok("DUAL_TERMINAL_CHECKPOINT_VALID_INDEPENDENT_CUSTODY_HOLD")
}
#[cfg(test)]mod dual_terminal_tests{
 use super::*;
 #[test]fn exhausted(){
 let d=std::path::PathBuf::from(std::env::var("R185_DIR").unwrap());let read=|n:&str|std::fs::read(d.join(n)).unwrap();
 let anchor=read("recon-original-anchor.bin");let trusted=read("recon-original-anchor-pin.bin").try_into().unwrap();let history=read("anchor-succession.bin");let head=read("anchor-succession-head.bin").try_into().unwrap();let checkpoint=read("terminal-anchor-checkpoint.bin");let external=read("terminal-anchor-checkpoint-pin.bin").try_into().unwrap();let epoch=read("second-anchor-epoch.bin");let ep=read("second-anchor-epoch-pin.bin").try_into().unwrap();let second=read("second-anchor-history.bin");let sh=read("second-anchor-history-head.bin").try_into().unwrap();
 let artifact=unhex("10505d06d84255af7619960aa3797d4e6c3b543dc5b92a4c606fe83cedbdf8bc");let qualified=unhex("a782dc0f20e466bd506829f77cb10628cf9f070df14e3fa0a7c8bb754d7eec61");let terminal=unhex("54cda5e464ab483a70f635806e960f012fd5eb64dda58220d9ee9cd555d2e388");let dual=unhex("1b0d7404b81cfdd773a1f95d4c77b48e62e5cc6cb8198b08fab62bf9dde38eb9");
 let build=|first:&[u8],s:&[u8],h|dual_terminal_checkpoint(&epoch,ep,&checkpoint,external,&anchor,trusted,artifact,qualified,first,head,terminal,s,h,dual);
 let c=build(&history,&second,sh).unwrap();assert_eq!(c.len(),344);assert_eq!(&c[296..304],&194u64.to_be_bytes());let pin:[u8;32]=Sha256::digest(&c).into();
 let verify=|x:&[u8],p|verify_dual_terminal_checkpoint(x,p,&epoch,ep,&checkpoint,external,&anchor,trusted,artifact,qualified,&history,head,terminal,&second,sh,dual);
 assert_eq!(verify(&c,pin).unwrap(),"DUAL_TERMINAL_CHECKPOINT_VALID_INDEPENDENT_CUSTODY_HOLD");
 for n in 0..344{let mut x=c.clone();x[n]^=1;assert!(verify(&x,pin).is_err());assert!(verify(&c[..n],pin).is_err());}
 for n in 0..32{let mut p=pin;p[n]^=1;assert!(verify(&c,p).is_err());}
 for n in 0..9216{let mut x=history.clone();x[n]^=1;assert!(build(&x,&second,sh).is_err());let mut y=second.clone();y[n]^=1;assert!(build(&history,&y,sh).is_err());}
 assert!(build(&history[..9072],&second,sh).is_err());assert!(build(&history,&second[..9072],sh).is_err());assert!(build(&history,&second,[0;32]).is_err());assert!(build(&second,&history,sh).is_err());assert!(verify(&c,[0;32]).is_err());
 let mut x=c.clone();x[0]^=1;assert!(verify(&x,Sha256::digest(&x).into()).is_err());
 assert_eq!(read("anchor-succession.bin"),history);assert_eq!(read("second-anchor-history.bin"),second);
 std::fs::write(d.join("dual-terminal-checkpoint.bin"),c).unwrap();std::fs::write(d.join("dual-terminal-checkpoint-pin.bin"),pin).unwrap();
 }
}

const DUAL_WITNESS_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/DUAL-TERMINAL-WITNESS/v1\0";
fn dual_witness_message(c:&[u8],pin:[u8;32],qualification:[u8;32],keys:[[u8;32];3],admins:[[u8;32];3],nonces:[[u8;32];3],slot:usize)->R<Vec<u8>>{
 if c.len()!=344||&c[..8]!=b"R185DUAL"||pin==[0;32]||qualification==[0;32]||<[u8;32]>::from(Sha256::digest(c))!=pin||slot>=3{return Err("dual witness framing hold".into())}
 let mut h=Sha256::new();h.update(DUAL_TERMINAL_DOMAIN);h.update(&c[..312]);if c[312..]!=h.finalize()[..]||c[264..272]!=64u64.to_be_bytes()||c[272..280]!=64u64.to_be_bytes()||c[280..288]!=128u64.to_be_bytes()||c[304..312]!=18432u64.to_be_bytes(){return Err("dual checkpoint constitution hold".into())}
 let t1=u64::from_be_bytes(c[288..296].try_into()?);let t2=u64::from_be_bytes(c[296..304].try_into()?);if t2<=t1{return Err("dual temporal regression hold".into())}
 for family in [keys,admins,nonces]{let unique:std::collections::BTreeSet<_>=family.into_iter().collect();if unique.len()!=3||unique.contains(&[0;32]){return Err("dual witness identity hold".into())}}
 let mut b=DUAL_WITNESS_DOMAIN.to_vec();b.extend(pin);b.extend(qualification);b.extend(c);for family in [keys,admins,nonces]{for v in family{b.extend(v);}}b.push((slot+1)as u8);Ok(b)
}
fn verify_dual_witness_signatures(c:&[u8],pin:[u8;32],qualification:[u8;32],keys:[[u8;32];3],admins:[[u8;32];3],nonces:[[u8;32];3],signed:&[u8],scratch:&Path)->R<&'static str>{
 if signed.len()!=324{return Err("dual signature framing hold".into())}
 let tmp=scratch.join(format!("r187-{}-{}",std::process::id(),std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)?.as_nanos()));std::fs::create_dir(&tmp)?;
 let result=(||->R<&'static str>{for i in 0..3{let r=&signed[i*108..(i+1)*108];let key=&r[..44];if key[..12]!=[0x30,0x2a,0x30,0x05,0x06,0x03,0x2b,0x65,0x70,0x03,0x21,0x00]||<[u8;32]>::from(Sha256::digest(key))!=keys[i]{return Err("dual witness key hold".into())}
 let m=dual_witness_message(c,pin,qualification,keys,admins,nonces,i)?;
 std::fs::write(tmp.join("key"),key)?;std::fs::write(tmp.join("msg"),m)?;std::fs::write(tmp.join("sig"),&r[44..])?;
 if !std::process::Command::new("openssl").args(["pkeyutl","-verify","-pubin","-keyform","DER","-inkey"]).arg(tmp.join("key")).args(["-rawin","-in"]).arg(tmp.join("msg")).arg("-sigfile").arg(tmp.join("sig")).output()?.status.success(){return Err("dual witness signature hold".into())}}
 Ok("THREE_DUAL_TERMINAL_SIGNATURES_VALID_INDEPENDENT_CUSTODY_HOLD")})();std::fs::remove_dir_all(tmp)?;result
}
#[cfg(test)]mod dual_witness_tests{
 use super::*;
 #[test]fn witnesses(){
 let d=std::path::PathBuf::from(std::env::var("R187_DIR").unwrap());let c=std::fs::read(d.join("dual-terminal-checkpoint.bin")).unwrap();let pin=std::fs::read(d.join("dual-terminal-checkpoint-pin.bin")).unwrap().try_into().unwrap();let qualification=unhex("b6a146c8f96878757500d4a40c9eef4bc178a6fb9233d8da19bcd77cd85a09a5");let admins=[[101;32],[102;32],[103;32]];let nonces=[[195;32],[196;32],[197;32]];
 let tmp=d.join("r187-synthetic");std::fs::create_dir(&tmp).unwrap();let cmd=|args:&[&str]|assert!(std::process::Command::new("openssl").current_dir(&tmp).args(args).output().unwrap().status.success());
 let mut keys=[[0u8;32];3];let mut ders=Vec::new();for i in 0..3{let p=format!("private-{i}.pem");cmd(&["genpkey","-algorithm","ED25519","-out",&p]);cmd(&["pkey","-in",&p,"-pubout","-outform","DER","-out","key.der"]);let der=std::fs::read(tmp.join("key.der")).unwrap();keys[i]=Sha256::digest(&der).into();ders.push(der);}
 let mut signed=Vec::new();let mut messages=Vec::new();for i in 0..3{let m=dual_witness_message(&c,pin,qualification,keys,admins,nonces,i).unwrap();std::fs::write(tmp.join("msg"),&m).unwrap();let p=format!("private-{i}.pem");cmd(&["pkeyutl","-sign","-inkey",&p,"-rawin","-in","msg","-out","sig"]);signed.extend(&ders[i]);signed.extend(std::fs::read(tmp.join("sig")).unwrap());messages.extend(m);std::fs::remove_file(tmp.join(p)).unwrap();}
 std::fs::remove_dir_all(tmp).unwrap();
 let v=|s:&[u8]|verify_dual_witness_signatures(&c,pin,qualification,keys,admins,nonces,s,&d);
 assert_eq!(v(&signed).unwrap(),"THREE_DUAL_TERMINAL_SIGNATURES_VALID_INDEPENDENT_CUSTODY_HOLD");
 for n in 0..324{assert!(v(&signed[..n]).is_err());let mut x=signed.clone();x[n]^=1;assert!(v(&x).is_err());}
 for i in 0..3{for j in 0..3{if i==j{continue}let mut x=signed.clone();x[i*108..(i+1)*108].copy_from_slice(&signed[j*108..(j+1)*108]);assert!(v(&x).is_err());let mut x=signed.clone();x[i*108+44..(i+1)*108].copy_from_slice(&signed[j*108+44..(j+1)*108]);assert!(v(&x).is_err());}}
 for n in 0..344{let mut x=c.clone();x[n]^=1;assert!(dual_witness_message(&x,pin,qualification,keys,admins,nonces,0).is_err());}
 assert!(dual_witness_message(&c,pin,qualification,keys,admins,nonces,3).is_err());
 assert!(dual_witness_message(&c,pin,qualification,[keys[0];3],admins,nonces,0).is_err());
 assert!(dual_witness_message(&c,pin,qualification,keys,[admins[0];3],nonces,0).is_err());
 assert!(dual_witness_message(&c,pin,qualification,keys,admins,[nonces[0];3],0).is_err());
 assert!(verify_dual_witness_signatures(&c,pin,qualification,keys,admins,[[198;32],[199;32],[200;32]],&signed,&d).is_err());
 assert_eq!(std::fs::read(d.join("dual-terminal-checkpoint.bin")).unwrap(),c);
 std::fs::write(d.join("dual-witness-signed.bin"),signed).unwrap();std::fs::write(d.join("dual-witness-messages.bin"),messages).unwrap();std::fs::write(d.join("dual-witness-keys.bin"),keys.concat()).unwrap();std::fs::write(d.join("dual-witness-admins.bin"),admins.concat()).unwrap();std::fs::write(d.join("dual-witness-nonces.bin"),nonces.concat()).unwrap();
 }
}

const DUAL_ID_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/DUAL-WITNESS-IDENTITY/v1\0";
const DUAL_CONSUME_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/DUAL-WITNESS-CONSUME/v1\0";
fn dual_identity_pin(pin:[u8;32],qualification:[u8;32],keys:[[u8;32];3],admins:[[u8;32];3])->[u8;32]{
 let mut h=Sha256::new();h.update(DUAL_ID_DOMAIN);h.update(pin);h.update(qualification);for family in [keys,admins]{for v in family{h.update(v);}}h.finalize().into()
}
fn dual_consumption_frame(identity:[u8;32],prior:[u8;32],sequence:u64,nonces:[[u8;32];3],evidence:[u8;32])->Vec<u8>{
 let mut b=b"R189CON1".to_vec();b.extend(identity);b.extend(prior);b.extend(sequence.to_be_bytes());for n in nonces{b.extend(n);}b.extend(evidence);let mut h=Sha256::new();h.update(DUAL_CONSUME_DOMAIN);h.update(&b);b.extend(h.finalize());b
}
fn propose_dual_consumption(c:&[u8],pin:[u8;32],qualification:[u8;32],keys:[[u8;32];3],admins:[[u8;32];3],nonces:[[u8;32];3],signed:&[u8],identity:[u8;32],history:&[u8],count:usize,expected_head:[u8;32],scratch:&Path)->R<Vec<u8>>{
 if identity==[0;32]||identity!=dual_identity_pin(pin,qualification,keys,admins)||count>=64||history.len()!=count*240{return Err("dual identity or registry capacity hold".into())}
 let mut prior=identity;let mut seen=std::collections::BTreeSet::<[u8;32]>::new();
 for (i,f) in history.chunks_exact(240).enumerate(){if &f[..8]!=b"R189CON1"||f[8..40]!=identity||f[40..72]!=prior||f[72..80]!=((i+1)as u64).to_be_bytes(){return Err("registry ancestry hold".into())}
 let ns:[[u8;32];3]=std::array::from_fn(|j|f[80+j*32..112+j*32].try_into().unwrap());for n in ns{if n==[0;32]||!seen.insert(n){return Err("registry nonce replay hold".into())}}
 let evidence:[u8;32]=f[176..208].try_into()?;if evidence==[0;32]||f!=dual_consumption_frame(identity,prior,(i+1)as u64,ns,evidence){return Err("registry frame hold".into())}prior=Sha256::digest(f).into();}
 if expected_head!=prior||nonces.iter().any(|n|seen.contains(n)){return Err("registry highwater or replay hold".into())}
 verify_dual_witness_signatures(c,pin,qualification,keys,admins,nonces,signed,scratch)?;
 Ok(dual_consumption_frame(identity,prior,(count+1)as u64,nonces,Sha256::digest(signed).into()))
}
#[cfg(test)]mod dual_consumption_tests{
 use super::*;
 #[test]fn registry(){
 let d=std::path::PathBuf::from(std::env::var("R189_DIR").unwrap());let read=|n:&str|std::fs::read(d.join(n)).unwrap();
 let c=read("dual-terminal-checkpoint.bin");let pin=read("dual-terminal-checkpoint-pin.bin").try_into().unwrap();let qualification=unhex("b6a146c8f96878757500d4a40c9eef4bc178a6fb9233d8da19bcd77cd85a09a5");let signed=read("dual-witness-signed.bin");
 let family=|name:&str|{let b=read(name);assert_eq!(b.len(),96);std::array::from_fn(|i|b[i*32..(i+1)*32].try_into().unwrap())};let keys=family("dual-witness-keys.bin");let admins=family("dual-witness-admins.bin");let nonces=family("dual-witness-nonces.bin");
 let identity=dual_identity_pin(pin,qualification,keys,admins);
 let p=|id,hist:&[u8],count,head,ns,sg:&[u8]|propose_dual_consumption(&c,pin,qualification,keys,admins,ns,sg,id,hist,count,head,&d);
 let first=p(identity,&[],0,identity,nonces,&signed).unwrap();assert_eq!(first.len(),240);let head:[u8;32]=Sha256::digest(&first).into();
 // Persist only in a new synthetic fixture; reload before replay classification.
 let path=d.join("dual-consumption-registry.bin");{use std::io::Write;let mut f=std::fs::OpenOptions::new().write(true).create_new(true).open(&path).unwrap();f.write_all(&first).unwrap();f.sync_all().unwrap();}
 let recovered=std::fs::read(&path).unwrap();assert_eq!(first,recovered);
 assert!(p(identity,&recovered,1,head,nonces,&signed).is_err());
 assert!(p(identity,&[],0,head,nonces,&signed).is_err());
 assert!(p(identity,&recovered,0,head,nonces,&signed).is_err());
 assert!(p(identity,&recovered,1,identity,nonces,&signed).is_err());
 for n in 0..240{let mut x=recovered.clone();x[n]^=1;assert!(p(identity,&x,1,head,nonces,&signed).is_err());assert!(p(identity,&recovered[..n],1,head,nonces,&signed).is_err());}
 for n in 0..32{let mut id=identity;id[n]^=1;assert!(p(id,&[],0,id,nonces,&signed).is_err());}
 for n in 0..32{let mut h=head;h[n]^=1;assert!(p(identity,&recovered,1,h,nonces,&signed).is_err());}
 assert!(p([0;32],&[],0,[0;32],nonces,&signed).is_err());
 assert!(p(identity,&[],0,identity,[[198;32],[199;32],[200;32]],&signed).is_err());
 let mut full=Vec::new();let mut ph=identity;
 for i in 0..64u64{let ns=std::array::from_fn(|j|Sha256::digest([b"R189 synthetic capacity".as_slice(),&i.to_be_bytes(),&[j as u8]].concat()).into());let f=dual_consumption_frame(identity,ph,i+1,ns,Sha256::digest(i.to_be_bytes()).into());ph=Sha256::digest(&f).into();full.extend(f);}
 assert!(p(identity,&full,64,ph,nonces,&signed).is_err());
 assert_eq!(std::fs::read(&path).unwrap(),first);assert_eq!(read("dual-terminal-checkpoint.bin"),c);assert_eq!(read("dual-witness-signed.bin"),signed);
 std::fs::write(d.join("dual-witness-identity-pin.bin"),identity).unwrap();std::fs::write(d.join("dual-consumption-registry-head.bin"),head).unwrap();
 }
}

const DUAL_INTENT_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/DUAL-WITNESS-INTENT/v1\0";
fn dual_registry_intent(identity:[u8;32],prior:[u8;32],before:&[u8],frame:&[u8],signed:&[u8])->R<Vec<u8>>{
 if frame.len()!=240||signed.len()!=324||before.len()%240!=0||before.len()>=15360{return Err("intent bounds hold".into())}
 let mut b=b"R191INT1".to_vec();b.extend(identity);b.extend(prior);b.extend(Sha256::digest(before));b.extend((before.len()as u64).to_be_bytes());b.extend(frame);b.extend(Sha256::digest(signed));let mut h=Sha256::new();h.update(DUAL_INTENT_DOMAIN);h.update(&b);b.extend(h.finalize());Ok(b)
}
fn dual_registry_transaction(dir:&Path,c:&[u8],pin:[u8;32],qualification:[u8;32],keys:[[u8;32];3],admins:[[u8;32];3],nonces:[[u8;32];3],signed:&[u8],identity:[u8;32],count:usize,expected_head:[u8;32])->R<[u8;32]>{
 use std::io::Write;
 let lock=dir.join("writer.lock");let lf=std::fs::OpenOptions::new().write(true).create_new(true).open(&lock)?;
 // A failure after durable intent creation deliberately leaves the lock and intent in quarantine.
 let result=(||->R<[u8;32]>{lf.sync_all()?;std::fs::File::open(dir)?.sync_all()?;
 let path=dir.join("registry.bin");let mut before=Vec::new();std::fs::File::open(&path)?.take(15361).read_to_end(&mut before)?;
 let frame=propose_dual_consumption(c,pin,qualification,keys,admins,nonces,signed,identity,&before,count,expected_head,dir)?;
 let intent=dual_registry_intent(identity,expected_head,&before,&frame,signed)?;
 let ip=dir.join(format!("intent-{:03}.bin",count+1));let mut f=std::fs::OpenOptions::new().write(true).create_new(true).open(&ip)?;f.write_all(&intent)?;f.sync_all()?;std::fs::File::open(dir)?.sync_all()?;
 if std::fs::read(&ip)?!=intent||std::fs::read(&path)?!=before{return Err("preappend readback hold".into())}
 let mut f=std::fs::OpenOptions::new().append(true).open(&path)?;f.write_all(&frame)?;f.sync_all()?;let mut expected=before;expected.extend(&frame);if std::fs::read(&path)?!=expected||std::fs::read(&ip)?!=intent{return Err("postappend readback hold".into())}
 Ok(Sha256::digest(&frame).into())})();
 // Release only on success; failed admission is conservatively quarantined.
 drop(lf);if result.is_ok(){std::fs::remove_file(&lock)?;std::fs::File::open(dir)?.sync_all()?;}result
}
#[cfg(test)]mod dual_transaction_tests{
 use super::*;
 #[test]fn contenders(){
 let d=std::path::PathBuf::from(std::env::var("R191_DIR").unwrap());let read=|n:&str|std::fs::read(d.join(n)).unwrap();
 let c=read("dual-terminal-checkpoint.bin");let pin=read("dual-terminal-checkpoint-pin.bin").try_into().unwrap();let qualification=unhex("b6a146c8f96878757500d4a40c9eef4bc178a6fb9233d8da19bcd77cd85a09a5");let signed=read("dual-witness-signed.bin");
 let family=|name:&str|{let b=read(name);assert_eq!(b.len(),96);std::array::from_fn(|i|b[i*32..(i+1)*32].try_into().unwrap())};let keys=family("dual-witness-keys.bin");let admins=family("dual-witness-admins.bin");let nonces=family("dual-witness-nonces.bin");let identity=read("dual-witness-identity-pin.bin").try_into().unwrap();
 let dir=d.join("r191-transaction");std::fs::create_dir(&dir).unwrap();std::fs::File::create(dir.join("registry.bin")).unwrap().sync_all().unwrap();std::fs::File::open(&dir).unwrap().sync_all().unwrap();
 let barrier=std::sync::Barrier::new(8);let successes=std::thread::scope(|scope|{let mut workers=Vec::new();for _ in 0..8{let b=&barrier;let c=&c;let signed=&signed;let dir=&dir;workers.push(scope.spawn(move||{b.wait();dual_registry_transaction(dir,c,pin,qualification,keys,admins,nonces,signed,identity,0,identity).is_ok()}));}workers.into_iter().map(|w|w.join().unwrap()).filter(|v|*v).count()});
 assert_eq!(successes,1);let registry=std::fs::read(dir.join("registry.bin")).unwrap();assert_eq!(registry,read("dual-consumption-registry.bin"));let intent=std::fs::read(dir.join("intent-001.bin")).unwrap();assert_eq!(intent.len(),416);assert_eq!(intent,dual_registry_intent(identity,identity,&[],&registry,&signed).unwrap());
 let head:[u8;32]=Sha256::digest(&registry).into();assert_eq!(head.as_slice(),read("dual-consumption-registry-head.bin"));
 assert!(dual_registry_transaction(&dir,&c,pin,qualification,keys,admins,nonces,&signed,identity,1,head).is_err());
 assert_eq!(std::fs::read(dir.join("registry.bin")).unwrap(),registry);assert_eq!(std::fs::read(dir.join("intent-001.bin")).unwrap(),intent);
 std::fs::write(d.join("dual-transaction-intent.bin"),intent).unwrap();std::fs::write(d.join("dual-transaction-registry.bin"),registry).unwrap();std::fs::write(d.join("dual-transaction-head.bin"),head).unwrap();
 }
}

fn classify_dual_interruption(c:&[u8],pin:[u8;32],qualification:[u8;32],keys:[[u8;32];3],admins:[[u8;32];3],nonces:[[u8;32];3],signed:&[u8],identity:[u8;32],before:&[u8],count:usize,prior:[u8;32],observed:&[u8],intent:&[u8],trusted_intent:[u8;32],scratch:&Path)->R<&'static str>{
 if intent.len()!=416||trusted_intent==[0;32]||<[u8;32]>::from(Sha256::digest(intent))!=trusted_intent{return Ok("UNTRUSTED_INTENT_HOLD")}
 let frame=propose_dual_consumption(c,pin,qualification,keys,admins,nonces,signed,identity,before,count,prior,scratch)?;
 if intent!=dual_registry_intent(identity,prior,before,&frame,signed)?{return Ok("INTENT_RECONSTRUCTION_MISMATCH_HOLD")}
 if observed.len()<before.len()||observed.len()>before.len()+240||!observed.starts_with(before){return Ok("INCONSISTENT_REGISTRY_HOLD")}
 let suffix=&observed[before.len()..];
 if !frame.starts_with(suffix){return Ok("INCONSISTENT_REGISTRY_HOLD")}
 Ok(match suffix.len(){0=>"PREAPPEND_HOLD",240=>"COMPLETE_APPEND_HOLD",_=>"PARTIAL_APPEND_HOLD"})
}
#[cfg(test)]mod dual_interruption_tests{
 use super::*;
 #[test]fn classify(){
 let d=std::path::PathBuf::from(std::env::var("R193_DIR").unwrap());let read=|n:&str|std::fs::read(d.join(n)).unwrap();
 let c=read("dual-terminal-checkpoint.bin");let pin=read("dual-terminal-checkpoint-pin.bin").try_into().unwrap();let qualification=unhex("b6a146c8f96878757500d4a40c9eef4bc178a6fb9233d8da19bcd77cd85a09a5");let signed=read("dual-witness-signed.bin");
 let family=|name:&str|{let b=read(name);assert_eq!(b.len(),96);std::array::from_fn(|i|b[i*32..(i+1)*32].try_into().unwrap())};let keys=family("dual-witness-keys.bin");let admins=family("dual-witness-admins.bin");let nonces=family("dual-witness-nonces.bin");let identity=read("dual-witness-identity-pin.bin").try_into().unwrap();
 let frame=read("dual-transaction-registry.bin");let intent=read("dual-transaction-intent.bin");let trusted:[u8;32]=Sha256::digest(&intent).into();
 let classify=|o:&[u8],i:&[u8],p|classify_dual_interruption(&c,pin,qualification,keys,admins,nonces,&signed,identity,&[],0,identity,o,i,p,&d).unwrap();
 let mut classifications=String::new();
 for n in 0..=240{let expected=match n{0=>"PREAPPEND_HOLD",240=>"COMPLETE_APPEND_HOLD",_=>"PARTIAL_APPEND_HOLD"};let actual=classify(&frame[..n],&intent,trusted);assert_eq!(actual,expected);classifications.push_str(&format!("{n},{actual}\n"));}
 for n in 0..240{let mut x=frame.clone();x[n]^=1;assert_eq!(classify(&x,&intent,trusted),"INCONSISTENT_REGISTRY_HOLD");}
 for n in 0..416{let mut x=intent.clone();x[n]^=1;assert_eq!(classify(&frame,&x,trusted),"UNTRUSTED_INTENT_HOLD");assert_eq!(classify(&frame,&intent[..n],trusted),"UNTRUSTED_INTENT_HOLD");}
 for n in 0..32{let mut p=trusted;p[n]^=1;assert_eq!(classify(&frame,&intent,p),"UNTRUSTED_INTENT_HOLD");}
 let mut x=intent.clone();x[0]^=1;assert_eq!(classify(&frame,&x,Sha256::digest(&x).into()),"INTENT_RECONSTRUCTION_MISMATCH_HOLD");
 let mut x=frame.clone();x.push(0);assert_eq!(classify(&x,&intent,trusted),"INCONSISTENT_REGISTRY_HOLD");
 assert_eq!(classify(&frame,&intent,[0;32]),"UNTRUSTED_INTENT_HOLD");
 assert_eq!(read("dual-transaction-registry.bin"),frame);assert_eq!(read("dual-transaction-intent.bin"),intent);assert_eq!(read("dual-terminal-checkpoint.bin"),c);assert_eq!(read("dual-witness-signed.bin"),signed);
 std::fs::write(d.join("dual-interruption-classifications.csv"),classifications).unwrap();std::fs::write(d.join("dual-interruption-intent-pin.bin"),trusted).unwrap();
 }
}

const DUAL_RECEIPT_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/DUAL-RECONCILIATION/v1\0";
fn dual_reconciliation_receipt(c:&[u8],pin:[u8;32],qualification:[u8;32],keys:[[u8;32];3],admins:[[u8;32];3],nonces:[[u8;32];3],signed:&[u8],identity:[u8;32],before:&[u8],count:usize,prior:[u8;32],observed:&[u8],intent:&[u8],trusted_intent:[u8;32],source:[u8;32],scratch:&Path)->R<Vec<u8>>{
 if source==[0;32]||before.len()>15360||observed.len()>15361||intent.len()>417{return Err("receipt bounds hold".into())}
 // Authenticate the underlying witness family even for an untrusted presented intent.
 let frame=propose_dual_consumption(c,pin,qualification,keys,admins,nonces,signed,identity,before,count,prior,scratch)?;
 let canonical=dual_registry_intent(identity,prior,before,&frame,signed)?;
 if trusted_intent!=<[u8;32]>::from(Sha256::digest(&canonical)){return Err("receipt trusted intent ancestry hold".into())}
 let class=classify_dual_interruption(c,pin,qualification,keys,admins,nonces,signed,identity,before,count,prior,observed,intent,trusted_intent,scratch)?;
 let code=match class{"UNTRUSTED_INTENT_HOLD"=>1,"INTENT_RECONSTRUCTION_MISMATCH_HOLD"=>2,"INCONSISTENT_REGISTRY_HOLD"=>3,"PREAPPEND_HOLD"=>4,"PARTIAL_APPEND_HOLD"=>5,"COMPLETE_APPEND_HOLD"=>6,_=>return Err("unknown classification hold".into())};
 let mut b=b"R195REC1".to_vec();b.extend(source);b.extend(pin);b.extend(qualification);b.extend(identity);b.extend(prior);b.extend(trusted_intent);b.extend(Sha256::digest(before));b.extend(Sha256::digest(observed));b.extend(Sha256::digest(intent));b.extend(Sha256::digest(signed));b.extend(Sha256::digest(&frame));b.extend((count as u64).to_be_bytes());b.extend((observed.len()as u64).to_be_bytes());b.extend((intent.len()as u64).to_be_bytes());b.push(code);let mut h=Sha256::new();h.update(DUAL_RECEIPT_DOMAIN);h.update(&b);b.extend(h.finalize());Ok(b)
}
fn verify_dual_reconciliation_receipt(receipt:&[u8],c:&[u8],pin:[u8;32],qualification:[u8;32],keys:[[u8;32];3],admins:[[u8;32];3],nonces:[[u8;32];3],signed:&[u8],identity:[u8;32],before:&[u8],count:usize,prior:[u8;32],observed:&[u8],intent:&[u8],trusted_intent:[u8;32],source:[u8;32],scratch:&Path)->R<&'static str>{
 if receipt.len()!=417||receipt!=dual_reconciliation_receipt(c,pin,qualification,keys,admins,nonces,signed,identity,before,count,prior,observed,intent,trusted_intent,source,scratch)?{return Err("receipt reconstruction hold".into())}
 Ok("DUAL_RECONCILIATION_RECEIPT_VALID_UNANCHORED_HOLD")
}
#[cfg(test)]mod dual_receipt_tests{
 use super::*;
 #[test]fn canonical(){
 let d=std::path::PathBuf::from(std::env::var("R195_DIR").unwrap());let read=|n:&str|std::fs::read(d.join(n)).unwrap();
 let c=read("dual-terminal-checkpoint.bin");let pin=read("dual-terminal-checkpoint-pin.bin").try_into().unwrap();let qualification=unhex("b6a146c8f96878757500d4a40c9eef4bc178a6fb9233d8da19bcd77cd85a09a5");let signed=read("dual-witness-signed.bin");
 let family=|name:&str|{let b=read(name);assert_eq!(b.len(),96);std::array::from_fn(|i|b[i*32..(i+1)*32].try_into().unwrap())};let keys=family("dual-witness-keys.bin");let admins=family("dual-witness-admins.bin");let nonces=family("dual-witness-nonces.bin");let identity=read("dual-witness-identity-pin.bin").try_into().unwrap();
 let frame=read("dual-transaction-registry.bin");let intent=read("dual-transaction-intent.bin");let trusted=read("dual-interruption-intent-pin.bin").try_into().unwrap();let source=unhex("49f434f39c9fd31ef4c0e3959c0201e7b3fc9a6bd88a6c60955015c8ddad5702");
 let build=|o:&[u8],i:&[u8],p,s|dual_reconciliation_receipt(&c,pin,qualification,keys,admins,nonces,&signed,identity,&[],0,identity,o,i,p,s,&d);
 let mut corpus=Vec::new();let mut index=String::new();
 for n in 0..=240{let r=build(&frame[..n],&intent,trusted,source).unwrap();assert_eq!(r.len(),417);let code=match n{0=>4,240=>6,_=>5};assert_eq!(r[384],code);corpus.extend(r);index.push_str(&format!("{n},{code}\n"));}
 let mut corrupt=frame.clone();corrupt[0]^=1;let r=build(&corrupt,&intent,trusted,source).unwrap();assert_eq!(r[384],3);corpus.extend(r);index.push_str("241,3\n");
 let mut forged=intent.clone();forged[0]^=1;let r=build(&frame,&forged,trusted,source).unwrap();assert_eq!(r[384],1);corpus.extend(r);index.push_str("242,1\n");
 let r=build(&frame,&intent,trusted,source).unwrap();
 let verify=|x:&[u8]|verify_dual_reconciliation_receipt(x,&c,pin,qualification,keys,admins,nonces,&signed,identity,&[],0,identity,&frame,&intent,trusted,source,&d);
 assert_eq!(verify(&r).unwrap(),"DUAL_RECONCILIATION_RECEIPT_VALID_UNANCHORED_HOLD");
 // Truncations fail immediately; single byte changes are rejected by exact reconstruction.
 for n in 0..417{let mut x=r.clone();x[n]^=1;assert!(verify(&x).is_err());assert!(verify(&r[..n]).is_err());}
 assert!(build(&frame,&intent,trusted,[0;32]).is_err());assert!(build(&frame,&forged,Sha256::digest(&forged).into(),source).is_err());
 assert!(verify(&corpus[..417]).is_err());
 assert_eq!(read("dual-transaction-registry.bin"),frame);assert_eq!(read("dual-transaction-intent.bin"),intent);assert_eq!(read("dual-terminal-checkpoint.bin"),c);
 std::fs::write(d.join("dual-reconciliation-receipts.bin"),corpus).unwrap();std::fs::write(d.join("dual-reconciliation-index.csv"),index).unwrap();
 }
}

const DUAL_CORPUS_ANCHOR_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/DUAL-CORPUS-ANCHOR/v1\0";
const DUAL_ADMISSION_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/DUAL-CORPUS-ADMISSION/v1\0";
fn dual_corpus_anchor(corpus:&[u8],corpus_pin:[u8;32],source:[u8;32],qualified:[u8;32],c:&[u8],pin:[u8;32],qualification:[u8;32],keys:[[u8;32];3],admins:[[u8;32];3],nonces:[[u8;32];3],signed:&[u8],identity:[u8;32],frame:&[u8],intent:&[u8],trusted:[u8;32],scratch:&Path)->R<Vec<u8>>{
 if corpus.len()!=101331||corpus_pin==[0;32]||<[u8;32]>::from(Sha256::digest(corpus))!=corpus_pin||source==[0;32]||qualified==[0;32]||frame.len()!=240||intent.len()!=416{return Err("corpus anchor bounds hold".into())}
 let authorized=propose_dual_consumption(c,pin,qualification,keys,admins,nonces,signed,identity,&[],0,identity,scratch)?;
 if authorized!=frame||intent!=dual_registry_intent(identity,identity,&[],frame,signed)?||trusted!=<[u8;32]>::from(Sha256::digest(intent)){return Err("corpus transaction ancestry hold".into())}
 let corrupt={let mut b=frame.to_vec();b[0]^=1;b};let forged={let mut b=intent.to_vec();b[0]^=1;b};
 // Rebuild each receipt's canonical fields, after authenticating the shared transaction once.
 for (n,r) in corpus.chunks_exact(417).enumerate(){
 let (o,i,code):(&[u8],&[u8],u8)=match n{0=>(&[],intent,4),1..=239=>(&frame[..n],intent,5),240=>(frame,intent,6),241=>(&corrupt,intent,3),242=>(frame,&forged,1),_=>return Err("receipt index hold".into())};
 let mut b=b"R195REC1".to_vec();b.extend(source);b.extend(pin);b.extend(qualification);b.extend(identity);b.extend(identity);b.extend(trusted);b.extend(Sha256::digest([]));b.extend(Sha256::digest(o));b.extend(Sha256::digest(i));b.extend(Sha256::digest(signed));b.extend(Sha256::digest(frame));b.extend(0u64.to_be_bytes());b.extend((o.len()as u64).to_be_bytes());b.extend((i.len()as u64).to_be_bytes());b.push(code);let mut h=Sha256::new();h.update(DUAL_RECEIPT_DOMAIN);h.update(&b);b.extend(h.finalize());if r!=b{return Err("corpus receipt reconstruction hold".into())}
 }
 let mut b=b"R197ANC1".to_vec();for x in [source,qualified,corpus_pin,pin,qualification,identity,trusted,Sha256::digest(frame).into(),Sha256::digest(signed).into()]{b.extend(x);}b.extend(243u64.to_be_bytes());b.extend(101331u64.to_be_bytes());b.extend(194u64.to_be_bytes());let mut h=Sha256::new();h.update(DUAL_CORPUS_ANCHOR_DOMAIN);h.update(&b);b.extend(h.finalize());Ok(b)
}
fn dual_corpus_admission(anchor:&[u8],external:[u8;32],keys:[[u8;32];3],admins:[[u8;32];3],nonces:[[u8;32];3],slot:usize)->R<Vec<u8>>{
 if anchor.len()!=352||&anchor[..8]!=b"R197ANC1"||external==[0;32]||<[u8;32]>::from(Sha256::digest(anchor))!=external||slot>=3{return Err("admission anchor hold".into())}
 let mut h=Sha256::new();h.update(DUAL_CORPUS_ANCHOR_DOMAIN);h.update(&anchor[..320]);if anchor[320..]!=h.finalize()[..]||anchor[296..320]!=[243u64.to_be_bytes(),101331u64.to_be_bytes(),194u64.to_be_bytes()].concat(){return Err("admission constitution hold".into())}
 for family in [keys,admins,nonces]{let unique:std::collections::BTreeSet<_>=family.into_iter().collect();if unique.len()!=3||unique.contains(&[0;32]){return Err("admission identity hold".into())}}
 let mut b=DUAL_ADMISSION_DOMAIN.to_vec();b.extend(external);b.extend(anchor);for family in [keys,admins,nonces]{for v in family{b.extend(v);}}b.push((slot+1)as u8);Ok(b)
}
#[cfg(test)]mod dual_corpus_anchor_tests{
 use super::*;
 #[test]fn admission(){
 let d=std::path::PathBuf::from(std::env::var("R197_DIR").unwrap());let read=|n:&str|std::fs::read(d.join(n)).unwrap();
 let c=read("dual-terminal-checkpoint.bin");let pin=read("dual-terminal-checkpoint-pin.bin").try_into().unwrap();let qualification=unhex("b6a146c8f96878757500d4a40c9eef4bc178a6fb9233d8da19bcd77cd85a09a5");let signed=read("dual-witness-signed.bin");
 let family=|name:&str|{let b=read(name);assert_eq!(b.len(),96);std::array::from_fn(|i|b[i*32..(i+1)*32].try_into().unwrap())};let keys=family("dual-witness-keys.bin");let admins=family("dual-witness-admins.bin");let nonces=family("dual-witness-nonces.bin");let identity=read("dual-witness-identity-pin.bin").try_into().unwrap();
 let frame=read("dual-transaction-registry.bin");let intent=read("dual-transaction-intent.bin");let trusted=read("dual-interruption-intent-pin.bin").try_into().unwrap();let source=unhex("49f434f39c9fd31ef4c0e3959c0201e7b3fc9a6bd88a6c60955015c8ddad5702");let qualified=unhex("464ff8d0923d0826349e0f0849eca66d87b9c0c41546cbaf2ca30f0bb98d37ef");
 let corpus=read("dual-reconciliation-receipts.bin");let cp=read("dual-reconciliation-corpus-pin.bin").try_into().unwrap();
 let build=|r:&[u8],p|dual_corpus_anchor(r,p,source,qualified,&c,pin,qualification,keys,admins,nonces,&signed,identity,&frame,&intent,trusted,&d);
 let anchor=build(&corpus,cp).unwrap();assert_eq!(anchor.len(),352);let ap:[u8;32]=Sha256::digest(&anchor).into();
 let k=[[201;32],[202;32],[203;32]];let a=[[111;32],[112;32],[113;32]];let n=[[211;32],[212;32],[213;32]];
 let mut messages=Vec::new();for slot in 0..3{let m=dual_corpus_admission(&anchor,ap,k,a,n,slot).unwrap();assert_eq!(m.last(),Some(&((slot+1)as u8)));messages.extend(m);}
 for i in 0..352{let mut x=anchor.clone();x[i]^=1;assert!(dual_corpus_admission(&x,ap,k,a,n,0).is_err());assert!(dual_corpus_admission(&anchor[..i],ap,k,a,n,0).is_err());}
 for i in 0..32{let mut x=ap;x[i]^=1;assert!(dual_corpus_admission(&anchor,x,k,a,n,0).is_err());}
 for i in 0..243{let mut x=corpus.clone();x[i*417+384]^=1;assert!(build(&x,cp).is_err());assert!(build(&x,Sha256::digest(&x).into()).is_err());}
 assert!(dual_corpus_admission(&anchor,ap,k,a,n,3).is_err());assert!(dual_corpus_admission(&anchor,ap,[k[0];3],a,n,0).is_err());assert!(dual_corpus_admission(&anchor,ap,k,[a[0];3],n,0).is_err());assert!(dual_corpus_admission(&anchor,ap,k,a,[n[0];3],0).is_err());
 assert_eq!(read("dual-reconciliation-receipts.bin"),corpus);
 std::fs::write(d.join("dual-corpus-anchor.bin"),anchor).unwrap();std::fs::write(d.join("dual-corpus-anchor-pin.bin"),ap).unwrap();std::fs::write(d.join("dual-corpus-admission-messages.bin"),messages).unwrap();
 }
}

fn verify_signed_corpus_admission(anchor:&[u8],external:[u8;32],trusted_external:[u8;32],old_keys:[[u8;32];3],old_admins:[[u8;32];3],old_nonces:[[u8;32];3],keys:[[u8;32];3],admins:[[u8;32];3],nonces:[[u8;32];3],signed:&[u8],scratch:&Path)->R<&'static str>{
 if external!=trusted_external||signed.len()!=324{return Err("candidate admission boundary hold".into())}
 for (old,new) in [(old_keys,keys),(old_admins,admins),(old_nonces,nonces)]{let seen:std::collections::BTreeSet<_>=old.into_iter().collect();if seen.len()!=3||seen.contains(&[0;32])||new.iter().any(|x|seen.contains(x)){return Err("candidate exclusion hold".into())}}
 let tmp=scratch.join(format!("r199-{}-{}",std::process::id(),std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)?.as_nanos()));std::fs::create_dir(&tmp)?;
 let result=(||->R<&'static str>{for i in 0..3{let r=&signed[i*108..(i+1)*108];let key=&r[..44];if key[..12]!=[0x30,0x2a,0x30,0x05,0x06,0x03,0x2b,0x65,0x70,0x03,0x21,0x00]||<[u8;32]>::from(Sha256::digest(key))!=keys[i]{return Err("candidate key slot hold".into())}
 let m=dual_corpus_admission(anchor,external,keys,admins,nonces,i)?;
 std::fs::write(tmp.join("key"),key)?;std::fs::write(tmp.join("msg"),m)?;std::fs::write(tmp.join("sig"),&r[44..])?;
 if !std::process::Command::new("openssl").args(["pkeyutl","-verify","-pubin","-keyform","DER","-inkey"]).arg(tmp.join("key")).args(["-rawin","-in"]).arg(tmp.join("msg")).arg("-sigfile").arg(tmp.join("sig")).output()?.status.success(){return Err("candidate signature hold".into())}}
 Ok("THREE_CORPUS_ADMISSIONS_VALID_INDEPENDENT_CUSTODY_HOLD")})();std::fs::remove_dir_all(tmp)?;result
}
#[cfg(test)]mod signed_corpus_admission_tests{
 use super::*;
 #[test]fn candidates(){
 let d=std::path::PathBuf::from(std::env::var("R199_DIR").unwrap());let read=|n:&str|std::fs::read(d.join(n)).unwrap();
 let anchor=read("dual-corpus-anchor.bin");let ap=read("dual-corpus-anchor-pin.bin").try_into().unwrap();
 let family=|name:&str|{let b=read(name);assert_eq!(b.len(),96);std::array::from_fn(|i|b[i*32..(i+1)*32].try_into().unwrap())};let old_keys=family("dual-witness-keys.bin");let old_admins=family("dual-witness-admins.bin");let old_nonces=family("dual-witness-nonces.bin");
 let admins=[[111;32],[112;32],[113;32]];let nonces=[[211;32],[212;32],[213;32]];
 let tmp=d.join("r199-synthetic");std::fs::create_dir(&tmp).unwrap();let cmd=|args:&[&str]|assert!(std::process::Command::new("openssl").current_dir(&tmp).args(args).output().unwrap().status.success());
 let mut keys=[[0u8;32];3];let mut ders=Vec::new();for i in 0..3{let p=format!("private-{i}.pem");cmd(&["genpkey","-algorithm","ED25519","-out",&p]);cmd(&["pkey","-in",&p,"-pubout","-outform","DER","-out","key.der"]);let der=std::fs::read(tmp.join("key.der")).unwrap();keys[i]=Sha256::digest(&der).into();ders.push(der);}
 let mut signed=Vec::new();let mut messages=Vec::new();for i in 0..3{let m=dual_corpus_admission(&anchor,ap,keys,admins,nonces,i).unwrap();assert_eq!(m.len(),735);std::fs::write(tmp.join("msg"),&m).unwrap();let p=format!("private-{i}.pem");cmd(&["pkeyutl","-sign","-inkey",&p,"-rawin","-in","msg","-out","sig"]);signed.extend(&ders[i]);signed.extend(std::fs::read(tmp.join("sig")).unwrap());messages.extend(m);std::fs::remove_file(tmp.join(p)).unwrap();}
 std::fs::remove_dir_all(tmp).unwrap();
 let v=|k,a,n,s:&[u8]|verify_signed_corpus_admission(&anchor,ap,ap,old_keys,old_admins,old_nonces,k,a,n,s,&d);
 assert_eq!(v(keys,admins,nonces,&signed).unwrap(),"THREE_CORPUS_ADMISSIONS_VALID_INDEPENDENT_CUSTODY_HOLD");
 for i in 0..324{let mut x=signed.clone();x[i]^=1;assert!(v(keys,admins,nonces,&x).is_err());assert!(v(keys,admins,nonces,&signed[..i]).is_err());}
 for i in 0..3{for j in 0..3{if i!=j{let mut x=signed.clone();x[i*108..(i+1)*108].copy_from_slice(&signed[j*108..(j+1)*108]);assert!(v(keys,admins,nonces,&x).is_err());let mut x=signed.clone();x[i*108+44..(i+1)*108].copy_from_slice(&signed[j*108+44..(j+1)*108]);assert!(v(keys,admins,nonces,&x).is_err());}
 let mut k=keys;k[i]=old_keys[j];assert!(v(k,admins,nonces,&signed).is_err());let mut a=admins;a[i]=old_admins[j];assert!(v(keys,a,nonces,&signed).is_err());let mut n=nonces;n[i]=old_nonces[j];assert!(v(keys,admins,n,&signed).is_err());}}
 let mut p:[u8;32]=ap;p[0]^=1;assert!(verify_signed_corpus_admission(&anchor,p,ap,old_keys,old_admins,old_nonces,keys,admins,nonces,&signed,&d).is_err());
 assert_eq!(read("dual-corpus-anchor.bin"),anchor);
 std::fs::write(d.join("dual-candidate-signed.bin"),signed).unwrap();std::fs::write(d.join("dual-candidate-messages.bin"),messages).unwrap();std::fs::write(d.join("dual-candidate-keys.bin"),keys.concat()).unwrap();std::fs::write(d.join("dual-candidate-admins.bin"),admins.concat()).unwrap();std::fs::write(d.join("dual-candidate-nonces.bin"),nonces.concat()).unwrap();
 }
}

const EXCLUSION201_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/AUTHENTICATED-EXCLUSION/v1\0";
const CANDIDATE201_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/PINNED-CANDIDATE/v1\0";
fn exclusion201_pin(anchor_pin:[u8;32],qualified:[u8;32],keys:[[u8;32];3],admins:[[u8;32];3],nonces:[[u8;32];3])->[u8;32]{
 let mut h=Sha256::new();h.update(EXCLUSION201_DOMAIN);h.update(anchor_pin);h.update(qualified);for f in [keys,admins,nonces]{for x in f{h.update(x);}}h.finalize().into()
}
fn candidate201_pin(anchor_pin:[u8;32],qualified:[u8;32],exclusion:[u8;32],keys:[[u8;32];3],admins:[[u8;32];3],nonces:[[u8;32];3],signed:&[u8])->[u8;32]{
 let mut h=Sha256::new();h.update(CANDIDATE201_DOMAIN);h.update(anchor_pin);h.update(qualified);h.update(exclusion);for f in [keys,admins,nonces]{for x in f{h.update(x);}}h.update(Sha256::digest(signed));h.finalize().into()
}
fn verify_pinned_corpus_admission(anchor:&[u8],ap:[u8;32],qualified:[u8;32],trusted_exclusion:[u8;32],trusted_candidate:[u8;32],old_keys:[[u8;32];3],old_admins:[[u8;32];3],old_nonces:[[u8;32];3],keys:[[u8;32];3],admins:[[u8;32];3],nonces:[[u8;32];3],signed:&[u8],scratch:&Path)->R<&'static str>{
 if qualified==[0;32]||trusted_exclusion==[0;32]||trusted_candidate==[0;32]||trusted_exclusion!=exclusion201_pin(ap,qualified,old_keys,old_admins,old_nonces)||trusted_candidate!=candidate201_pin(ap,qualified,trusted_exclusion,keys,admins,nonces,signed){return Err("historical identity commitment hold".into())}
 verify_signed_corpus_admission(anchor,ap,ap,old_keys,old_admins,old_nonces,keys,admins,nonces,signed,scratch)?;
 Ok("PINNED_CORPUS_ADMISSION_VALID_INDEPENDENT_CUSTODY_HOLD")
}
#[cfg(test)]mod pinned_corpus_admission_tests{
 use super::*;
 #[test]fn replacement(){
 let d=std::path::PathBuf::from(std::env::var("R201_DIR").unwrap());let read=|n:&str|std::fs::read(d.join(n)).unwrap();
 let anchor=read("dual-corpus-anchor.bin");let ap=read("dual-corpus-anchor-pin.bin").try_into().unwrap();
 let family=|name:&str|{let b=read(name);assert_eq!(b.len(),96);std::array::from_fn(|i|b[i*32..(i+1)*32].try_into().unwrap())};
 let ok=family("dual-witness-keys.bin");let oa=family("dual-witness-admins.bin");let on=family("dual-witness-nonces.bin");let k=family("dual-candidate-keys.bin");let a=family("dual-candidate-admins.bin");let n=family("dual-candidate-nonces.bin");let signed=read("dual-candidate-signed.bin");
 let q=unhex("ef40da1314fe151756b87328904ca024e257132fc2a3882cb6a3d6c453721211");let ep=exclusion201_pin(ap,q,ok,oa,on);let cp=candidate201_pin(ap,q,ep,k,a,n,&signed);
 let v=|q,e,p,ok,oa,on,k,a,n,s:&[u8]|verify_pinned_corpus_admission(&anchor,ap,q,e,p,ok,oa,on,k,a,n,s,&d);
 assert_eq!(v(q,ep,cp,ok,oa,on,k,a,n,&signed).unwrap(),"PINNED_CORPUS_ADMISSION_VALID_INDEPENDENT_CUSTODY_HOLD");
 for i in 0..32{let mut x=ep;x[i]^=1;assert!(v(q,x,cp,ok,oa,on,k,a,n,&signed).is_err());let mut x=cp;x[i]^=1;assert!(v(q,ep,x,ok,oa,on,k,a,n,&signed).is_err());let mut x=q;x[i]^=1;assert!(v(x,ep,cp,ok,oa,on,k,a,n,&signed).is_err());}
 for i in 0..3{for j in 0..32{let mut x=ok;x[i][j]^=1;assert!(v(q,ep,cp,x,oa,on,k,a,n,&signed).is_err());let mut x=oa;x[i][j]^=1;assert!(v(q,ep,cp,ok,x,on,k,a,n,&signed).is_err());let mut x=on;x[i][j]^=1;assert!(v(q,ep,cp,ok,oa,x,k,a,n,&signed).is_err());let mut x=k;x[i][j]^=1;assert!(v(q,ep,cp,ok,oa,on,x,a,n,&signed).is_err());let mut x=a;x[i][j]^=1;assert!(v(q,ep,cp,ok,oa,on,k,x,n,&signed).is_err());let mut x=n;x[i][j]^=1;assert!(v(q,ep,cp,ok,oa,on,k,a,x,&signed).is_err());}}
 for i in 0..324{let mut x=signed.clone();x[i]^=1;assert!(v(q,ep,cp,ok,oa,on,k,a,n,&x).is_err());assert!(v(q,ep,cp,ok,oa,on,k,a,n,&signed[..i]).is_err());}
 let replacement=[[231;32],[232;32],[233;32]];let rep=exclusion201_pin(ap,q,replacement,oa,on);let rcp=candidate201_pin(ap,q,rep,k,a,n,&signed);
 assert!(v(q,ep,cp,replacement,oa,on,k,a,n,&signed).is_err());assert!(v(q,rep,cp,replacement,oa,on,k,a,n,&signed).is_err());assert!(v(q,ep,rcp,replacement,oa,on,k,a,n,&signed).is_err());
 // Both simulated trusted pins replaced: no independent trust remains.
 assert_eq!(v(q,rep,rcp,replacement,oa,on,k,a,n,&signed).unwrap(),"PINNED_CORPUS_ADMISSION_VALID_INDEPENDENT_CUSTODY_HOLD");
 assert!(v([0;32],ep,cp,ok,oa,on,k,a,n,&signed).is_err());
 assert_eq!(read("dual-candidate-signed.bin"),signed);assert_eq!(read("dual-corpus-anchor.bin"),anchor);
 for (name,value) in [("dual-exclusion-pin.bin",ep),("dual-candidate-identity-pin.bin",cp),("dual-replacement-exclusion-pin.bin",rep),("dual-replacement-candidate-pin.bin",rcp)]{std::fs::write(d.join(name),value).unwrap();}
 }
}

const EXTERNAL203_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/EXTERNAL-TRUST-RECEIPT/v1\0";
fn historical_trust_receipt(ap:[u8;32],admission:[u8;32],qualified:[u8;32],exclusion:[u8;32],candidate:[u8;32])->R<Vec<u8>>{
 if [ap,admission,qualified,exclusion,candidate].contains(&[0;32]){return Err("external receipt missing ancestry hold".into())}
 let mut b=b"R203EXT1".to_vec();for x in [ap,admission,qualified,exclusion,candidate]{b.extend(x);}
 let mut h=Sha256::new();h.update(EXTERNAL203_DOMAIN);h.update(&b);b.extend(h.finalize());Ok(b)
}
fn verify_external_history(receipt:&[u8],trusted:[u8;32],anchor:&[u8],ap:[u8;32],admission:[u8;32],qualified:[u8;32],exclusion:[u8;32],candidate:[u8;32],old_keys:[[u8;32];3],old_admins:[[u8;32];3],old_nonces:[[u8;32];3],keys:[[u8;32];3],admins:[[u8;32];3],nonces:[[u8;32];3],signed:&[u8],scratch:&Path)->R<&'static str>{
 if receipt.len()!=200||trusted==[0;32]||<[u8;32]>::from(Sha256::digest(receipt))!=trusted||receipt!=historical_trust_receipt(ap,admission,qualified,exclusion,candidate)?{return Err("external historical commitment hold".into())}
 verify_pinned_corpus_admission(anchor,ap,admission,exclusion,candidate,old_keys,old_admins,old_nonces,keys,admins,nonces,signed,scratch)?;
 Ok("EXTERNAL_HISTORY_MATCH_INDEPENDENT_CUSTODY_HOLD")
}
#[cfg(test)]mod external_history_tests{
 use super::*;
 #[test]fn coordinated_repins(){
 let d=std::path::PathBuf::from(std::env::var("R203_DIR").unwrap());let read=|n:&str|std::fs::read(d.join(n)).unwrap();
 let anchor=read("dual-corpus-anchor.bin");let ap=read("dual-corpus-anchor-pin.bin").try_into().unwrap();
 let family=|name:&str|{let b=read(name);assert_eq!(b.len(),96);std::array::from_fn(|i|b[i*32..(i+1)*32].try_into().unwrap())};
 let ok=family("dual-witness-keys.bin");let oa=family("dual-witness-admins.bin");let on=family("dual-witness-nonces.bin");let k=family("dual-candidate-keys.bin");let a=family("dual-candidate-admins.bin");let n=family("dual-candidate-nonces.bin");let signed=read("dual-candidate-signed.bin");
 let admission=unhex("ef40da1314fe151756b87328904ca024e257132fc2a3882cb6a3d6c453721211");let q=unhex("a2d7140653bf00b166497da5e664373173188cfac40bb1806f7056eec49af287");
 let ep=read("dual-exclusion-pin.bin").try_into().unwrap();let cp=read("dual-candidate-identity-pin.bin").try_into().unwrap();let rep=read("dual-replacement-exclusion-pin.bin").try_into().unwrap();let rcp=read("dual-replacement-candidate-pin.bin").try_into().unwrap();let replacement=[[231;32],[232;32],[233;32]];
 let receipt=historical_trust_receipt(ap,admission,q,ep,cp).unwrap();let pin:[u8;32]=Sha256::digest(&receipt).into();
 let replaced=historical_trust_receipt(ap,admission,q,rep,rcp).unwrap();let replaced_pin:[u8;32]=Sha256::digest(&replaced).into();
 let v=|r:&[u8],p,aq,qq,e,cc,old|verify_external_history(r,p,&anchor,ap,aq,qq,e,cc,old,oa,on,k,a,n,&signed,&d);
 assert_eq!(v(&receipt,pin,admission,q,ep,cp,ok).unwrap(),"EXTERNAL_HISTORY_MATCH_INDEPENDENT_CUSTODY_HOLD");
 for i in 0..200{let mut x=receipt.clone();x[i]^=1;assert!(v(&x,pin,admission,q,ep,cp,ok).is_err());assert!(v(&receipt[..i],pin,admission,q,ep,cp,ok).is_err());}
 for i in 0..32{let mut p=pin;p[i]^=1;assert!(v(&receipt,p,admission,q,ep,cp,ok).is_err());let mut x=q;x[i]^=1;assert!(v(&receipt,pin,admission,x,ep,cp,ok).is_err());let mut x=admission;x[i]^=1;assert!(v(&receipt,pin,x,q,ep,cp,ok).is_err());}
 assert!(v(&receipt,pin,admission,q,rep,rcp,replacement).is_err());assert!(v(&replaced,pin,admission,q,rep,rcp,replacement).is_err());assert!(v(&receipt,replaced_pin,admission,q,rep,rcp,replacement).is_err());
 // An adversary controlling even the outside reference can still establish local consistency.
 assert_eq!(v(&replaced,replaced_pin,admission,q,rep,rcp,replacement).unwrap(),"EXTERNAL_HISTORY_MATCH_INDEPENDENT_CUSTODY_HOLD");
 assert!(v(&receipt,[0;32],admission,q,ep,cp,ok).is_err());
 assert_eq!(read("dual-candidate-signed.bin"),signed);assert_eq!(read("dual-corpus-anchor.bin"),anchor);
 for (name,value) in [("dual-external-trust-receipt.bin",receipt),("dual-external-trust-pin.bin",pin.to_vec()),("dual-replacement-trust-receipt.bin",replaced),("dual-replacement-trust-pin.bin",replaced_pin.to_vec())]{std::fs::write(d.join(name),value).unwrap();}
 }
}

const CUSTODY205_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/CUSTODY-EXPORT/v1\0";
fn custody_export_capsule(receipt:&[u8],trusted:[u8;32],qualified:[u8;32],recipients:[[u8;32];3],admins:[[u8;32];3],challenges:[[u8;32];3],slot:usize)->R<Vec<u8>>{
 if receipt.len()!=200||&receipt[..8]!=b"R203EXT1"||trusted==[0;32]||qualified==[0;32]||<[u8;32]>::from(Sha256::digest(receipt))!=trusted||slot>=3{return Err("custody export framing hold".into())}
 let mut h=Sha256::new();h.update(EXTERNAL203_DOMAIN);h.update(&receipt[..168]);if receipt[168..]!=h.finalize()[..]{return Err("custody export historical digest hold".into())}
 for family in [recipients,admins,challenges]{let unique:std::collections::BTreeSet<_>=family.into_iter().collect();if unique.len()!=3||unique.contains(&[0;32]){return Err("custody export recipient constitution hold".into())}}
 let mut b=b"R205EXP1".to_vec();b.extend(trusted);b.extend(qualified);b.extend(receipt);for family in [recipients,admins,challenges]{for x in family{b.extend(x);}}b.push((slot+1)as u8);let mut h=Sha256::new();h.update(CUSTODY205_DOMAIN);h.update(&b);b.extend(h.finalize());Ok(b)
}
fn verify_custody_export_capsule(capsule:&[u8],receipt:&[u8],trusted:[u8;32],qualified:[u8;32],recipients:[[u8;32];3],admins:[[u8;32];3],challenges:[[u8;32];3],slot:usize)->R<&'static str>{
 if capsule.len()!=593||capsule!=custody_export_capsule(receipt,trusted,qualified,recipients,admins,challenges,slot)?{return Err("custody export reconstruction hold".into())}
 Ok("CUSTODY_EXPORT_VALID_RETENTION_UNVERIFIED_HOLD")
}
#[cfg(test)]mod custody_export_tests{
 use super::*;
 #[test]fn three_channels(){
 let d=std::path::PathBuf::from(std::env::var("R205_DIR").unwrap());let read=|n:&str|std::fs::read(d.join(n)).unwrap();
 let receipt=read("dual-external-trust-receipt.bin");let trusted=read("dual-external-trust-pin.bin").try_into().unwrap();
 let qualified=unhex("b83c6481c84b91c23c9b372a6f416c320a1170c6e879f16ca0067da81c23d44e");
 let recipients=[[181;32],[182;32],[183;32]];let admins=[[184;32],[185;32],[186;32]];let challenges=[[187;32],[188;32],[189;32]];
 let build=|r:&[u8],p,q,k,a,n,s|custody_export_capsule(r,p,q,k,a,n,s);
 let capsules:Vec<Vec<u8>>=(0..3).map(|s|build(&receipt,trusted,qualified,recipients,admins,challenges,s).unwrap()).collect();
 let verify=|c:&[u8],s|verify_custody_export_capsule(c,&receipt,trusted,qualified,recipients,admins,challenges,s);
 for i in 0..3{assert_eq!(capsules[i].len(),593);assert_eq!(verify(&capsules[i],i).unwrap(),"CUSTODY_EXPORT_VALID_RETENTION_UNVERIFIED_HOLD");for j in 0..3{if i!=j{assert!(verify(&capsules[i],j).is_err());}}}
 for i in 0..593{let mut x=capsules[0].clone();x[i]^=1;assert!(verify(&x,0).is_err());assert!(verify(&capsules[0][..i],0).is_err());}
 for i in 0..200{let mut x=receipt.clone();x[i]^=1;assert!(build(&x,trusted,qualified,recipients,admins,challenges,0).is_err());}
 for i in 0..32{let mut x:[u8;32]=trusted;x[i]^=1;assert!(build(&receipt,x,qualified,recipients,admins,challenges,0).is_err());}
 assert!(build(&receipt,trusted,[0;32],recipients,admins,challenges,0).is_err());
 assert!(build(&receipt,trusted,qualified,[recipients[0];3],admins,challenges,0).is_err());
 assert!(build(&receipt,trusted,qualified,recipients,[admins[0];3],challenges,0).is_err());
 assert!(build(&receipt,trusted,qualified,recipients,admins,[challenges[0];3],0).is_err());
 assert!(build(&receipt,trusted,qualified,recipients,admins,challenges,3).is_err());
 let replaced=read("dual-replacement-trust-receipt.bin");assert!(build(&replaced,trusted,qualified,recipients,admins,challenges,0).is_err());
 assert_eq!(read("dual-external-trust-receipt.bin"),receipt);
 for i in 0..3{std::fs::write(d.join(format!("custody-export-{}.bin",i+1)),&capsules[i]).unwrap();}
 std::fs::write(d.join("custody-export-recipients.bin"),recipients.concat()).unwrap();std::fs::write(d.join("custody-export-admins.bin"),admins.concat()).unwrap();std::fs::write(d.join("custody-export-challenges.bin"),challenges.concat()).unwrap();
 }
}

const RETENTION207_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/RETENTION-ACK/v1\0";
fn retention207_message(capsule:&[u8],capsule_pin:[u8;32],qualified:[u8;32],keys:[[u8;32];3],fresh:[[u8;32];3],tick:u64,slot:usize)->R<Vec<u8>>{
 if capsule.len()!=593||&capsule[..8]!=b"R205EXP1"||slot>=3||capsule[560]!=(slot+1)as u8||qualified==[0;32]||capsule_pin==[0;32]||<[u8;32]>::from(Sha256::digest(capsule))!=capsule_pin||tick<=194{return Err("retention challenge boundary hold".into())}
 let mut h=Sha256::new();h.update(CUSTODY205_DOMAIN);h.update(&capsule[..561]);if capsule[561..]!=h.finalize()[..]{return Err("retention capsule digest hold".into())}
 for f in [keys,fresh]{let unique:std::collections::BTreeSet<_>=f.into_iter().collect();if unique.len()!=3||unique.contains(&[0;32]){return Err("retention identity family hold".into())}}
 if fresh.iter().any(|x|capsule[464..560].chunks_exact(32).any(|old|old==x)){return Err("retention reused export challenge hold".into())}
 let mut b=b"R207ACK1".to_vec();b.extend(capsule_pin);b.extend(qualified);b.extend(&capsule[8..40]);b.extend(&capsule[272+slot*32..304+slot*32]);b.extend(&capsule[368+slot*32..400+slot*32]);for f in [keys,fresh]{for x in f{b.extend(x);}}b.extend(tick.to_be_bytes());b.push((slot+1)as u8);
 let mut h=Sha256::new();h.update(RETENTION207_DOMAIN);h.update(&b);b.extend(h.finalize());Ok(b)
}
fn verify_retention207(capsules:&[Vec<u8>;3],pins:[[u8;32];3],qualified:[u8;32],keys:[[u8;32];3],fresh:[[u8;32];3],tick:u64,signed:&[u8],scratch:&Path)->R<&'static str>{
 if signed.len()!=324||capsules.iter().any(|c|c.len()!=593)||capsules.iter().any(|c|c[..560]!=capsules[0][..560]){return Err("retention family framing hold".into())}
 let tmp=scratch.join(format!("r207-{}-{}",std::process::id(),std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)?.as_nanos()));std::fs::create_dir(&tmp)?;
 let result=(||->R<&'static str>{for i in 0..3{let r=&signed[i*108..(i+1)*108];let key=&r[..44];if key[..12]!=[0x30,0x2a,0x30,0x05,0x06,0x03,0x2b,0x65,0x70,0x03,0x21,0x00]||<[u8;32]>::from(Sha256::digest(key))!=keys[i]{return Err("retention signing key hold".into())}
 let m=retention207_message(&capsules[i],pins[i],qualified,keys,fresh,tick,i)?;
 std::fs::write(tmp.join("key"),key)?;std::fs::write(tmp.join("msg"),m)?;std::fs::write(tmp.join("sig"),&r[44..])?;
 if !std::process::Command::new("openssl").args(["pkeyutl","-verify","-pubin","-keyform","DER","-inkey"]).arg(tmp.join("key")).args(["-rawin","-in"]).arg(tmp.join("msg")).arg("-sigfile").arg(tmp.join("sig")).output()?.status.success(){return Err("retention signature hold".into())}}
 Ok("THREE_RETENTION_SIGNATURES_VALID_INDEPENDENT_CUSTODY_HOLD")})();std::fs::remove_dir_all(tmp)?;result
}
#[cfg(test)]mod retention_ack_tests{
 use super::*;
 #[test]fn fresh_responses(){
 let d=std::path::PathBuf::from(std::env::var("R207_DIR").unwrap());let read=|n:&str|std::fs::read(d.join(n)).unwrap();
 let capsules:[Vec<u8>;3]=std::array::from_fn(|i|read(&format!("custody-export-{}.bin",i+1)));
 let pins:[[u8;32];3]=std::array::from_fn(|i|read(&format!("custody-export-{}-pin.bin",i+1)).try_into().unwrap());
 let q=unhex("e74fd17940620f40472f29b6e0d961073ddfc8731703ef1aa908721944d44b16");
 let fresh=[[221;32],[222;32],[223;32]];let tick=195u64;
 let tmp=d.join("r207-synthetic");std::fs::create_dir(&tmp).unwrap();let cmd=|args:&[&str]|assert!(std::process::Command::new("openssl").current_dir(&tmp).args(args).output().unwrap().status.success());
 let mut keys=[[0u8;32];3];let mut ders=Vec::new();for i in 0..3{let p=format!("private-{i}.pem");cmd(&["genpkey","-algorithm","ED25519","-out",&p]);cmd(&["pkey","-in",&p,"-pubout","-outform","DER","-out","key.der"]);let der=std::fs::read(tmp.join("key.der")).unwrap();keys[i]=Sha256::digest(&der).into();ders.push(der);}
 let mut signed=Vec::new();let mut messages=Vec::new();for i in 0..3{let m=retention207_message(&capsules[i],pins[i],q,keys,fresh,tick,i).unwrap();assert_eq!(m.len(),401);std::fs::write(tmp.join("msg"),&m).unwrap();let p=format!("private-{i}.pem");cmd(&["pkeyutl","-sign","-inkey",&p,"-rawin","-in","msg","-out","sig"]);signed.extend(&ders[i]);signed.extend(std::fs::read(tmp.join("sig")).unwrap());messages.extend(m);std::fs::remove_file(tmp.join(p)).unwrap();}
 std::fs::remove_dir_all(tmp).unwrap();
 let v=|c:&[Vec<u8>;3],p,k,n,t,s:&[u8]|verify_retention207(c,p,q,k,n,t,s,&d);
 assert_eq!(v(&capsules,pins,keys,fresh,tick,&signed).unwrap(),"THREE_RETENTION_SIGNATURES_VALID_INDEPENDENT_CUSTODY_HOLD");
 for i in 0..324{let mut x=signed.clone();x[i]^=1;assert!(v(&capsules,pins,keys,fresh,tick,&x).is_err());assert!(v(&capsules,pins,keys,fresh,tick,&signed[..i]).is_err());}
 for i in 0..3{for j in 0..3{if i!=j{let mut x=signed.clone();x[i*108..(i+1)*108].copy_from_slice(&signed[j*108..(j+1)*108]);assert!(v(&capsules,pins,keys,fresh,tick,&x).is_err());let mut c=capsules.clone();c[i]=capsules[j].clone();assert!(v(&c,pins,keys,fresh,tick,&signed).is_err());}let mut n=fresh;n[i]=[187+j as u8;32];assert!(v(&capsules,pins,keys,n,tick,&signed).is_err());}}
 for i in 0..32{let mut p=pins;p[0][i]^=1;assert!(v(&capsules,p,keys,fresh,tick,&signed).is_err());let mut n=fresh;n[0][i]^=1;assert!(v(&capsules,pins,keys,n,tick,&signed).is_err());}
 assert!(v(&capsules,pins,keys,fresh,194,&signed).is_err());assert!(v(&capsules,pins,keys,fresh,196,&signed).is_err());assert!(v(&capsules,pins,[keys[0];3],fresh,tick,&signed).is_err());assert!(v(&capsules,pins,keys,[fresh[0];3],tick,&signed).is_err());
 for i in 0..3{assert_eq!(read(&format!("custody-export-{}.bin",i+1)),capsules[i]);}
 std::fs::write(d.join("custody-retention-signed.bin"),signed).unwrap();std::fs::write(d.join("custody-retention-messages.bin"),messages).unwrap();std::fs::write(d.join("custody-retention-keys.bin"),keys.concat()).unwrap();std::fs::write(d.join("custody-retention-fresh.bin"),fresh.concat()).unwrap();std::fs::write(d.join("custody-retention-tick.bin"),tick.to_be_bytes()).unwrap();
 }
}

const RETENTION209_ID:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/RETENTION-REGISTRY/v1\0";
const RETENTION209_FRAME:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/RETENTION-CONSUME/v1\0";
fn retention209_identity(pins:[[u8;32];3],source:[u8;32],keys:[[u8;32];3])->[u8;32]{
 let mut h=Sha256::new();h.update(RETENTION209_ID);h.update(source);for f in [pins,keys]{for x in f{h.update(x);}}h.finalize().into()
}
fn retention209_frame(identity:[u8;32],prior:[u8;32],seq:u64,tick:u64,fresh:[[u8;32];3],evidence:[u8;32])->Vec<u8>{
 let mut b=b"R209CON1".to_vec();b.extend(identity);b.extend(prior);b.extend(seq.to_be_bytes());b.extend(tick.to_be_bytes());for n in fresh{b.extend(n);}b.extend(evidence);let mut h=Sha256::new();h.update(RETENTION209_FRAME);h.update(&b);b.extend(h.finalize());b
}
fn retention209_proposal(history:&[u8],count:usize,head:[u8;32],identity:[u8;32],capsules:&[Vec<u8>;3],pins:[[u8;32];3],qualified:[u8;32],source:[u8;32],keys:[[u8;32];3],fresh:[[u8;32];3],tick:u64,signed:&[u8],scratch:&Path)->R<Vec<u8>>{
 if count>=64||history.len()!=count*248||source==[0;32]||identity!=retention209_identity(pins,source,keys){return Err("retention registry boundary hold".into())}
 let mut prev=identity;let mut last=194u64;let mut used=std::collections::BTreeSet::new();
 for (i,r) in history.chunks_exact(248).enumerate(){
 let seq=u64::from_be_bytes(r[72..80].try_into()?);let t=u64::from_be_bytes(r[80..88].try_into()?);let n:[[u8;32];3]=std::array::from_fn(|j|r[88+j*32..120+j*32].try_into().unwrap());let e:[u8;32]=r[184..216].try_into()?;
 if seq!=(i+1)as u64||t<=last||e==[0;32]||r!=retention209_frame(identity,prev,seq,t,n,e)||n.iter().any(|x|*x==[0;32]||!used.insert(*x)){return Err("retention registry ancestry hold".into())}prev=Sha256::digest(r).into();last=t;
 }
 if prev!=head||tick<=last||fresh.iter().any(|x|used.contains(x)){return Err("retention replay or stale inventory hold".into())}
 verify_retention207(capsules,pins,qualified,keys,fresh,tick,signed,scratch)?;
 Ok(retention209_frame(identity,prev,(count+1)as u64,tick,fresh,Sha256::digest(signed).into()))
}
fn retention209_append(path:&Path,count:usize,head:[u8;32],identity:[u8;32],capsules:&[Vec<u8>;3],pins:[[u8;32];3],qualified:[u8;32],source:[u8;32],keys:[[u8;32];3],fresh:[[u8;32];3],tick:u64,signed:&[u8],scratch:&Path)->R<[u8;32]>{
 use std::io::{Read,Write};
 let lock=path.with_extension("lock");let l=std::fs::OpenOptions::new().write(true).create_new(true).open(&lock)?;l.sync_all()?;
 let parent=path.parent().ok_or("registry parent missing")?;std::fs::File::open(parent)?.sync_all()?;
 let mut file=std::fs::OpenOptions::new().read(true).append(true).create(true).open(path)?;let mut before=Vec::new();(&mut file).take(15873).read_to_end(&mut before)?;
 let proposal=retention209_proposal(&before,count,head,identity,capsules,pins,qualified,source,keys,fresh,tick,signed,scratch)?;
 file.write_all(&proposal)?;file.sync_all()?;std::fs::File::open(parent)?.sync_all()?;
 let mut expected=before;expected.extend(&proposal);let mut after=Vec::new();std::fs::File::open(path)?.take(15873).read_to_end(&mut after)?;if after!=expected{return Err("retention registry readback hold".into())}
 drop(l);std::fs::remove_file(lock)?;std::fs::File::open(parent)?.sync_all()?;Ok(Sha256::digest(proposal).into())
}
#[cfg(test)]mod retention_consumption_tests{
 use super::*;
 #[test]fn persistent(){
 let d=std::path::PathBuf::from(std::env::var("R209_DIR").unwrap());let read=|n:&str|std::fs::read(d.join(n)).unwrap();
 let capsules:[Vec<u8>;3]=std::array::from_fn(|i|read(&format!("custody-export-{}.bin",i+1)));
 let pins:[[u8;32];3]=std::array::from_fn(|i|read(&format!("custody-export-{}-pin.bin",i+1)).try_into().unwrap());
 let family=|name:&str|{let b=read(name);assert_eq!(b.len(),96);std::array::from_fn(|i|b[i*32..(i+1)*32].try_into().unwrap())};let keys=family("custody-retention-keys.bin");let fresh=family("custody-retention-fresh.bin");let signed=read("custody-retention-signed.bin");let tick=u64::from_be_bytes(read("custody-retention-tick.bin").try_into().unwrap());
 let q=unhex("e74fd17940620f40472f29b6e0d961073ddfc8731703ef1aa908721944d44b16");let source=unhex("d97a86023bedbdea4666144096a58b10f208ef1bdb541424a3788d2f3b78fba8");let id=retention209_identity(pins,source,keys);
 let p=|h:&[u8],c,head,t,n|retention209_proposal(h,c,head,id,&capsules,pins,q,source,keys,n,t,&signed,&d);
 let frame=p(&[],0,id,tick,fresh).unwrap();assert_eq!(frame.len(),248);let path=d.join("custody-retention-registry.bin");
 let head=retention209_append(&path,0,id,id,&capsules,pins,q,source,keys,fresh,tick,&signed,&d).unwrap();assert_eq!(read("custody-retention-registry.bin"),frame);assert_eq!(head,<[u8;32]>::from(Sha256::digest(&frame)));
 assert!(p(&frame,1,head,tick,fresh).is_err());assert!(p(&frame,1,head,tick+1,fresh).is_err());assert!(p(&frame,0,id,tick,fresh).is_err());assert!(p(&frame,1,id,tick,fresh).is_err());assert!(p(&[],0,id,194,fresh).is_err());
 for i in 0..248{let mut x=frame.clone();x[i]^=1;assert!(p(&x,1,head,tick+1,fresh).is_err());assert!(p(&frame[..i],1,head,tick+1,fresh).is_err());}
 for i in 0..32{let mut x=head;x[i]^=1;assert!(p(&frame,1,x,tick+1,fresh).is_err());}
 let mut full=Vec::new();let mut prior=id;for i in 0..64u64{let mut n=[[0u8;32];3];for j in 0..3{n[j][0]=1;n[j][1..9].copy_from_slice(&(3*i+j as u64).to_be_bytes());}let r=retention209_frame(id,prior,i+1,195+i,n,[77;32]);prior=Sha256::digest(&r).into();full.extend(r);}assert_eq!(full.len(),15872);assert!(p(&full,64,prior,259,fresh).is_err());
 assert!(retention209_append(&path,1,head,id,&capsules,pins,q,source,keys,fresh,tick,&signed,&d).is_err());assert!(path.with_extension("lock").exists());assert!(retention209_append(&path,0,id,id,&capsules,pins,q,source,keys,fresh,tick,&signed,&d).is_err());assert_eq!(read("custody-retention-registry.bin"),frame);
 std::fs::write(d.join("custody-retention-registry-head.bin"),head).unwrap();std::fs::write(d.join("custody-retention-registry-identity.bin"),id).unwrap();
 }
}

const RETENTION211_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/RETENTION-TERMINAL/v1\0";
// Scope: the single authenticated consumption qualified by R210R.
fn retention211_checkpoint(history:&[u8],head:[u8;32],identity:[u8;32],qualified:[u8;32],capsules:&[Vec<u8>;3],pins:[[u8;32];3],export:[u8;32],source:[u8;32],keys:[[u8;32];3],fresh:[[u8;32];3],tick:u64,signed:&[u8],scratch:&Path)->R<Vec<u8>>{
 if qualified==[0;32]||history.len()!=248||head==[0;32]||<[u8;32]>::from(Sha256::digest(history))!=head{return Err("retention terminal inventory hold".into())}
 let first=retention209_proposal(&[],0,identity,identity,capsules,pins,export,source,keys,fresh,tick,signed,scratch)?;
 if history!=first{return Err("retention terminal authenticated replay hold".into())}
 let mut b=b"R211CHK1".to_vec();for x in [qualified,source,export,identity,Sha256::digest(history).into(),head,Sha256::digest(fresh.concat()).into(),Sha256::digest(signed).into()]{b.extend(x);}
 for v in [1u64,tick,3,248,64]{b.extend(v.to_be_bytes());}
 let mut h=Sha256::new();h.update(RETENTION211_DOMAIN);h.update(&b);b.extend(h.finalize());Ok(b)
}
fn verify_retention211(checkpoint:&[u8],trusted:[u8;32],history:&[u8],head:[u8;32],identity:[u8;32],qualified:[u8;32],capsules:&[Vec<u8>;3],pins:[[u8;32];3],export:[u8;32],source:[u8;32],keys:[[u8;32];3],fresh:[[u8;32];3],tick:u64,signed:&[u8],scratch:&Path)->R<&'static str>{
 if checkpoint.len()!=336||trusted==[0;32]||<[u8;32]>::from(Sha256::digest(checkpoint))!=trusted||checkpoint!=retention211_checkpoint(history,head,identity,qualified,capsules,pins,export,source,keys,fresh,tick,signed,scratch)?{return Err("fixed terminal checkpoint mismatch hold".into())}
 Ok("RETENTION_TERMINAL_MATCH_INDEPENDENT_CUSTODY_HOLD")
}
#[cfg(test)]mod retention_terminal_tests{
 use super::*;
 #[test]fn fixed_checkpoint(){
 let d=std::path::PathBuf::from(std::env::var("R211_DIR").unwrap());let read=|n:&str|std::fs::read(d.join(n)).unwrap();
 let capsules:[Vec<u8>;3]=std::array::from_fn(|i|read(&format!("custody-export-{}.bin",i+1)));let pins:[[u8;32];3]=std::array::from_fn(|i|read(&format!("custody-export-{}-pin.bin",i+1)).try_into().unwrap());
 let family=|name:&str|{let b=read(name);assert_eq!(b.len(),96);std::array::from_fn(|i|b[i*32..(i+1)*32].try_into().unwrap())};
 let keys=family("custody-retention-keys.bin");let fresh=family("custody-retention-fresh.bin");let signed=read("custody-retention-signed.bin");let tick=u64::from_be_bytes(read("custody-retention-tick.bin").try_into().unwrap());
 let history=read("custody-retention-registry.bin");let head=read("custody-retention-registry-head.bin").try_into().unwrap();let identity=read("custody-retention-registry-identity.bin").try_into().unwrap();
 let export=unhex("e74fd17940620f40472f29b6e0d961073ddfc8731703ef1aa908721944d44b16");let source=unhex("d97a86023bedbdea4666144096a58b10f208ef1bdb541424a3788d2f3b78fba8");let q=unhex("71e9d34c6f6fd5a18f8ce6b210c513769caf7e1cf7356a5879b5f137713be4a2");
 let build=|h:&[u8],hd,id,qq,t|retention211_checkpoint(h,hd,id,qq,&capsules,pins,export,source,keys,fresh,t,&signed,&d);
 let checkpoint=build(&history,head,identity,q,tick).unwrap();assert_eq!(checkpoint.len(),336);let pin:[u8;32]=Sha256::digest(&checkpoint).into();
 let v=|c:&[u8],p,h:&[u8],hd,id,qq,t|verify_retention211(c,p,h,hd,id,qq,&capsules,pins,export,source,keys,fresh,t,&signed,&d);
 assert_eq!(v(&checkpoint,pin,&history,head,identity,q,tick).unwrap(),"RETENTION_TERMINAL_MATCH_INDEPENDENT_CUSTODY_HOLD");
 for i in 0..336{let mut x=checkpoint.clone();x[i]^=1;assert!(v(&x,pin,&history,head,identity,q,tick).is_err());assert!(v(&checkpoint[..i],pin,&history,head,identity,q,tick).is_err());}
 for i in 0..248{let mut x=history.clone();x[i]^=1;assert!(v(&checkpoint,pin,&x,head,identity,q,tick).is_err());assert!(v(&checkpoint,pin,&history[..i],head,identity,q,tick).is_err());}
 for i in 0..32{let mut x=pin;x[i]^=1;assert!(v(&checkpoint,x,&history,head,identity,q,tick).is_err());let mut x:[u8;32]=q;x[i]^=1;assert!(v(&checkpoint,pin,&history,head,identity,x,tick).is_err());}
 assert!(v(&checkpoint,pin,&[],identity,identity,q,194).is_err());assert!(build(&[],identity,identity,q,194).is_err());assert!(build(&history,head,identity,q,194).is_err());assert!(build(&history,head,identity,[0;32],tick).is_err());
 // Rehashing a changed archive reference still fails against the original fixed pin.
 let other_q=[119;32];let other=build(&history,head,identity,other_q,tick).unwrap();let other_pin=Sha256::digest(&other).into();
 assert!(v(&other,pin,&history,head,identity,other_q,tick).is_err());
 assert_eq!(v(&other,other_pin,&history,head,identity,other_q,tick).unwrap(),"RETENTION_TERMINAL_MATCH_INDEPENDENT_CUSTODY_HOLD");
 assert_eq!(read("custody-retention-registry.bin"),history);
 std::fs::write(d.join("custody-retention-terminal.bin"),checkpoint).unwrap();std::fs::write(d.join("custody-retention-terminal-pin.bin"),pin).unwrap();
 }
}

const SUCCESSION213_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/RETENTION-SUCCESSION/v1\0";
const SUCCESSION213_KEYS:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/SUCCESSION-KEYS/v1\0";
fn succession213_enrollment(terminal:[u8;32],qualified:[u8;32],keys:[[u8;32];3])->[u8;32]{
 let mut h=Sha256::new();h.update(SUCCESSION213_KEYS);h.update(terminal);h.update(qualified);for k in keys{h.update(k);}h.finalize().into()
}
fn succession213_message(terminal:[u8;32],qualified:[u8;32],enrollment:[u8;32],head:[u8;32],capsule:[u8;32],keys:[[u8;32];3],fresh:[[u8;32];3],tick:u64,slot:usize)->Vec<u8>{
 let mut b=b"R213SUC1".to_vec();for x in [terminal,qualified,enrollment,head,capsule]{b.extend(x);}for f in [keys,fresh]{for x in f{b.extend(x);}}b.extend(2u64.to_be_bytes());b.extend(tick.to_be_bytes());b.push((slot+1)as u8);let mut h=Sha256::new();h.update(SUCCESSION213_DOMAIN);h.update(&b);b.extend(h.finalize());b
}
// One authenticated successor to the frozen, single-record R211 checkpoint.
fn succession213_proposal(checkpoint:&[u8],terminal:[u8;32],history:&[u8],head:[u8;32],identity:[u8;32],q211:[u8;32],capsules:&[Vec<u8>;3],pins:[[u8;32];3],export:[u8;32],source:[u8;32],old_keys:[[u8;32];3],old_fresh:[[u8;32];3],old_tick:u64,old_signed:&[u8],qualified:[u8;32],enrollment:[u8;32],keys:[[u8;32];3],fresh:[[u8;32];3],tick:u64,signed:&[u8],scratch:&Path)->R<Vec<u8>>{
 if qualified==[0;32]||enrollment==[0;32]||enrollment!=succession213_enrollment(terminal,qualified,keys)||signed.len()!=324||tick<=old_tick{return Err("successor enrollment or temporal hold".into())}
 for f in [keys,fresh]{let unique:std::collections::BTreeSet<_>=f.into_iter().collect();if unique.len()!=3||unique.contains(&[0;32]){return Err("successor family hold".into())}}
 if keys.iter().any(|k|old_keys.contains(k))||fresh.iter().any(|n|old_fresh.contains(n)){return Err("successor historical collision hold".into())}
 verify_retention211(checkpoint,terminal,history,head,identity,q211,capsules,pins,export,source,old_keys,old_fresh,old_tick,old_signed,scratch)?;
 if fresh.iter().any(|n|capsules[0][464..560].chunks_exact(32).any(|x|x==n)){return Err("successor export challenge reuse hold".into())}
 let tmp=scratch.join(format!("r213-{}-{}",std::process::id(),std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)?.as_nanos()));std::fs::create_dir(&tmp)?;
 let result=(||->R<Vec<u8>>{for i in 0..3{let r=&signed[i*108..(i+1)*108];let key=&r[..44];if key[..12]!=[0x30,0x2a,0x30,0x05,0x06,0x03,0x2b,0x65,0x70,0x03,0x21,0x00]||<[u8;32]>::from(Sha256::digest(key))!=keys[i]{return Err("successor signing identity hold".into())}
 let m=succession213_message(terminal,qualified,enrollment,head,pins[i],keys,fresh,tick,i);
 std::fs::write(tmp.join("key"),key)?;std::fs::write(tmp.join("msg"),m)?;std::fs::write(tmp.join("sig"),&r[44..])?;
 if !std::process::Command::new("openssl").args(["pkeyutl","-verify","-pubin","-keyform","DER","-inkey"]).arg(tmp.join("key")).args(["-rawin","-in"]).arg(tmp.join("msg")).arg("-sigfile").arg(tmp.join("sig")).output()?.status.success(){return Err("successor signature hold".into())}}
 Ok(retention209_frame(identity,head,2,tick,fresh,Sha256::digest(signed).into()))})();std::fs::remove_dir_all(tmp)?;result
}
#[cfg(test)]mod retention_succession_tests{
 use super::*;
 #[test]fn second_record(){
 let d=std::path::PathBuf::from(std::env::var("R213_DIR").unwrap());let read=|n:&str|std::fs::read(d.join(n)).unwrap();
 let capsules:[Vec<u8>;3]=std::array::from_fn(|i|read(&format!("custody-export-{}.bin",i+1)));let pins:[[u8;32];3]=std::array::from_fn(|i|read(&format!("custody-export-{}-pin.bin",i+1)).try_into().unwrap());
 let family=|name:&str|{let b=read(name);assert_eq!(b.len(),96);std::array::from_fn(|i|b[i*32..(i+1)*32].try_into().unwrap())};
 let old_keys=family("custody-retention-keys.bin");let old_fresh=family("custody-retention-fresh.bin");let old_signed=read("custody-retention-signed.bin");let old_tick=u64::from_be_bytes(read("custody-retention-tick.bin").try_into().unwrap());
 let history=read("custody-retention-registry.bin");let head=read("custody-retention-registry-head.bin").try_into().unwrap();let identity=read("custody-retention-registry-identity.bin").try_into().unwrap();let checkpoint=read("custody-retention-terminal.bin");let terminal=read("custody-retention-terminal-pin.bin").try_into().unwrap();
 let export=unhex("e74fd17940620f40472f29b6e0d961073ddfc8731703ef1aa908721944d44b16");let source=unhex("d97a86023bedbdea4666144096a58b10f208ef1bdb541424a3788d2f3b78fba8");let q211=unhex("71e9d34c6f6fd5a18f8ce6b210c513769caf7e1cf7356a5879b5f137713be4a2");let q=unhex("dadd2d78eb98e6e1443c00b7bcda2c78d263fb0d629804cb489bf845e38a0721");
 let fresh=[[224;32],[225;32],[226;32]];let tick=196u64;let tmp=d.join("r213-synthetic");std::fs::create_dir(&tmp).unwrap();let cmd=|args:&[&str]|assert!(std::process::Command::new("openssl").current_dir(&tmp).args(args).output().unwrap().status.success());
 let mut keys=[[0u8;32];3];let mut ders=Vec::new();for i in 0..3{let p=format!("private-{i}.pem");cmd(&["genpkey","-algorithm","ED25519","-out",&p]);cmd(&["pkey","-in",&p,"-pubout","-outform","DER","-out","key.der"]);let der=std::fs::read(tmp.join("key.der")).unwrap();keys[i]=Sha256::digest(&der).into();ders.push(der);}
 let enrollment=succession213_enrollment(terminal,q,keys);let mut signed=Vec::new();let mut messages=Vec::new();for i in 0..3{let m=succession213_message(terminal,q,enrollment,head,pins[i],keys,fresh,tick,i);assert_eq!(m.len(),409);std::fs::write(tmp.join("msg"),&m).unwrap();let p=format!("private-{i}.pem");cmd(&["pkeyutl","-sign","-inkey",&p,"-rawin","-in","msg","-out","sig"]);signed.extend(&ders[i]);signed.extend(std::fs::read(tmp.join("sig")).unwrap());messages.extend(m);std::fs::remove_file(tmp.join(p)).unwrap();}std::fs::remove_dir_all(tmp).unwrap();
 let v=|h:&[u8],p,e,k,n,t,s:&[u8]|succession213_proposal(&checkpoint,p,h,head,identity,q211,&capsules,pins,export,source,old_keys,old_fresh,old_tick,&old_signed,q,e,k,n,t,s,&d);
 let second=v(&history,terminal,enrollment,keys,fresh,tick,&signed).unwrap();assert_eq!(second.len(),248);let mut combined=history.clone();combined.extend(&second);assert_eq!(combined.len(),496);let next:[u8;32]=Sha256::digest(&second).into();
 for i in 0..324{let mut x=signed.clone();x[i]^=1;assert!(v(&history,terminal,enrollment,keys,fresh,tick,&x).is_err());assert!(v(&history,terminal,enrollment,keys,fresh,tick,&signed[..i]).is_err());}
 for i in 0..32{let mut p=terminal;p[i]^=1;assert!(v(&history,p,enrollment,keys,fresh,tick,&signed).is_err());let mut e=enrollment;e[i]^=1;assert!(v(&history,terminal,e,keys,fresh,tick,&signed).is_err());}
 for i in 0..3{for j in 0..3{let mut n=fresh;n[i]=old_fresh[j];assert!(v(&history,terminal,enrollment,keys,n,tick,&signed).is_err());let mut n=fresh;n[i]=[187+j as u8;32];assert!(v(&history,terminal,enrollment,keys,n,tick,&signed).is_err());if i!=j{let mut x=signed.clone();x[i*108..(i+1)*108].copy_from_slice(&signed[j*108..(j+1)*108]);assert!(v(&history,terminal,enrollment,keys,fresh,tick,&x).is_err());}}}
 assert!(v(&history,terminal,enrollment,keys,fresh,195,&signed).is_err());assert!(v(&history,terminal,enrollment,keys,fresh,197,&signed).is_err());assert!(v(&[],terminal,enrollment,keys,fresh,tick,&signed).is_err());assert!(v(&combined,terminal,enrollment,keys,fresh,tick,&signed).is_err());assert!(v(&history,terminal,succession213_enrollment(terminal,q,old_keys),old_keys,fresh,tick,&signed).is_err());
 assert_eq!(read("custody-retention-registry.bin"),history);
 for (name,value) in [("custody-successor-frame.bin",second),("custody-successor-history.bin",combined),("custody-successor-head.bin",next.to_vec()),("custody-successor-enrollment.bin",enrollment.to_vec()),("custody-successor-signed.bin",signed),("custody-successor-messages.bin",messages),("custody-successor-keys.bin",keys.concat()),("custody-successor-fresh.bin",fresh.concat()),("custody-successor-tick.bin",tick.to_be_bytes().to_vec())]{std::fs::write(d.join(name),value).unwrap();}
 }
}

const TRANSACTION215_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/SUCCESSOR-INTENT/v1\0";
fn successor215_intent(qualified:[u8;32],terminal:[u8;32],enrollment:[u8;32],before:&[u8],frame:&[u8],signed:&[u8])->R<Vec<u8>>{
 if qualified==[0;32]||terminal==[0;32]||enrollment==[0;32]||before.len()!=248||frame.len()!=248||signed.len()!=324{return Err("successor intent boundary hold".into())}
 let mut b=b"R215INT1".to_vec();for x in [qualified,terminal,enrollment,Sha256::digest(before).into(),Sha256::digest(signed).into()]{b.extend(x);}b.extend(frame);let mut h=Sha256::new();h.update(TRANSACTION215_DOMAIN);h.update(&b);b.extend(h.finalize());Ok(b)
}
fn successor215_transaction(dir:&Path,checkpoint:&[u8],terminal:[u8;32],head:[u8;32],identity:[u8;32],q211:[u8;32],capsules:&[Vec<u8>;3],pins:[[u8;32];3],export:[u8;32],source:[u8;32],old_keys:[[u8;32];3],old_fresh:[[u8;32];3],old_tick:u64,old_signed:&[u8],q213:[u8;32],qualified:[u8;32],enrollment:[u8;32],keys:[[u8;32];3],fresh:[[u8;32];3],tick:u64,signed:&[u8])->R<[u8;32]>{
 use std::io::{Read,Write};
 let lock=dir.join("writer.lock");let l=std::fs::OpenOptions::new().write(true).create_new(true).open(&lock)?;l.sync_all()?;std::fs::File::open(dir)?.sync_all()?;
 let path=dir.join("registry.bin");if !std::fs::symlink_metadata(&path)?.is_file(){return Err("nonregular successor registry".into())}
 let mut file=std::fs::OpenOptions::new().read(true).append(true).open(&path)?;let mut before=Vec::new();(&mut file).take(497).read_to_end(&mut before)?;
 let frame=succession213_proposal(checkpoint,terminal,&before,head,identity,q211,capsules,pins,export,source,old_keys,old_fresh,old_tick,old_signed,q213,enrollment,keys,fresh,tick,signed,dir)?;
 let intent=successor215_intent(qualified,terminal,enrollment,&before,&frame,signed)?;
 let ip=dir.join("intent-002.bin");let mut f=std::fs::OpenOptions::new().write(true).create_new(true).open(&ip)?;f.write_all(&intent)?;f.sync_all()?;std::fs::File::open(dir)?.sync_all()?;let mut observed=Vec::new();std::fs::File::open(&ip)?.take(449).read_to_end(&mut observed)?;if observed!=intent{return Err("successor intent readback hold".into())}
 file.write_all(&frame)?;file.sync_all()?;std::fs::File::open(dir)?.sync_all()?;let mut expected=before;expected.extend(&frame);let mut after=Vec::new();std::fs::File::open(&path)?.take(497).read_to_end(&mut after)?;if after!=expected{return Err("successor registry readback hold".into())}
 drop(l);std::fs::remove_file(lock)?;std::fs::File::open(dir)?.sync_all()?;Ok(Sha256::digest(frame).into())
}
#[cfg(test)]mod successor_transaction_tests{
 use super::*;
 #[test]fn competing_writers(){
 let d=std::path::PathBuf::from(std::env::var("R215_DIR").unwrap());let read=|n:&str|std::fs::read(d.join(n)).unwrap();
 let capsules:[Vec<u8>;3]=std::array::from_fn(|i|read(&format!("custody-export-{}.bin",i+1)));let pins:[[u8;32];3]=std::array::from_fn(|i|read(&format!("custody-export-{}-pin.bin",i+1)).try_into().unwrap());
 let family=|name:&str|{let b=read(name);assert_eq!(b.len(),96);std::array::from_fn(|i|b[i*32..(i+1)*32].try_into().unwrap())};
 let old_keys=family("custody-retention-keys.bin");let old_fresh=family("custody-retention-fresh.bin");let old_signed=read("custody-retention-signed.bin");let old_tick=u64::from_be_bytes(read("custody-retention-tick.bin").try_into().unwrap());
 let keys=family("custody-successor-keys.bin");let fresh=family("custody-successor-fresh.bin");let signed=read("custody-successor-signed.bin");let tick=u64::from_be_bytes(read("custody-successor-tick.bin").try_into().unwrap());
 let history=read("custody-retention-registry.bin");let head=read("custody-retention-registry-head.bin").try_into().unwrap();let identity=read("custody-retention-registry-identity.bin").try_into().unwrap();let checkpoint=read("custody-retention-terminal.bin");let terminal=read("custody-retention-terminal-pin.bin").try_into().unwrap();let enrollment=read("custody-successor-enrollment.bin").try_into().unwrap();
 let export=unhex("e74fd17940620f40472f29b6e0d961073ddfc8731703ef1aa908721944d44b16");let source=unhex("d97a86023bedbdea4666144096a58b10f208ef1bdb541424a3788d2f3b78fba8");let q211=unhex("71e9d34c6f6fd5a18f8ce6b210c513769caf7e1cf7356a5879b5f137713be4a2");let q213=unhex("dadd2d78eb98e6e1443c00b7bcda2c78d263fb0d629804cb489bf845e38a0721");let qualified=unhex("c99ee0d692808af481f186ac9264432edecf5b6699637cf32f0fa905a3eb839d");
 let dir=d.join("transaction215");std::fs::create_dir(&dir).unwrap();std::fs::write(dir.join("registry.bin"),&history).unwrap();std::fs::File::open(dir.join("registry.bin")).unwrap().sync_all().unwrap();std::fs::File::open(&dir).unwrap().sync_all().unwrap();
 let transact=||successor215_transaction(&dir,&checkpoint,terminal,head,identity,q211,&capsules,pins,export,source,old_keys,old_fresh,old_tick,&old_signed,q213,qualified,enrollment,keys,fresh,tick,&signed);
 let barrier=std::sync::Barrier::new(8);
 let outcomes=std::thread::scope(|s|{let handles:Vec<_>=(0..8).map(|_|{let b=&barrier;let f=&transact;s.spawn(move||{b.wait();f().ok()})}).collect();handles.into_iter().map(|h|h.join().unwrap()).collect::<Vec<_>>()});
 assert_eq!(outcomes.iter().filter(|x|x.is_some()).count(),1);let next=outcomes.into_iter().flatten().next().unwrap();assert_eq!(next,read("custody-successor-head.bin").as_slice());
 let combined=std::fs::read(dir.join("registry.bin")).unwrap();assert_eq!(combined,read("custody-successor-history.bin"));assert_eq!(&combined[..248],history.as_slice());
 let frame=read("custody-successor-frame.bin");let intent=successor215_intent(qualified,terminal,enrollment,&history,&frame,&signed).unwrap();assert_eq!(intent.len(),448);assert_eq!(std::fs::read(dir.join("intent-002.bin")).unwrap(),intent);
 assert!(transact().is_err());assert!(dir.join("writer.lock").exists());assert!(transact().is_err());assert_eq!(std::fs::read(dir.join("registry.bin")).unwrap(),combined);assert_eq!(std::fs::read(dir.join("intent-002.bin")).unwrap(),intent);
 assert_eq!(read("custody-retention-registry.bin"),history);
 std::fs::write(d.join("custody-successor-transaction-intent.bin"),intent).unwrap();std::fs::write(d.join("custody-successor-transaction-registry.bin"),combined).unwrap();std::fs::write(d.join("custody-successor-transaction-head.bin"),next).unwrap();
 }
}

fn classify217_observed(before:&[u8],frame:&[u8],observed:&[u8])->&'static str{
 if before.len()!=248||frame.len()!=248||observed.len()<248||observed.len()>496||!observed.starts_with(before){return "INCONSISTENT_HISTORY_HOLD"}
 let suffix=&observed[248..];if !frame.starts_with(suffix){return "INCONSISTENT_HISTORY_HOLD"}
 match suffix.len(){0=>"PREAPPEND_HOLD",248=>"COMPLETE_APPEND_HOLD",_=>"PARTIAL_APPEND_HOLD"}
}
fn successor217_classify(intent:&[u8],trusted:[u8;32],before:&[u8],observed:&[u8],checkpoint:&[u8],terminal:[u8;32],head:[u8;32],identity:[u8;32],q211:[u8;32],capsules:&[Vec<u8>;3],pins:[[u8;32];3],export:[u8;32],source:[u8;32],old_keys:[[u8;32];3],old_fresh:[[u8;32];3],old_tick:u64,old_signed:&[u8],q213:[u8;32],qualified:[u8;32],enrollment:[u8;32],keys:[[u8;32];3],fresh:[[u8;32];3],tick:u64,signed:&[u8],scratch:&Path)->R<&'static str>{
 if intent.len()!=448||trusted==[0;32]||<[u8;32]>::from(Sha256::digest(intent))!=trusted{return Ok("UNTRUSTED_INTENT_HOLD")}
 let frame=succession213_proposal(checkpoint,terminal,before,head,identity,q211,capsules,pins,export,source,old_keys,old_fresh,old_tick,old_signed,q213,enrollment,keys,fresh,tick,signed,scratch)?;
 if intent!=successor215_intent(qualified,terminal,enrollment,before,&frame,signed)?{return Ok("INTENT_RECONSTRUCTION_MISMATCH_HOLD")}
 Ok(classify217_observed(before,&frame,observed))
}
#[cfg(test)]mod retention217_interruption_tests{
 use super::*;
 #[test]fn all_boundaries(){
 let d=std::path::PathBuf::from(std::env::var("R217_DIR").unwrap());let read=|n:&str|std::fs::read(d.join(n)).unwrap();
 let capsules:[Vec<u8>;3]=std::array::from_fn(|i|read(&format!("custody-export-{}.bin",i+1)));let pins:[[u8;32];3]=std::array::from_fn(|i|read(&format!("custody-export-{}-pin.bin",i+1)).try_into().unwrap());
 let family=|name:&str|{let b=read(name);assert_eq!(b.len(),96);std::array::from_fn(|i|b[i*32..(i+1)*32].try_into().unwrap())};
 let old_keys=family("custody-retention-keys.bin");let old_fresh=family("custody-retention-fresh.bin");let old_signed=read("custody-retention-signed.bin");let old_tick=u64::from_be_bytes(read("custody-retention-tick.bin").try_into().unwrap());
 let keys=family("custody-successor-keys.bin");let fresh=family("custody-successor-fresh.bin");let signed=read("custody-successor-signed.bin");let tick=u64::from_be_bytes(read("custody-successor-tick.bin").try_into().unwrap());
 let before=read("custody-retention-registry.bin");let head=read("custody-retention-registry-head.bin").try_into().unwrap();let identity=read("custody-retention-registry-identity.bin").try_into().unwrap();let checkpoint=read("custody-retention-terminal.bin");let terminal=read("custody-retention-terminal-pin.bin").try_into().unwrap();let enrollment=read("custody-successor-enrollment.bin").try_into().unwrap();
 let export=unhex("e74fd17940620f40472f29b6e0d961073ddfc8731703ef1aa908721944d44b16");let source=unhex("d97a86023bedbdea4666144096a58b10f208ef1bdb541424a3788d2f3b78fba8");let q211=unhex("71e9d34c6f6fd5a18f8ce6b210c513769caf7e1cf7356a5879b5f137713be4a2");let q213=unhex("dadd2d78eb98e6e1443c00b7bcda2c78d263fb0d629804cb489bf845e38a0721");let qualified=unhex("c99ee0d692808af481f186ac9264432edecf5b6699637cf32f0fa905a3eb839d");
 let intent=read("custody-successor-transaction-intent.bin");let trusted:[u8;32]=Sha256::digest(&intent).into();let frame=read("custody-successor-frame.bin");let combined=read("custody-successor-transaction-registry.bin");
 assert_eq!(combined,[before.as_slice(),frame.as_slice()].concat());
 let v=|i:&[u8],p,o:&[u8]|successor217_classify(i,p,&before,o,&checkpoint,terminal,head,identity,q211,&capsules,pins,export,source,old_keys,old_fresh,old_tick,&old_signed,q213,qualified,enrollment,keys,fresh,tick,&signed,&d).unwrap();
 let mut index=String::new();for n in 0..=248{let observed=[before.as_slice(),&frame[..n]].concat();let expected=match n{0=>"PREAPPEND_HOLD",248=>"COMPLETE_APPEND_HOLD",_=>"PARTIAL_APPEND_HOLD"};assert_eq!(v(&intent,trusted,&observed),expected);index.push_str(&format!("{n},{expected}\n"));}
 for i in 0..496{let mut x=combined.clone();x[i]^=1;assert_eq!(v(&intent,trusted,&x),"INCONSISTENT_HISTORY_HOLD");}
 for i in 0..248{assert_eq!(v(&intent,trusted,&before[..i]),"INCONSISTENT_HISTORY_HOLD");}
 for i in 0..448{let mut x=intent.clone();x[i]^=1;assert_eq!(v(&x,trusted,&combined),"UNTRUSTED_INTENT_HOLD");assert_eq!(v(&intent[..i],trusted,&combined),"UNTRUSTED_INTENT_HOLD");}
 for i in 0..32{let mut x=trusted;x[i]^=1;assert_eq!(v(&intent,x,&combined),"UNTRUSTED_INTENT_HOLD");}
 let mut x=intent.clone();x[8]^=1;let repin=Sha256::digest(&x).into();assert_eq!(v(&x,repin,&combined),"INTENT_RECONSTRUCTION_MISMATCH_HOLD");assert_eq!(v(&intent,[0;32],&combined),"UNTRUSTED_INTENT_HOLD");let mut extra=combined.clone();extra.push(0);assert_eq!(v(&intent,trusted,&extra),"INCONSISTENT_HISTORY_HOLD");
 assert_eq!(read("custody-successor-transaction-registry.bin"),combined);assert_eq!(read("custody-successor-transaction-intent.bin"),intent);
 std::fs::write(d.join("custody-successor-interruption-index.csv"),index).unwrap();std::fs::write(d.join("custody-successor-interruption-intent-pin.bin"),trusted).unwrap();
 }
}

const RECEIPT219_DOMAIN:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/SUCCESSOR-RECONCILIATION/v1\0";
fn successor219_receipt(acquisition:[u8;32],qualified:[u8;32],terminal:[u8;32],identity:[u8;32],intent:&[u8],trusted:[u8;32],before:&[u8],observed:&[u8],checkpoint:&[u8],head:[u8;32],q211:[u8;32],capsules:&[Vec<u8>;3],pins:[[u8;32];3],export:[u8;32],source:[u8;32],old_keys:[[u8;32];3],old_fresh:[[u8;32];3],old_tick:u64,old_signed:&[u8],q213:[u8;32],enrollment:[u8;32],keys:[[u8;32];3],fresh:[[u8;32];3],tick:u64,signed:&[u8],scratch:&Path)->R<Vec<u8>>{
 if acquisition==[0;32]||qualified==[0;32]||observed.len()>497||intent.len()>449{return Err("receipt bounds hold".into())}
 // Authenticate ancestry even when the presented intent is untrusted.
 let frame=succession213_proposal(checkpoint,terminal,before,head,identity,q211,capsules,pins,export,source,old_keys,old_fresh,old_tick,old_signed,q213,enrollment,keys,fresh,tick,signed,scratch)?;
 let expected=successor215_intent(qualified,terminal,enrollment,before,&frame,signed)?;
 let code=if intent.len()!=448||trusted==[0;32]||<[u8;32]>::from(Sha256::digest(intent))!=trusted{1u8}else if intent!=expected{2}else{match classify217_observed(before,&frame,observed){"INCONSISTENT_HISTORY_HOLD"=>3,"PREAPPEND_HOLD"=>4,"PARTIAL_APPEND_HOLD"=>5,"COMPLETE_APPEND_HOLD"=>6,_=>return Err("unknown observation hold".into())}};
 let mut b=b"R219REC1".to_vec();for x in [acquisition,qualified,terminal,identity,head,trusted,Sha256::digest(&expected).into(),Sha256::digest(intent).into(),Sha256::digest(before).into(),Sha256::digest(observed).into(),Sha256::digest(&frame).into(),Sha256::digest(signed).into()]{b.extend(x);}
 for v in [2u64,tick,before.len()as u64,observed.len()as u64,intent.len()as u64]{b.extend(v.to_be_bytes());}b.push(code);let mut h=Sha256::new();h.update(RECEIPT219_DOMAIN);h.update(&b);b.extend(h.finalize());Ok(b)
}
#[cfg(test)]mod retention219_receipt_tests{
 use super::*;
 #[test]fn receipt_corpus(){
 let d=std::path::PathBuf::from(std::env::var("R219_DIR").unwrap());let read=|n:&str|std::fs::read(d.join(n)).unwrap();
 let capsules:[Vec<u8>;3]=std::array::from_fn(|i|read(&format!("custody-export-{}.bin",i+1)));let pins:[[u8;32];3]=std::array::from_fn(|i|read(&format!("custody-export-{}-pin.bin",i+1)).try_into().unwrap());
 let family=|name:&str|{let b=read(name);assert_eq!(b.len(),96);std::array::from_fn(|i|b[i*32..(i+1)*32].try_into().unwrap())};
 let old_keys=family("custody-retention-keys.bin");let old_fresh=family("custody-retention-fresh.bin");let old_signed=read("custody-retention-signed.bin");let old_tick=u64::from_be_bytes(read("custody-retention-tick.bin").try_into().unwrap());
 let keys=family("custody-successor-keys.bin");let fresh=family("custody-successor-fresh.bin");let signed=read("custody-successor-signed.bin");let tick=u64::from_be_bytes(read("custody-successor-tick.bin").try_into().unwrap());
 let before=read("custody-retention-registry.bin");let head=read("custody-retention-registry-head.bin").try_into().unwrap();let identity=read("custody-retention-registry-identity.bin").try_into().unwrap();let checkpoint=read("custody-retention-terminal.bin");let terminal=read("custody-retention-terminal-pin.bin").try_into().unwrap();let enrollment=read("custody-successor-enrollment.bin").try_into().unwrap();
 let export=unhex("e74fd17940620f40472f29b6e0d961073ddfc8731703ef1aa908721944d44b16");let source=unhex("d97a86023bedbdea4666144096a58b10f208ef1bdb541424a3788d2f3b78fba8");let q211=unhex("71e9d34c6f6fd5a18f8ce6b210c513769caf7e1cf7356a5879b5f137713be4a2");let q213=unhex("dadd2d78eb98e6e1443c00b7bcda2c78d263fb0d629804cb489bf845e38a0721");let qualified=unhex("c99ee0d692808af481f186ac9264432edecf5b6699637cf32f0fa905a3eb839d");let acquisition=unhex("e5d6a9a877b2a72268fd67ca6963deaf94e9fab2d980a3c910bd272558f0994b");
 let intent=read("custody-successor-transaction-intent.bin");let trusted:[u8;32]=read("custody-successor-interruption-intent-pin.bin").try_into().unwrap();assert_eq!(trusted,<[u8;32]>::from(Sha256::digest(&intent)));let frame=read("custody-successor-frame.bin");let combined=read("custody-successor-transaction-registry.bin");
 let v=|a,i:&[u8],p,o:&[u8]|successor219_receipt(a,qualified,terminal,identity,i,p,&before,o,&checkpoint,head,q211,&capsules,pins,export,source,old_keys,old_fresh,old_tick,&old_signed,q213,enrollment,keys,fresh,tick,&signed,&d);
 let mut corpus=Vec::new();let mut index=String::new();let mut seen=std::collections::BTreeSet::new();
 let mut add=|r:Vec<u8>,code:u8,n:usize|{assert_eq!(r.len(),465);assert_eq!(r[432],code);let pin:[u8;32]=Sha256::digest(&r).into();assert!(seen.insert(pin));index.push_str(&format!("{n},{code},{}\n",hex(&pin)));corpus.extend(r);};
 for n in 0..=248{let observed=[before.as_slice(),&frame[..n]].concat();add(v(acquisition,&intent,trusted,&observed).unwrap(),if n==0{4}else if n==248{6}else{5},n);}
 let mut corrupt=combined.clone();corrupt[0]^=1;add(v(acquisition,&intent,trusted,&corrupt).unwrap(),3,249);
 let mut altered=intent.clone();altered[8]^=1;add(v(acquisition,&altered,trusted,&combined).unwrap(),1,250);
 let repin=Sha256::digest(&altered).into();add(v(acquisition,&altered,repin,&combined).unwrap(),2,251);
 assert_eq!(corpus.len(),117180);assert_eq!(seen.len(),252);
 assert!(v([0;32],&intent,trusted,&combined).is_err());assert!(v(acquisition,&intent,trusted,&vec![0;498]).is_err());assert!(v(acquisition,&vec![0;450],trusted,&combined).is_err());
 let canonical=v(acquisition,&intent,trusted,&combined).unwrap();let fixed:[u8;32]=Sha256::digest(&canonical).into();
 for i in 0..465{let mut x=canonical.clone();x[i]^=1;assert_ne!(<[u8;32]>::from(Sha256::digest(&x)),fixed);assert_ne!(<[u8;32]>::from(Sha256::digest(&canonical[..i])),fixed);}
 assert_eq!(read("custody-successor-transaction-registry.bin"),combined);assert_eq!(read("custody-successor-transaction-intent.bin"),intent);
 let corpus_pin:[u8;32]=Sha256::digest(&corpus).into();std::fs::write(d.join("custody-successor-reconciliation-receipts.bin"),corpus).unwrap();std::fs::write(d.join("custody-successor-reconciliation-index.csv"),index).unwrap();std::fs::write(d.join("custody-successor-reconciliation-pin.bin"),corpus_pin).unwrap();
 }
}
