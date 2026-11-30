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
fn main(){println!("EXTERNAL_CUSTODY_UNPROVISIONED_HOLD");std::process::exit(1)}
#[cfg(test)]mod certificate_tests{
 use super::*;
 #[test]fn signed_extension(){
 let root=std::env::temp_dir().join(format!("r114-test-{}-{}",std::process::id(),std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));std::fs::create_dir(&root).unwrap();
 let cmd=|args:&[&str]|assert!(std::process::Command::new("openssl").current_dir(&root).args(args).output().unwrap().status.success());
 let mut roots=[[0;32];3];let mut keys=vec![];
 for i in 0..3{let p=format!("private-{i}");let k=format!("public-{i}");cmd(&["genpkey","-algorithm","ED25519","-out",&p]);cmd(&["pkey","-in",&p,"-pubout","-outform","DER","-out",&k]);let b=std::fs::read(root.join(k)).unwrap();roots[i]=Sha256::digest(&b).into();keys.push(b);}
 let mut b=build();let mut prev=unhex(HEAD);for i in 1..=64u8{let seq=6+i as u64;let id=[i;32];let ev=[9;32];prev=successor_step(prev,seq,id,ev);b.extend(seq.to_be_bytes());b.extend(id);b.extend(ev);b.extend(prev);}
 let mut cert=vec![];let common=context(&b,roots);
 for i in 0..3{let mut msg=common.clone();msg.push((i+1) as u8);std::fs::write(root.join("message"),msg).unwrap();let p=format!("private-{i}");cmd(&["pkeyutl","-sign","-inkey",&p,"-rawin","-in","message","-out","signature"]);cert.extend(&keys[i]);cert.extend(std::fs::read(root.join("signature")).unwrap());std::fs::remove_file(root.join(p)).unwrap();}
 assert_eq!(certificate(&b,&cert,roots,&root).unwrap(),"CRYPTOGRAPHICALLY_VALID_CUSTODY_HOLD");
 for i in [0,44,107,108,152,215,216,260,323]{let mut x=cert.clone();x[i]^=1;assert_eq!(certificate(&b,&x,roots,&root).unwrap(),"SIGNATURE_INVALID_HOLD");}
 for d in DENIED{for i in 0..3{let mut r=roots;r[i]=unhex(d);assert_eq!(certificate(&b,&cert,r,&root).unwrap(),"SYNTHETIC_IDENTITY_HOLD");}}
 let mut fork=build();fork.extend(7u64.to_be_bytes());fork.extend([2;32]);fork.extend([9;32]);fork.extend(successor_step(unhex(HEAD),7,[2;32],[9;32]));assert_eq!(certificate(&fork,&cert,roots,&root).unwrap(),"SIGNATURE_INVALID_HOLD");
 assert_eq!(certificate(&b,&cert,[roots[0];3],&root).unwrap(),"INVALID_REGISTRY_HOLD");assert_eq!(certificate(&b,&cert[..323],roots,&root).unwrap(),"INVALID_EXTENSION_HOLD");assert_eq!(certificate(&build(),&cert,roots,&root).unwrap(),"INVALID_EXTENSION_HOLD");
 let capsule=pack(&b,&cert,roots,&root).unwrap();
 assert_eq!(capsule.len(),7596);assert_eq!(pack(&b,&cert,roots,&root).unwrap(),capsule);
 assert_eq!(inspect(&capsule,roots,&root).unwrap(),"CRYPTOGRAPHICALLY_VALID_CUSTODY_HOLD");
 for i in 0..capsule.len(){let mut x=capsule.clone();x[i]^=1;assert_eq!(inspect(&x,roots,&root).unwrap(),"CAPSULE_INVALID_HOLD");}
 for n in 0..capsule.len(){assert_eq!(inspect(&capsule[..n],roots,&root).unwrap(),"CAPSULE_INVALID_HOLD");}
 let mut x=capsule.clone();x[12+7132+324]^=1;let end=x.len()-32;let h=digest(&x[..end]);x[end..].copy_from_slice(&h);assert_eq!(inspect(&x,roots,&root).unwrap(),"REGISTRY_MISMATCH_HOLD");
 if let Ok(p)=std::env::var("R116_OUTPUT"){let p=std::path::PathBuf::from(p);std::fs::write(p.join("capsule.bin"),capsule).unwrap();std::fs::write(p.join("chain.bin"),b).unwrap();std::fs::write(p.join("certificate.bin"),cert).unwrap();std::fs::write(p.join("roots.bin"),roots.concat()).unwrap();}
 std::fs::remove_dir_all(root).unwrap();
 }
}
