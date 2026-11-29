//! RESTITUTION-94: three-witness successor authorization; fixed genesis and epoch 7. .dlw
use sha2::{Digest,Sha256};
use std::{fs::{self,File,OpenOptions},io::{Read,Write},path::Path};
type R<T>=Result<T,Box<dyn std::error::Error>>;
const DOMAIN:&[u8]=b"OASIS/RESTITUTION/QUARANTINE/CHAIN/v1\0";
const HEADER:&[u8]=b"R91CHAIN";
const FRAME:usize=97;
const MAX:usize=65536;
fn hex(b:&[u8])->String{b.iter().map(|v|format!("{v:02x}")).collect()}
fn unhex(s:&str)->R<[u8;32]>{
 if s.len()!=64||!s.bytes().all(|b|b.is_ascii_digit()||(b'a'..=b'f').contains(&b)){return Err("invalid hex".into())}
 let mut b=[0;32];for i in 0..32{b[i]=u8::from_str_radix(&s[i*2..i*2+2],16)?;}Ok(b)
}
fn parse(raw:&[u8],name:&str)->R<[u8;65]>{
 let s=std::str::from_utf8(raw)?;
 let lines:Vec<_>=s.split('\n').collect();
 if lines.len()!=5||lines[0]!="RESTITUTION-89/v1"||!lines[4].is_empty(){return Err("record syntax".into())}
 let nonce=lines[1].strip_prefix("nonce=").ok_or("nonce")?;
 if nonce!=name{return Err("identity mismatch".into())}
 let class=match lines[2]{"class=QUARANTINE_ISSUANCE"=>1,"class=QUARANTINE_RECEIPT"=>2,"class=QUARANTINE_REGISTRY"=>3,_=>return Err("class".into())};
 let evidence=unhex(lines[3].strip_prefix("evidence_sha256=").ok_or("digest")?)?;
 let mut out=[0;65];out[..32].copy_from_slice(&unhex(nonce)?);out[32]=class;out[33..].copy_from_slice(&evidence);Ok(out)
}
fn step(prev:[u8;32],n:u64,record:&[u8])->[u8;32]{let mut h=Sha256::new();h.update(DOMAIN);h.update(prev);h.update(n.to_be_bytes());h.update(record);h.finalize().into()}
fn load(p:&Path,limit:usize)->R<Vec<u8>>{let m=fs::symlink_metadata(p)?;if !m.is_file()||m.len()>limit as u64{return Err("file type or bound".into())}let mut b=Vec::new();File::open(p)?.take(limit as u64+1).read_to_end(&mut b)?;if b.len()>limit{return Err("bound".into())}Ok(b)}
fn validate(b:&[u8])->R<([u8;32],std::collections::BTreeSet<[u8;32]>)>{
 if !b.starts_with(HEADER)||(b.len()-8)%FRAME!=0||(b.len()-8)/FRAME>MAX{return Err("chain framing".into())}
 let mut head:[u8;32]=Sha256::digest(DOMAIN).into();let mut seen=std::collections::BTreeSet::new();
 for (i,r) in b[8..].chunks_exact(FRAME).enumerate(){if !(1..=3).contains(&r[32])||!seen.insert(r[..32].try_into()?){return Err("record class or duplicate".into())}head=step(head,(i+1) as u64,&r[..65]);if head!=r[65..]{return Err("chain mismatch".into())}}
 Ok((head,seen))
}
fn save(p:&Path,b:&[u8])->R<()>{let mut f=OpenOptions::new().write(true).create_new(true).open(p)?;f.write_all(b)?;f.sync_all()?;File::open(p.parent().filter(|x|!x.as_os_str().is_empty()).unwrap_or(Path::new(".")))?.sync_all()?;Ok(())}
fn build(dir:&Path,prior:Option<(&Path,[u8;32])>,out:&Path)->R<()>{
 let mut b=HEADER.to_vec();
 if let Some((p,expected))=prior{b=load(p,8+MAX*FRAME)?;if validate(&b)?.0!=expected{return Err("external prior head mismatch".into())}}
 let (mut head,mut seen)=validate(&b)?;
 let mut rows=std::collections::BTreeMap::new();
 for e in fs::read_dir(dir)?{let e=e?;if rows.len()>=MAX{return Err("record count".into())}let name=e.file_name().into_string().map_err(|_|"filename")?;let r=parse(&load(&e.path(),512)?,&name)?;rows.insert(name,r);}
 // Existing history must be represented exactly in the ledger; no deletion or rewrite.
 for r in b[8..].chunks_exact(FRAME){let name=hex(&r[..32]);if rows.get(&name).map(|x|x.as_slice())!=Some(&r[..65]){return Err("prior record missing or modified".into())}}
 for r in rows.values(){let id:[u8;32]=r[..32].try_into()?;if seen.insert(id){let n=(b.len()-8)/FRAME+1;if n>MAX{return Err("chain count".into())}head=step(head,n as u64,r);b.extend(r);b.extend(head);}}
 validate(&b)?;save(out,&b)?;println!("{}",hex(&head));Ok(())
}
const GENESIS:&str="29d3814f282b97d678a492d06b69a27f5775c32ffeab7006fe20fef646d28709";
const GENESIS_BYTES:usize=590;
const AUTH:&[u8]=b"OASIS/RESTITUTION/SUCCESSOR/v1\0";
const ROOTS:[&str;3]=["c58c668c977e949fed8ddb954b987b5404d24a52f9e91fe5ba16105be0774cb8","3fbb7eb4231ee872e1ed4ebb9d27390b5326e212944c8f6af5f645a2abbca7f2","6d78a1e4e63757c8ab75fb1e8221783e0e871d1644e3a9d5b36632b102546b39"];
fn authorize(p:&Path,registry:&Path,sigs:&Path,state:&Path,roots:[[u8;32];3])->R<&'static str>{
 let b=load(p,8+MAX*FRAME)?;let (head,_)=validate(&b)?;
 if b.len()!=GENESIS_BYTES+FRAME||validate(&b[..GENESIS_BYTES])?.0!=unhex(GENESIS)?{return Ok("ANCESTRY_REJECT")}
 if roots[0]==roots[1]||roots[0]==roots[2]||roots[1]==roots[2]{return Ok("KEY_REJECT")}
 let mut common=AUTH.to_vec();common.extend(unhex(GENESIS)?);common.extend(head);common.extend(7u64.to_be_bytes());for root in roots{common.extend(root);}
 let temp=state.join(format!(".verify-{}",std::process::id()));fs::create_dir(&temp)?;
 let mut certificate=common.clone();
 let verified=(||->R<bool>{
 for i in 0..3{
 let key=load(&registry.join(format!("w{}.der",i+1)),44)?;
 if key.len()!=44||key[..12]!=[0x30,0x2a,0x30,0x05,0x06,0x03,0x2b,0x65,0x70,0x03,0x21,0x00]||Sha256::digest(&key)[..]!=roots[i]{return Ok(false)}
 let sig=load(&sigs.join(format!("w{}.sig",i+1)),64)?;if sig.len()!=64{return Ok(false)}
 let mut msg=common.clone();msg.push((i+1) as u8);
 certificate.extend(&key);certificate.extend(&sig);
 fs::write(temp.join("key"),key)?;fs::write(temp.join("sig"),sig)?;fs::write(temp.join("msg"),msg)?;
 if !std::process::Command::new("openssl").args(["pkeyutl","-verify","-pubin","-keyform","DER","-inkey"]).arg(temp.join("key")).args(["-rawin","-in"]).arg(temp.join("msg")).arg("-sigfile").arg(temp.join("sig")).output()?.status.success(){return Ok(false)}
 }Ok(true)
 })();fs::remove_dir_all(&temp)?;if !verified?{return Ok("SIGNATURE_REJECT")}
 let path=state.join("epoch-7");
 let mut f=match OpenOptions::new().write(true).create_new(true).open(&path){Ok(f)=>f,Err(e) if e.kind()==std::io::ErrorKind::AlreadyExists=>return Ok("FORK_OR_REPLAY_HOLD"),Err(e)=>return Err(e.into())};
 f.write_all(&certificate)?;f.sync_all()?;File::open(state)?.sync_all()?;Ok("AUTHORIZED_TEST_SCOPE")
}
#[cfg(not(test))]
fn main()->R<()>{let a:Vec<_>=std::env::args().collect();if a.len()!=5{return Err("chain registry signatures state".into())}let roots=[unhex(ROOTS[0])?,unhex(ROOTS[1])?,unhex(ROOTS[2])?];println!("{}",authorize(Path::new(&a[1]),Path::new(&a[2]),Path::new(&a[3]),Path::new(&a[4]),roots)?);Ok(())}
#[cfg(test)]
mod tests {
 use super::*;
 fn cmd(args:&[&str]) {assert!(std::process::Command::new("openssl").args(args).output().unwrap().status.success());}
 #[test]
 fn signed_fork_race() {
 let base=std::path::PathBuf::from(std::env::var("R96_FIXTURE").unwrap());
 let g=fs::read(base.join("genesis.bin")).unwrap();
 let (prev,seen)=validate(&g).unwrap();assert_eq!(prev,unhex(GENESIS).unwrap());
 let reg=base.join("registry");fs::create_dir(&reg).unwrap();
 let mut roots=[[0u8;32];3];
 for i in 0..3 {
 let k=base.join(format!("private-{}",i+1));let p=reg.join(format!("w{}.der",i+1));
 cmd(&["genpkey","-algorithm","ED25519","-out",k.to_str().unwrap()]);
 cmd(&["pkey","-in",k.to_str().unwrap(),"-pubout","-outform","DER","-out",p.to_str().unwrap()]);
 roots[i]=Sha256::digest(fs::read(p).unwrap()).into();
 }
 let mut forks=vec![];
 for i in 1..=4u8 {
 let mut rec=[i;65];rec[32]=3;assert!(!seen.contains(&<[u8;32]>::try_from(&rec[..32]).unwrap()));
 let head=step(prev,7,&rec);let mut b=g.clone();b.extend(rec);b.extend(head);
 let p=base.join(format!("fork-{i}.bin"));fs::write(&p,b).unwrap();
 let sigs=base.join(format!("sigs-{i}"));fs::create_dir(&sigs).unwrap();
 let mut common=AUTH.to_vec();common.extend(prev);common.extend(head);common.extend(7u64.to_be_bytes());for root in roots{common.extend(root);}
 for j in 1..=3 {let mut msg=common.clone();msg.push(j);let m=base.join("message");fs::write(&m,msg).unwrap();let k=base.join(format!("private-{j}"));let sig=sigs.join(format!("w{j}.sig"));cmd(&["pkeyutl","-sign","-inkey",k.to_str().unwrap(),"-rawin","-in",m.to_str().unwrap(),"-out",sig.to_str().unwrap()]);}
 forks.push((p,sigs,common));
 }
 for j in 1..=3 {fs::remove_file(base.join(format!("private-{j}"))).unwrap();}
 let bad=base.join("bad");fs::create_dir(&bad).unwrap();
 assert_eq!(authorize(&forks[0].0,&reg,&forks[1].1,&bad,roots).unwrap(),"SIGNATURE_REJECT");
 assert_eq!(authorize(&forks[0].0,&reg,&forks[0].1,&bad,[roots[0];3]).unwrap(),"KEY_REJECT");
 assert!(!bad.join("epoch-7").exists());
 // Each contender uses a separate child test process, not threads sharing a PID.
 for round in 0..10 {
 let state=base.join(format!("race-{round}"));fs::create_dir(&state).unwrap();
 let mut children=vec![];
 for i in 0..8 {let f=&forks[i%4];children.push(std::process::Command::new(std::env::current_exe().unwrap()).args(["--exact","tests::child","--nocapture"]).env("R96_CHILD","1").env("R96_CHAIN",&f.0).env("R96_SIGS",&f.1).env("R96_REG",&reg).env("R96_STATE",&state).env("R96_ROOTS",roots.iter().map(|r|hex(r)).collect::<Vec<_>>().join(",")).stdout(std::process::Stdio::piped()).spawn().unwrap());}
 let mut wins=0;let mut holds=0;
 for c in children{let o=c.wait_with_output().unwrap();assert!(o.status.success());let s=String::from_utf8(o.stdout).unwrap();wins+=s.matches("DECISION:AUTHORIZED_TEST_SCOPE").count();holds+=s.matches("DECISION:FORK_OR_REPLAY_HOLD").count();}
 assert_eq!((wins,holds),(1,7));let record=fs::read(state.join("epoch-7")).unwrap();assert_eq!(record.len(),523);assert!(forks.iter().any(|f|{let mut expected=f.2.clone();for j in 1..=3{expected.extend(fs::read(reg.join(format!("w{j}.der"))).unwrap());expected.extend(fs::read(f.1.join(format!("w{j}.sig"))).unwrap());}expected==record}));
 assert_eq!(authorize(&forks[0].0,&reg,&forks[0].1,&state,roots).unwrap(),"FORK_OR_REPLAY_HOLD");
 }
 println!("R96: 10 winners, 70 competing holds, 10 retries held, 2 adversarial rejections; independent custody false");
 }
 #[test] fn child(){if std::env::var("R96_CHILD").ok().as_deref()!=Some("1"){return}let v=std::env::var("R96_ROOTS").unwrap();let r:Vec<_>=v.split(',').map(|s|unhex(s).unwrap()).collect();let roots=[r[0],r[1],r[2]];let p=|k|std::path::PathBuf::from(std::env::var(k).unwrap());println!("DECISION:{}",authorize(&p("R96_CHAIN"),&p("R96_REG"),&p("R96_SIGS"),&p("R96_STATE"),roots).unwrap());}
}
