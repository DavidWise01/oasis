//! RESTITUTION-88 test-only fault injection: issued challenge verification bound to operator registry. .dlw
//! Operator-controlled registry and state directory required; no custody inference.
use sha2::{Digest,Sha256};
use std::{fs::{self,File,OpenOptions},io::Write,path::Path,process::{Command,Stdio},time::{SystemTime,UNIX_EPOCH}};
fn boundary(label:&str){if std::env::var("R88_STOP").ok().as_deref()==Some(label){println!("BOUNDARY {label}");std::io::stdout().flush().unwrap();loop{std::thread::park();}}}
type R<T>=Result<T,Box<dyn std::error::Error>>;
const DOMAIN:&[u8]=b"OASIS/RESTITUTION/ENROLL/v1\0";
fn verify(registry:&Path,id:&str,submitted:&Path,state:&Path,now:u64)->R<bool>{
 if id.len()!=64||!id.bytes().all(|b|b.is_ascii_digit()||(b'a'..=b'f').contains(&b)){return Ok(false)}
 let reg=registry.join("issued").join(id);
 // Trusted record: root byte, 32-byte nonce, issued u64 BE, expires u64 BE, key SHA256.
 let record=fs::read(reg.join("challenge.bin"))?;
 if record.len()!=81||!(1..=3).contains(&record[0])||record[1..33].iter().all(|&v|v==0){return Ok(false)}
 let nonce:String=record[1..33].iter().map(|b|format!("{b:02x}")).collect();
 if nonce!=id||fs::read(registry.join(format!("root-{}.pin",record[0])))?!=record[49..81]{return Ok(false)}
 let issued=u64::from_be_bytes(record[33..41].try_into()?);
 let expires=u64::from_be_bytes(record[41..49].try_into()?);
 if expires<=issued||expires-issued>900||now<issued||now>=expires{return Ok(false)}
 let key=fs::read(reg.join("key.der"))?;
 // Ed25519 canonical SPKI: fixed prefix, 32-byte raw key.
 if key.len()!=44||key[..12]!=[0x30,0x2a,0x30,0x05,0x06,0x03,0x2b,0x65,0x70,0x03,0x21,0x00]||Sha256::digest(&key)[..]!=record[49..81]{return Ok(false)}
 let sig=fs::read(submitted)?;
 if sig.len()!=64{return Ok(false)}
 let mut msg=DOMAIN.to_vec();msg.extend(&record);
 let temp=state.join(format!(".verify-{}",std::process::id()));fs::create_dir(&temp)?;
 let result=(||->R<bool>{
 fs::write(temp.join("key.der"),&key)?;fs::write(temp.join("msg"),&msg)?;fs::write(temp.join("sig"),&sig)?;
 Ok(Command::new("openssl").args(["pkeyutl","-verify","-pubin","-keyform","DER","-inkey"]).arg(temp.join("key.der")).args(["-rawin","-in"]).arg(temp.join("msg")).arg("-sigfile").arg(temp.join("sig")).stdout(Stdio::null()).stderr(Stdio::null()).status()?.success())
 })();fs::remove_dir_all(&temp)?;if !result?{return Ok(false)}

 let mut f=match OpenOptions::new().write(true).create_new(true).open(state.join(id)){
 Ok(f)=>f,Err(e) if e.kind()==std::io::ErrorKind::AlreadyExists=>return Ok(false),Err(e)=>return Err(e.into())};
 boundary("receipt-created");f.write_all(&record)?;boundary("receipt-record");f.write_all(&sig)?;f.sync_all()?;boundary("receipt-synced");File::open(state)?.sync_all()?;boundary("receipt-dir-synced");Ok(true)
}
fn main()->R<()>{
 let a:Vec<_>=std::env::args_os().collect();if a.len()!=5{return Err("trusted-registry nonce signature state".into())}
 let now=SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs();
 println!("{}",if verify(Path::new(&a[1]),a[2].to_str().ok_or("nonce")?,Path::new(&a[3]),Path::new(&a[4]),now)?{"POSSESSION_VERIFIED"}else{"REJECT"});Ok(())
}
