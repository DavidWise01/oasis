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
fn main(){println!("EXTERNAL_CUSTODY_UNPROVISIONED_HOLD");std::process::exit(1);}
#[cfg(test)]
mod tests{
 use super::*;
 #[test]fn canonical_and_time(){let b=encode([1;32],1,[2;32],[3;32],[4;32],100,1000).unwrap();assert_eq!(b.len(),DOMAIN.len()+209);assert_eq!(&b[DOMAIN.len()..DOMAIN.len()+32],&decode(GENESIS).unwrap());assert!(!current(&b,99));assert!(current(&b,100));assert!(current(&b,999));assert!(!current(&b,1000));assert!(!current(&b[..b.len()-1],100));for (s,t) in [(0,900),(4,900),(1,0),(1,901)]{assert!(encode([1;32],s,[2;32],[3;32],[4;32],100,100+t).is_err());}}
 #[test]fn durable_unique_issuance(){let dir=std::env::temp_dir().join(format!("r104-{}-{}",std::process::id(),SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_nanos()));fs::create_dir(&dir).unwrap();for _ in 0..32{let b=issue(&dir,[1;32],2,[2;32],[4;32],900).unwrap();let off=DOMAIN.len()+129;let nonce:[u8;32]=b[off..off+32].try_into().unwrap();let p=dir.join(hex(&nonce));assert_eq!(fs::read(&p).unwrap(),b);assert!(reserve(&dir,nonce,&b).is_err());assert_eq!(fs::read(p).unwrap(),b);}assert_eq!(fs::read_dir(&dir).unwrap().count(),32);fs::remove_dir_all(dir).unwrap();}
}
