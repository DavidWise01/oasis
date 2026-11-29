//! RESTITUTION-98: canonical evidence capsule with external registry commitment. .dlw
use sha2::{Digest,Sha256};
use std::{fs,io::Read,path::Path,process::Command};
type R<T>=Result<T,Box<dyn std::error::Error>>;
const AUTH:&[u8]=b"OASIS/RESTITUTION/SUCCESSOR/v1\0";
const GENESIS:&str="29d3814f282b97d678a492d06b69a27f5775c32ffeab7006fe20fef646d28709";
const ROOTS:[&str;3]=["c58c668c977e949fed8ddb954b987b5404d24a52f9e91fe5ba16105be0774cb8","3fbb7eb4231ee872e1ed4ebb9d27390b5326e212944c8f6af5f645a2abbca7f2","6d78a1e4e63757c8ab75fb1e8221783e0e871d1644e3a9d5b36632b102546b39"];
fn hex(b:&[u8])->String{b.iter().map(|x|format!("{x:02x}")).collect()}
fn load(p:&Path,n:usize)->R<Vec<u8>>{let mut b=Vec::new();std::fs::File::open(p)?.take(n as u64+1).read_to_end(&mut b)?;if b.len()!=n{return Err("length".into())}Ok(b)}
fn verify(cert:&[u8],chain:&[u8],roots:[&str;3],scratch:&Path)->R<bool>{
 if cert.len()!=523||chain.len()!=687||!chain.starts_with(b"R91CHAIN")||!cert.starts_with(AUTH){return Ok(false)}
 let d=b"OASIS/RESTITUTION/QUARANTINE/CHAIN/v1\0";let mut head:[u8;32]=Sha256::digest(d).into();let mut seen=std::collections::BTreeSet::new();
 for (i,f) in chain[8..].chunks_exact(97).enumerate(){if !(1..=3).contains(&f[32])||!seen.insert(&f[..32]){return Ok(false)}let mut h=Sha256::new();h.update(d);h.update(head);h.update(((i+1) as u64).to_be_bytes());h.update(&f[..65]);head=h.finalize().into();if head!=f[65..]||(i==5&&hex(&head)!=GENESIS){return Ok(false)}}
 let k=AUTH.len();if hex(&cert[k..k+32])!=GENESIS||cert[k+32..k+64]!=head||cert[k+64..k+72]!=7u64.to_be_bytes(){return Ok(false)}
 if roots[0]==roots[1]||roots[1]==roots[2]||roots[0]==roots[2]{return Ok(false)}
 let temp=scratch.join(format!("r97-{}",std::process::id()));fs::create_dir(&temp)?;
 let result=(||->R<bool>{for i in 0..3{let off=199+108*i;let key=&cert[off..off+44];let sig=&cert[off+44..off+108];let fp=Sha256::digest(key);if key[..12]!=[0x30,0x2a,0x30,0x05,0x06,0x03,0x2b,0x65,0x70,0x03,0x21,0x00]||hex(&fp)!=roots[i]||fp[..]!=cert[k+72+i*32..k+104+i*32]{return Ok(false)}let mut msg=cert[..199].to_vec();msg.push((i+1) as u8);fs::write(temp.join("key"),key)?;fs::write(temp.join("sig"),sig)?;fs::write(temp.join("msg"),msg)?;if !Command::new("openssl").args(["pkeyutl","-verify","-pubin","-keyform","DER","-inkey"]).arg(temp.join("key")).args(["-rawin","-in"]).arg(temp.join("msg")).arg("-sigfile").arg(temp.join("sig")).output()?.status.success(){return Ok(false)}}Ok(true)})();fs::remove_dir_all(temp)?;result
}

// Capsule: magic (8), chain (687), certificate (523), registry commitment (32), transport digest (32).
const MAGIC:&[u8]=b"R98CAPS1";
const SIZE:usize=1282;
fn registry_commit(roots:[&str;3])->R<[u8;32]>{
 let mut h=Sha256::new();h.update(b"OASIS/RESTITUTION/REGISTRY/v1\0");
 for r in roots{if r.len()!=64||!r.bytes().all(|b|b.is_ascii_digit()||(b'a'..=b'f').contains(&b)){return Err("invalid root".into())}
 for i in 0..32{h.update([u8::from_str_radix(&r[2*i..2*i+2],16)?]);}}
 Ok(h.finalize().into())
}
fn digest(b:&[u8])->[u8;32]{let mut h=Sha256::new();h.update(b"OASIS/RESTITUTION/CAPSULE/v1\0");h.update(b);h.finalize().into()}
fn pack(chain:&[u8],cert:&[u8],roots:[&str;3],scratch:&Path)->R<Vec<u8>>{
 if !verify(cert,chain,roots,scratch)?{return Err("unverified evidence".into())}
 let mut b=MAGIC.to_vec();b.extend(chain);b.extend(cert);b.extend(registry_commit(roots)?);b.extend(digest(&b));Ok(b)
}
fn inspect(b:&[u8],roots:[&str;3],scratch:&Path)->R<bool>{
 if b.len()!=SIZE||!b.starts_with(MAGIC)||digest(&b[..1250])!=b[1250..]||registry_commit(roots)?!=b[1218..1250]{return Ok(false)}
 verify(&b[695..1218],&b[8..695],roots,scratch)
}
fn main()->R<()>{let a:Vec<_>=std::env::args().collect();if a.len()!=3{return Err("capsule scratch".into())}println!("{}",if inspect(&load(Path::new(&a[1]),SIZE)?,ROOTS,Path::new(&a[2]))?{"VERIFIED_TEST_SCOPE"}else{"REJECT"});Ok(())}
#[cfg(test)]
mod capsule_tests{use super::*;#[test]fn transport(){
 let base=std::path::PathBuf::from(std::env::var("R98_FIXTURE").unwrap());let out=std::path::PathBuf::from(std::env::var("R98_OUTPUT").unwrap());
 let rr:Vec<_>=(1..=3).map(|i|hex(&Sha256::digest(fs::read(base.join(format!("registry/w{i}.der"))).unwrap()))).collect();let roots=[rr[0].as_str(),rr[1].as_str(),rr[2].as_str()];
 let chains:Vec<_>=(1..=4).map(|i|fs::read(base.join(format!("fork-{i}.bin"))).unwrap()).collect();
 for i in 0..10{let cert=fs::read(base.join(format!("race-{i}/epoch-7"))).unwrap();let chain=chains.iter().find(|c|verify(&cert,c,roots,&out).unwrap()).unwrap();
 let b=pack(chain,&cert,roots,&out).unwrap();assert_eq!(b.len(),SIZE);assert!(inspect(&b,roots,&out).unwrap());assert_eq!(pack(chain,&cert,roots,&out).unwrap(),b);
 assert!(!inspect(&b,ROOTS,&out).unwrap());
 for off in [0,8,694,695,1217,1218,1249,1250,1281]{let mut x=b.clone();x[off]^=1;assert!(!inspect(&x,roots,&out).unwrap());}
 for n in [0,8,695,1218,1281]{assert!(!inspect(&b[..n],roots,&out).unwrap());}
 let mut x=b.clone();x[1218..1250].copy_from_slice(&registry_commit(ROOTS).unwrap());let d=digest(&x[..1250]);x[1250..].copy_from_slice(&d);assert!(!inspect(&x,roots,&out).unwrap());assert!(!inspect(&x,ROOTS,&out).unwrap());
 fs::write(out.join(format!("capsule-{i}.bin")),b).unwrap();
 }
 println!("10 deterministic capsules; 10 historical trust rejections; 90 corruption, 50 truncation, 20 substitution rejections; independent custody false");
}}
