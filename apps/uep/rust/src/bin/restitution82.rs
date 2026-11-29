//! RESTITUTION-82: native Rust admission control; OpenSSL Ed25519 backend. .dlw
use sha2::{Digest,Sha256};
use std::{fs::{self,OpenOptions,File},io::Write,path::Path,process::{Command,Stdio}};
const PIN:&str="667190a55cced3ea80e3d8b675c4a8330e7ae92f4f70ba04e52399e538a306ba";
fn hex(b:&[u8])->String{b.iter().map(|x|format!("{x:02x}")).collect()}
fn admit(package:&Path,witness:&Path,state:&Path)->Result<bool,Box<dyn std::error::Error>>{
 let b=fs::read(package)?;
 if b.len()<208||b.len()>1048576{return Ok(false)}
 let digest=Sha256::digest(&b);
 if hex(&digest)!=PIN||u64::from_be_bytes(b[..8].try_into()?)!=1260{return Ok(false)}
 let mut keys=std::collections::BTreeSet::new();
 for r in 1..=3u8{
 let pubkey=witness.join(format!("w{r}.pem"));let signature=witness.join(format!("w{r}.sig"));
 let der=Command::new("openssl").args(["pkey","-pubin","-in"]).arg(&pubkey).args(["-outform","DER"]).output()?;
 if !der.status.success()||!keys.insert(der.stdout){return Ok(false)}
 if fs::metadata(&signature)?.len()!=64{return Ok(false)}
 let mut msg=b"OASIS/RESTITUTION/WITNESS/v1\0".to_vec();msg.push(r);msg.extend(1260u64.to_be_bytes());msg.extend(digest);
 // OpenSSL raw Ed25519 needs a seekable input. Exclusive temp directory per process.
 let temp=state.join(format!(".verify-{}-{r}",std::process::id()));fs::create_dir(&temp)?;
 let result=(||->Result<bool,Box<dyn std::error::Error>>{
 let m=temp.join("msg");fs::write(&m,&msg)?;
 Ok(Command::new("openssl").args(["pkeyutl","-verify","-pubin","-inkey"]).arg(&pubkey).args(["-rawin","-in"]).arg(m).arg("-sigfile").arg(&signature).stdout(Stdio::null()).stderr(Stdio::null()).status()?.success())
 })();fs::remove_dir_all(&temp)?;
 if !result?{return Ok(false)}
 }
 let mut f=match OpenOptions::new().write(true).create_new(true).open(state.join("1260")){
 Ok(f)=>f,Err(e) if e.kind()==std::io::ErrorKind::AlreadyExists=>return Ok(false),Err(e)=>return Err(e.into())};
 writeln!(f,"{PIN}")?;f.sync_all()?;File::open(state)?.sync_all()?;Ok(true)
}
fn main()->Result<(),Box<dyn std::error::Error>>{
 let a:Vec<_>=std::env::args_os().collect();if a.len()!=4{return Err("package witness state".into())}
 println!("{}",if admit(Path::new(&a[1]),Path::new(&a[2]),Path::new(&a[3]))?{"ADMIT"}else{"REJECT"});Ok(())
}
