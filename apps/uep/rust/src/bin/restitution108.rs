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
 persist_receipt(spent,nonce,&receipt)?;Ok(())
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

fn boundary(n:u8){
 #[cfg(test)]
 if std::env::var("R108_BOUNDARY").ok().as_deref()==Some(&n.to_string()){
 use std::io::Write;println!("BOUNDARY:{n}");std::io::stdout().flush().unwrap();loop{std::thread::park();}
 }
 let _=n;
}
fn persist_receipt(dir:&Path,nonce:[u8;32],b:&[u8])->R<()>{
 boundary(0);let mut f=OpenOptions::new().write(true).create_new(true).open(dir.join(hex(&nonce)))?;boundary(1);
 let mid=b.len()/2;f.write_all(&b[..mid])?;boundary(2);f.write_all(&b[mid..])?;boundary(3);f.sync_all()?;boundary(4);File::open(dir)?.sync_all()?;boundary(5);Ok(())
}
#[cfg(test)]
mod interruption{
 use super::*;use std::io::BufRead;use std::os::unix::process::ExitStatusExt;
 #[test]fn child(){if let Ok(base)=std::env::var("R108_CHILD"){let p=std::path::PathBuf::from(base);consume(&p.join("issued"),&p.join("spent"),[3;32],&fs::read(p.join("public.der")).unwrap(),&fs::read(p.join("signature")).unwrap(),100,[1;32],1,[4;32]).unwrap();}}
 #[test]fn kill_boundaries(){
 let root=std::path::PathBuf::from(std::env::var("R108_OUTPUT").unwrap());let keypath=root.join("private.pem");
 let cmd=|args:&[&str]|assert!(std::process::Command::new("openssl").current_dir(&root).args(args).output().unwrap().status.success());
 cmd(&["genpkey","-algorithm","ED25519","-out","private.pem"]);cmd(&["pkey","-in","private.pem","-pubout","-outform","DER","-out","public.der"]);
 let key=fs::read(root.join("public.der")).unwrap();let nonce=[3;32];let b=encode([1;32],1,Sha256::digest(&key).into(),nonce,[4;32],100,1000).unwrap();fs::write(root.join("message"),&b).unwrap();cmd(&["pkeyutl","-sign","-inkey","private.pem","-rawin","-in","message","-out","signature"]);fs::remove_file(keypath).unwrap();let sig=fs::read(root.join("signature")).unwrap();
 for n in 0..6u8{
 let base=root.join(format!("boundary-{n}"));fs::create_dir(&base).unwrap();let issued=base.join("issued");let spent=base.join("spent");fs::create_dir(&issued).unwrap();fs::create_dir(&spent).unwrap();reserve(&issued,nonce,&b).unwrap();fs::write(base.join("public.der"),&key).unwrap();fs::write(base.join("signature"),&sig).unwrap();
 let mut child=std::process::Command::new(std::env::current_exe().unwrap()).args(["--exact","interruption::child","--nocapture"]).env("R108_CHILD",&base).env("R108_BOUNDARY",n.to_string()).stdout(std::process::Stdio::piped()).spawn().unwrap();
 let stdout=child.stdout.take().unwrap();let (tx,rx)=std::sync::mpsc::channel();std::thread::spawn(move||{for line in std::io::BufReader::new(stdout).lines().map_while(Result::ok){if line.starts_with("BOUNDARY:"){let _=tx.send(line);break}}});
 let reached=rx.recv_timeout(std::time::Duration::from_secs(20));child.kill().unwrap();let status=child.wait().unwrap();assert_eq!(status.signal(),Some(9));assert_eq!(reached.unwrap(),format!("BOUNDARY:{n}"));
 let p=spent.join(hex(&nonce));let before=fs::read(&p).ok();let decision=classify(&issued,&spent,nonce,[1;32],1,[4;32]).unwrap();
 assert_eq!(decision,if n==0{"NO_RECEIPT_OBSERVED"}else if n<3{"INCOMPLETE_OR_INVALID_HOLD"}else{"VALID_CONSUMPTION_HOLD"});
 let size=8+b.len()+44+64+8+32;assert_eq!(before.as_ref().map(Vec::len),match n{0=>None,1=>Some(0),2=>Some(size/2),_=>Some(size)});
 // A pre-reservation crash leaves no consumption; do not retry automatically.
 if n>0{assert!(consume(&issued,&spent,nonce,&key,&sig,100,[1;32],1,[4;32]).is_err());assert_eq!(fs::read(&p).unwrap(),before.unwrap());}
 fs::write(base.join("observation.txt"),format!("boundary={n}\nsignal=9\nclassification={decision}\n")).unwrap();
 println!("boundary={n} SIGKILL {decision}");
 }
 }
}
