//! RESTITUTION-87: read-only crash residue classification; no nonce recycling. .dlw
use sha2::{Digest,Sha256};
use std::{fs, path::Path, process::{Command,Stdio}};
fn read(p:&Path,n:usize)->Option<Vec<u8>>{let m=fs::symlink_metadata(p).ok()?;if !m.is_file()||m.len()!=n as u64{return None}let b=fs::read(p).ok()?;if b.len()!=n{return None}Some(b)}
fn classify(reg:&Path,receipts:&Path,id:&str)->&'static str{
 if id.len()!=64||!id.bytes().all(|b|b.is_ascii_digit()||(b'a'..=b'f').contains(&b)){return "INVALID_ID"}
 let dir=reg.join("issued").join(id);
 if !fs::symlink_metadata(&dir).map(|m|m.is_dir()).unwrap_or(false){return "UNISSUED"}
 let Some(key)=read(&dir.join("key.der"),44) else{return "QUARANTINE_ISSUANCE"};
 let Some(record)=read(&dir.join("challenge.bin"),81) else{return "QUARANTINE_ISSUANCE"};
 let nonce:String=record[1..33].iter().map(|v|format!("{v:02x}")).collect();
 let issued=u64::from_be_bytes(record[33..41].try_into().unwrap());
 let expires=u64::from_be_bytes(record[41..49].try_into().unwrap());
 if nonce!=id||record[1..33].iter().all(|&v|v==0)||!(1..=3).contains(&record[0])||expires<=issued||expires-issued>900||key[..12]!=[0x30,0x2a,0x30,0x05,0x06,0x03,0x2b,0x65,0x70,0x03,0x21,0x00]||Sha256::digest(&key)[..]!=record[49..81]{return "QUARANTINE_ISSUANCE"}
 if read(&reg.join(format!("root-{}.pin",record[0])),32).as_deref()!=Some(&record[49..81]){return "QUARANTINE_REGISTRY"}
 let p=receipts.join(id);
 match fs::symlink_metadata(&p){Err(e) if e.kind()==std::io::ErrorKind::NotFound=>return "ISSUED_UNCONSUMED",Err(_)=>return "QUARANTINE_RECEIPT",Ok(_)=>()}
 let Some(receipt)=read(&p,145) else{return "QUARANTINE_RECEIPT"};
 if receipt[..81]!=record{return "QUARANTINE_RECEIPT"}
 // Verify exact snapshots in isolated temporary directory; original evidence read-only.
 let temp=std::env::temp_dir().join(format!("restitution87-{}",std::process::id()));
 if fs::create_dir(&temp).is_err(){return "HOLD_VERIFIER"}
 let good=(||->std::io::Result<bool>{
 let mut msg=b"OASIS/RESTITUTION/ENROLL/v1\0".to_vec();msg.extend(&record);
 fs::write(temp.join("msg"),msg)?;fs::write(temp.join("key"),key)?;fs::write(temp.join("sig"),&receipt[81..])?;
 Ok(Command::new("openssl").args(["pkeyutl","-verify","-pubin","-keyform","DER","-inkey"]).arg(temp.join("key")).args(["-rawin","-in"]).arg(temp.join("msg")).arg("-sigfile").arg(temp.join("sig")).stdout(Stdio::null()).stderr(Stdio::null()).status()?.success())
 })();let _=fs::remove_dir_all(&temp);
 match good{Ok(true)=>"SIGNED_RECEIPT_PRESENT",Ok(false)=>"QUARANTINE_RECEIPT",Err(_)=>"HOLD_VERIFIER"}
}
fn main(){let a:Vec<_>=std::env::args().collect();assert_eq!(a.len(),4,"registry receipts nonce");println!("{}",classify(Path::new(&a[1]),Path::new(&a[2]),&a[3]));}
