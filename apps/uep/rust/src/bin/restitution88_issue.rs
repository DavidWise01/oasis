//! RESTITUTION-88 test-only fault injection: operator-pinned append-only issuance. .dlw
use sha2::{Sha256,Digest};
use std::{fs::{self,File,OpenOptions},io::{Read,Write},path::Path,time::{SystemTime,UNIX_EPOCH}};
fn boundary(label:&str){if std::env::var("R88_STOP").ok().as_deref()==Some(label){println!("BOUNDARY {label}");std::io::stdout().flush().unwrap();loop{std::thread::park();}}}
type R<T>=Result<T,Box<dyn std::error::Error>>;
fn hex(b:&[u8])->String{b.iter().map(|v|format!("{v:02x}")).collect()}
fn issue(reg:&Path,key:&Path,root:u8,ttl:u64)->R<()>{
 if !(1..=3).contains(&root)||ttl==0||ttl>900{return Err("policy".into())}
 let der=fs::read(key)?;
 if der.len()!=44||der[..12]!=[0x30,0x2a,0x30,0x05,0x06,0x03,0x2b,0x65,0x70,0x03,0x21,0x00]{return Err("key format".into())}
 let fp=Sha256::digest(&der);
 // Registry pins are provisioned out of band, never by this issuer.
 if fs::read(reg.join(format!("root-{root}.pin")))?!=fp[..]{return Err("unapproved key".into())}
 let now=SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs();
 let mut nonce=[0u8;32];File::open("/dev/urandom")?.read_exact(&mut nonce)?;
 if nonce==[0;32]{return Err("zero nonce".into())}
 let mut record=vec![root];record.extend(nonce);record.extend(now.to_be_bytes());record.extend(now.checked_add(ttl).ok_or("overflow")?.to_be_bytes());record.extend(fp);
 let path=reg.join("issued").join(hex(&nonce));
 // Exclusive directory creation reserves the nonce globally within this registry.
 fs::create_dir(&path)?;boundary("reserved");
 for (name,bytes) in [("key.der",der.as_slice()),("challenge.bin",record.as_slice())]{
 let mut f=OpenOptions::new().write(true).create_new(true).open(path.join(name))?;
 f.write_all(&bytes[..bytes.len()/2])?;boundary(if name=="key.der"{"partial-key"}else{"partial-challenge"});f.write_all(&bytes[bytes.len()/2..])?;f.sync_all()?;boundary(if name=="key.der"{"key-synced"}else{"challenge-synced"});
 }
 File::open(&path)?.sync_all()?;File::open(reg.join("issued"))?.sync_all()?;boundary("issued-synced");
 println!("{}",hex(&nonce));Ok(())
}
fn main()->R<()>{let a:Vec<_>=std::env::args().collect();if a.len()!=5{return Err("registry key root ttl".into())}issue(Path::new(&a[1]),Path::new(&a[2]),a[3].parse()?,a[4].parse()?)}
