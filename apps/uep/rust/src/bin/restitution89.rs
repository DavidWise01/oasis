//! RESTITUTION-89: write-once quarantine witness; offline, protected storage. .dlw
use sha2::{Digest,Sha256};
use std::{fs::{self,File,OpenOptions},io::{Read,Write},path::Path,process::Command};
type R<T>=Result<T,Box<dyn std::error::Error>>;
fn hex(b:&[u8])->String{b.iter().map(|x|format!("{x:02x}")).collect()}
fn field(h:&mut Sha256,b:&[u8]){h.update((b.len() as u64).to_be_bytes());h.update(b)}
fn capture(h:&mut Sha256,p:&Path)->R<()>{
 match fs::symlink_metadata(p){
 Err(e) if e.kind()==std::io::ErrorKind::NotFound=>field(h,b"missing"),
 Err(e)=>return Err(e.into()),
 Ok(m) if m.is_file()&&m.len()<=1048576=>{
 let mut b=Vec::new();File::open(p)?.take(1048577).read_to_end(&mut b)?;
 if b.len()>1048576||b.len() as u64!=m.len(){return Err("unstable file".into())}
 field(h,b"file");field(h,&b);
 },
 Ok(_)=>return Err("unsupported evidence type or size".into())
 }Ok(())
}
fn snapshot(reg:&Path,receipts:&Path,id:&str)->R<String>{
 let mut h=Sha256::new();field(&mut h,b"OASIS/RESTITUTION/QUARANTINE/v1");field(&mut h,id.as_bytes());
 for name in ["key.der","challenge.bin"]{field(&mut h,name.as_bytes());capture(&mut h,&reg.join("issued").join(id).join(name))?;}
 for root in 1..=3{let name=format!("root-{root}.pin");field(&mut h,name.as_bytes());capture(&mut h,&reg.join(name))?;}
 field(&mut h,b"receipt");capture(&mut h,&receipts.join(id))?;
 Ok(hex(&h.finalize()))
}
fn record(classifier:&Path,reg:&Path,receipts:&Path,ledger:&Path,id:&str)->R<&'static str>{
 if id.len()!=64||!id.bytes().all(|b|b.is_ascii_digit()||(b'a'..=b'f').contains(&b)){return Err("invalid nonce".into())}
 if !fs::symlink_metadata(reg.join("issued").join(id))?.is_dir(){return Err("not reserved".into())}
 let before=snapshot(reg,receipts,id)?;
 let x=Command::new(classifier).arg(reg).arg(receipts).arg(id).output()?;
 if !x.status.success(){return Err("classifier failure".into())}
 let label=std::str::from_utf8(&x.stdout)?.trim();
 if snapshot(reg,receipts,id)?!=before{return Err("evidence changed".into())}
 if !["QUARANTINE_ISSUANCE","QUARANTINE_RECEIPT","QUARANTINE_REGISTRY"].contains(&label){return Ok("NOT_QUARANTINED")}
 let body=format!("RESTITUTION-89/v1\nnonce={id}\nclass={label}\nevidence_sha256={before}\n");
 let path=ledger.join(id);
 let mut f=match OpenOptions::new().write(true).create_new(true).open(&path){
 Ok(f)=>f,Err(e) if e.kind()==std::io::ErrorKind::AlreadyExists=>{
 return Ok(if fs::read(&path)?==body.as_bytes(){"ALREADY_RECORDED"}else{"CONFLICT_HOLD"})
 },Err(e)=>return Err(e.into())};
 f.write_all(body.as_bytes())?;f.sync_all()?;File::open(ledger)?.sync_all()?;Ok("RECORDED")
}
fn main()->R<()>{let a:Vec<_>=std::env::args().collect();if a.len()!=6{return Err("classifier registry receipts ledger nonce".into())}println!("{}",record(Path::new(&a[1]),Path::new(&a[2]),Path::new(&a[3]),Path::new(&a[4]),&a[5])?);Ok(())}
