//! RESTITUTION-83: pinned DER trust registry separate from submitted signatures. .dlw
use sha2::{Digest,Sha256};
use std::{fs::{self,OpenOptions,File},io::Write,path::Path,process::{Command,Stdio}};
const PIN:&str="667190a55cced3ea80e3d8b675c4a8330e7ae92f4f70ba04e52399e538a306ba";
fn hex(b:&[u8])->String{b.iter().map(|x|format!("{x:02x}")).collect()}
const KEYS:[&str;3]=["c58c668c977e949fed8ddb954b987b5404d24a52f9e91fe5ba16105be0774cb8","3fbb7eb4231ee872e1ed4ebb9d27390b5326e212944c8f6af5f645a2abbca7f2","6d78a1e4e63757c8ab75fb1e8221783e0e871d1644e3a9d5b36632b102546b39"];
fn admit(package:&Path,registry:&Path,witness:&Path,state:&Path)->Result<bool,Box<dyn std::error::Error>>{
 let b=fs::read(package)?;
 if b.len()<208||b.len()>1048576{return Ok(false)}
 let digest=Sha256::digest(&b);
 if hex(&digest)!=PIN||u64::from_be_bytes(b[..8].try_into()?)!=1260{return Ok(false)}
 let mut keys=std::collections::BTreeSet::new();
 for r in 1..=3u8{
 let pubkey=registry.join(format!("w{r}.pem"));let signature=witness.join(format!("w{r}.sig"));
 let der=Command::new("openssl").args(["pkey","-pubin","-in"]).arg(&pubkey).args(["-outform","DER"]).output()?;
 if !der.status.success()||hex(&Sha256::digest(&der.stdout))!=KEYS[(r-1) as usize]||!keys.insert(der.stdout){return Ok(false)}
 if fs::metadata(&signature)?.len()!=64{return Ok(false)}
 let mut msg=b"OASIS/RESTITUTION/WITNESS/v1\0".to_vec();msg.push(r);msg.extend(1260u64.to_be_bytes());msg.extend(digest);
 // OpenSSL raw Ed25519 needs a seekable input. Exclusive temp directory per process.
 let temp=state.join(format!(".verify-{}-{r}",std::process::id()));fs::create_dir(&temp)?;
 let result=(||->Result<bool,Box<dyn std::error::Error>>{
 let m=temp.join("msg");fs::write(&m,&msg)?;
 let key=temp.join("key.der");let der=Command::new("openssl").args(["pkey","-pubin","-in"]).arg(&pubkey).args(["-outform","DER"]).output()?;if !der.status.success()||hex(&Sha256::digest(&der.stdout))!=KEYS[(r-1) as usize]{return Ok(false)}fs::write(&key,der.stdout)?;
 Ok(Command::new("openssl").args(["pkeyutl","-verify","-pubin","-inkey"]).arg(&key).args(["-keyform","DER","-rawin","-in"]).arg(m).arg("-sigfile").arg(&signature).stdout(Stdio::null()).stderr(Stdio::null()).status()?.success())
 })();fs::remove_dir_all(&temp)?;
 if !result?{return Ok(false)}
 }
 let mut f=match OpenOptions::new().write(true).create_new(true).open(state.join("1260")){
 Ok(f)=>f,Err(e) if e.kind()==std::io::ErrorKind::AlreadyExists=>return Ok(false),Err(e)=>return Err(e.into())};
 writeln!(f,"{PIN}")?;f.sync_all()?;File::open(state)?.sync_all()?;Ok(true)
}
fn main()->Result<(),Box<dyn std::error::Error>>{
 let a:Vec<_>=std::env::args_os().collect();if a.len()!=5{return Err("package registry witness state".into())}
 println!("{}",if admit(Path::new(&a[1]),Path::new(&a[2]),Path::new(&a[3]),Path::new(&a[4]))?{"ADMIT"}else{"REJECT"});Ok(())
}
