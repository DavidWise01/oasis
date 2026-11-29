//! RESTITUTION-104: synthetic custody challenge issuance; no settlement authority. .dlw
use std::{fs::{self,File,OpenOptions},io::{Read,Write},path::Path,time::{SystemTime,UNIX_EPOCH}};
type R<T>=Result<T,Box<dyn std::error::Error>>;
const DOMAIN:&[u8]=b"OASIS/RESTITUTION/EXTERNAL-CUSTODY/v1\0";
const GENESIS:&str="29d3814f282b97d678a492d06b69a27f5775c32ffeab7006fe20fef646d28709";
const ARCHIVE:&str="f78559f7157d5e5f21f25ee7e238bea89571b85b07412f9939bfed738409eaac";
fn hex(b:&[u8])->String{b.iter().map(|x|format!("{x:02x}")).collect()}
fn decode(s:&str)->R<[u8;32]>{if s.len()!=64||!s.bytes().all(|b|b.is_ascii_digit()||(b'a'..=b'f').contains(&b)){return Err("hex".into())}let mut b=[0;32];for i in 0..32{b[i]=u8::from_str_radix(&s[2*i..2*i+2],16)?;}Ok(b)}
fn encode(reg:[u8;32],slot:u8,key:[u8;32],nonce:[u8;32],custody:[u8;32],issued:u64,expires:u64)->R<Vec<u8>>{
 if !(1..=3).contains(&slot)||[reg,key,nonce,custody].contains(&[0;32])||expires<=issued||expires-issued>900{return Err("invalid challenge".into())}
 let mut b=DOMAIN.to_vec();b.extend(decode(GENESIS)?);b.extend(decode(ARCHIVE)?);b.extend(reg);b.push(slot);b.extend(key);b.extend(nonce);b.extend(custody);b.extend(issued.to_be_bytes());b.extend(expires.to_be_bytes());Ok(b)
}
fn current(b:&[u8],now:u64)->bool{
 if b.len()!=DOMAIN.len()+209||!b.starts_with(DOMAIN){return false}
 let n=b.len();let issued=u64::from_be_bytes(b[n-16..n-8].try_into().unwrap());let expires=u64::from_be_bytes(b[n-8..].try_into().unwrap());expires>issued&&expires-issued<=900&&issued<=now&&now<expires
}
fn reserve(dir:&Path,nonce:[u8;32],b:&[u8])->R<()>{
 let mut f=OpenOptions::new().write(true).create_new(true).open(dir.join(hex(&nonce)))?;
 f.write_all(b)?;f.sync_all()?;File::open(dir)?.sync_all()?;Ok(())
}
fn issue(dir:&Path,reg:[u8;32],slot:u8,key:[u8;32],custody:[u8;32],ttl:u64)->R<Vec<u8>>{
 let mut nonce=[0;32];File::open("/dev/urandom")?.read_exact(&mut nonce)?;
 let now=SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs();
 let b=encode(reg,slot,key,nonce,custody,now,now.checked_add(ttl).ok_or("time overflow")?)?;
 reserve(dir,nonce,&b)?;Ok(b)
}

use sha2::{Digest,Sha256};
fn consume(issued:&Path,spent:&Path,nonce:[u8;32],key:&[u8],sig:&[u8],now:u64,expected_registry:[u8;32],expected_slot:u8,expected_custody:[u8;32])->R<()>{
 let mut b=Vec::new();File::open(issued.join(hex(&nonce)))?.take((DOMAIN.len()+210) as u64).read_to_end(&mut b)?;
 if !current(&b,now)||key.len()!=44||sig.len()!=64||key[..12]!=[0x30,0x2a,0x30,0x05,0x06,0x03,0x2b,0x65,0x70,0x03,0x21,0x00]{return Err("invalid possession input".into())}
 let d=DOMAIN.len();let fp:[u8;32]=Sha256::digest(key).into();
 let canonical=encode(expected_registry,expected_slot,fp,nonce,expected_custody,u64::from_be_bytes(b[b.len()-16..b.len()-8].try_into()?),u64::from_be_bytes(b[b.len()-8..].try_into()?))?;
 if canonical!=b{return Err("challenge binding".into())}
 let tmp=spent.join(format!(".verify-{}-{}",std::process::id(),hex(&nonce)));fs::create_dir(&tmp)?;
 let verified=(||->R<bool>{fs::write(tmp.join("key"),key)?;fs::write(tmp.join("sig"),sig)?;fs::write(tmp.join("msg"),&b)?;Ok(std::process::Command::new("openssl").args(["pkeyutl","-verify","-pubin","-keyform","DER","-inkey"]).arg(tmp.join("key")).args(["-rawin","-in"]).arg(tmp.join("msg")).arg("-sigfile").arg(tmp.join("sig")).output()?.status.success())})();
 fs::remove_dir_all(tmp)?;if !verified?{return Err("signature".into())}
 let mut receipt=b"R105USED".to_vec();receipt.extend(&b);receipt.extend(key);receipt.extend(sig);receipt.extend(now.to_be_bytes());let digest=Sha256::digest(&receipt);receipt.extend(digest);
 reserve(spent,nonce,&receipt)?;Ok(())
}

fn classify(issued:&Path,spent:&Path,nonce:[u8;32],reg:[u8;32],slot:u8,custody:[u8;32])->R<&'static str>{
 let p=spent.join(hex(&nonce));let meta=match fs::symlink_metadata(&p){Ok(m)=>m,Err(e) if e.kind()==std::io::ErrorKind::NotFound=>return Ok("NO_RECEIPT_OBSERVED"),Err(e)=>return Err(e.into())};
 let n=DOMAIN.len()+209;
 if !meta.is_file()||meta.len()!= (8+n+44+64+8+32) as u64{return Ok("INCOMPLETE_OR_INVALID_HOLD")}
 let mut b=Vec::new();File::open(&p)?.take((8+n+44+64+8+33) as u64).read_to_end(&mut b)?;
 if b.len()!=8+n+44+64+8+32||!b.starts_with(b"R105USED"){return Ok("INCOMPLETE_OR_INVALID_HOLD")}
 let end=b.len()-32;if Sha256::digest(&b[..end])[..]!=b[end..]{return Ok("INCOMPLETE_OR_INVALID_HOLD")}
 let challenge=&b[8..8+n];let key=&b[8+n..8+n+44];let sig=&b[8+n+44..end-8];let now=u64::from_be_bytes(b[end-8..end].try_into()?);
 if !current(challenge,now)||key[..12]!=[0x30,0x2a,0x30,0x05,0x06,0x03,0x2b,0x65,0x70,0x03,0x21,0x00]{return Ok("INCOMPLETE_OR_INVALID_HOLD")}
 let canonical=encode(reg,slot,Sha256::digest(key).into(),nonce,custody,u64::from_be_bytes(challenge[n-16..n-8].try_into()?),u64::from_be_bytes(challenge[n-8..].try_into()?))?;
 let mut original=Vec::new();File::open(issued.join(hex(&nonce)))?.take((n+1) as u64).read_to_end(&mut original)?;
 if canonical!=challenge||original!=challenge{return Ok("INCOMPLETE_OR_INVALID_HOLD")}
 // Verification scratch is isolated outside the evidence directories.
 let tmp=std::env::temp_dir().join(format!("r106-{}-{}",std::process::id(),SystemTime::now().duration_since(UNIX_EPOCH)?.as_nanos()));fs::create_dir(&tmp)?;
 let ok=(||->R<bool>{fs::write(tmp.join("key"),key)?;fs::write(tmp.join("sig"),sig)?;fs::write(tmp.join("msg"),challenge)?;Ok(std::process::Command::new("openssl").args(["pkeyutl","-verify","-pubin","-keyform","DER","-inkey"]).arg(tmp.join("key")).args(["-rawin","-in"]).arg(tmp.join("msg")).arg("-sigfile").arg(tmp.join("sig")).output()?.status.success())})();
 fs::remove_dir_all(tmp)?;Ok(if ok?{"VALID_CONSUMPTION_HOLD"}else{"INCOMPLETE_OR_INVALID_HOLD"})
}
fn main(){println!("EXTERNAL_CUSTODY_UNPROVISIONED_HOLD");std::process::exit(1);}
#[cfg(test)]
mod recovery{
 use super::*;
 #[test]fn child(){if let Ok(base)=std::env::var("R106_CHILD"){let p=std::path::PathBuf::from(base);let result=consume(&p.join("issued"),&p.join("spent"),[3;32],&fs::read(p.join("public.der")).unwrap(),&fs::read(p.join("signature")).unwrap(),100,[1;32],1,[4;32]);println!("DECISION:{}",if result.is_ok(){"WIN"}else{"HOLD"});}}
 #[test]fn race_and_recovery(){
 let base=std::env::temp_dir().join(format!("r106-test-{}-{}",std::process::id(),SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_nanos()));fs::create_dir(&base).unwrap();let issued=base.join("issued");let spent=base.join("spent");fs::create_dir(&issued).unwrap();fs::create_dir(&spent).unwrap();
 let cmd=|args:&[&str]|assert!(std::process::Command::new("openssl").current_dir(&base).args(args).output().unwrap().status.success());
 cmd(&["genpkey","-algorithm","ED25519","-out","private.pem"]);cmd(&["pkey","-in","private.pem","-pubout","-outform","DER","-out","public.der"]);let key=fs::read(base.join("public.der")).unwrap();let nonce=[3;32];let b=encode([1;32],1,Sha256::digest(&key).into(),nonce,[4;32],100,1000).unwrap();reserve(&issued,nonce,&b).unwrap();fs::write(base.join("message"),b).unwrap();cmd(&["pkeyutl","-sign","-inkey","private.pem","-rawin","-in","message","-out","signature"]);fs::remove_file(base.join("private.pem")).unwrap();
 let mut children=vec![];for _ in 0..8{children.push(std::process::Command::new(std::env::current_exe().unwrap()).args(["--exact","recovery::child","--nocapture"]).env("R106_CHILD",&base).stdout(std::process::Stdio::piped()).spawn().unwrap());}let mut wins=0;let mut holds=0;for child in children{let o=child.wait_with_output().unwrap();assert!(o.status.success());let s=String::from_utf8(o.stdout).unwrap();wins+=s.matches("DECISION:WIN").count();holds+=s.matches("DECISION:HOLD").count();}assert_eq!((wins,holds),(1,7));
 let check=|d:&Path|classify(&issued,d,nonce,[1;32],1,[4;32]).unwrap();assert_eq!(check(&spent),"VALID_CONSUMPTION_HOLD");let receipt=fs::read(spent.join(hex(&nonce))).unwrap();let sig=fs::read(base.join("signature")).unwrap();
 for n in [0,1,8,100,receipt.len()-1]{let d=base.join(format!("partial-{n}"));fs::create_dir(&d).unwrap();reserve(&d,nonce,&receipt[..n]).unwrap();assert_eq!(check(&d),"INCOMPLETE_OR_INVALID_HOLD");assert!(consume(&issued,&d,nonce,&key,&sig,100,[1;32],1,[4;32]).is_err());assert_eq!(fs::read(d.join(hex(&nonce))).unwrap(),receipt[..n]);}
 fs::remove_dir_all(base).unwrap();
 }
}
