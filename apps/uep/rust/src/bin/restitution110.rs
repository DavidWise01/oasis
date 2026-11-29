//! RESTITUTION-110: pinned synthetic interruption observations; no settlement. .dlw
use sha2::{Digest,Sha256};
use std::{io::Read,path::Path};
type R<T>=Result<T,Box<dyn std::error::Error>>;
const D:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/v1\0";
const HEAD:&str="631f1d0196735f4afb6ea3e50c9a15a5c350070479a5d1846ddae655d4ed236f";
const ARCHIVE:&str="6ad60031782168c4d0db7c12158711ef75629cc8040c1285c4f950931594556b";
const ISSUED:&str="20fca31354d42422cebbabefaafc28c1ebddb4e12e3ed4009501405911dcee78";
const EMPTY:&str="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855";
const PARTIAL:&str="e3e5b601e541c960cdf2207da9970606f90814e57ab96aac719dc515532be379";
const COMPLETE:&str="363479fd4ce0ad34209a79a02de93ac129cf4e5b4953f88b79b1ee95f7df080b";
fn unhex(s:&str)->[u8;32]{let mut b=[0;32];for i in 0..32{b[i]=u8::from_str_radix(&s[2*i..2*i+2],16).unwrap();}b}
fn genesis()->[u8;32]{let mut h=Sha256::new();h.update(D);h.update(unhex(ARCHIVE));h.update(unhex(ISSUED));h.update([3u8;32]);h.finalize().into()}
fn step(h:[u8;32],i:u64,r:&[u8])->[u8;32]{let mut x=Sha256::new();x.update(D);x.update(h);x.update(i.to_be_bytes());x.update(r);x.finalize().into()}
fn row(i:u8)->Vec<u8>{let mut r=46302589960u64.to_be_bytes().to_vec();r.push(i);r.push(if i==0{0}else if i<3{1}else{2});r.extend([0u32,0,201,403,403,403][i as usize].to_be_bytes());r.extend(match i{0=>[0;32],1=>unhex(EMPTY),2=>unhex(PARTIAL),_=>unhex(COMPLETE)});r}
fn build()->Vec<u8>{let mut b=b"R110CHN1".to_vec();let mut h=genesis();for i in 0..6{let r=row(i);h=step(h,i as u64+1,&r);b.extend(r);b.extend(h);}b}
fn verify(b:&[u8])->bool{if b.len()!=476||!b.starts_with(b"R110CHN1"){return false}let mut h=genesis();for(i,f)in b[8..].chunks_exact(78).enumerate(){if f[..46]!=row(i as u8){return false}h=step(h,i as u64+1,&f[..46]);if h!=f[46..]{return false}}h==unhex(HEAD)}
fn decision(b:&[u8],slot:u8)->&'static str{if !verify(b)||slot>=6{return "HISTORY_INVALID_HOLD"}match slot{0=>"NO_RECEIPT_OBSERVED_HOLD",1|2=>"QUARANTINE_HOLD",_=>"VALID_CONSUMPTION_HOLD"}}
fn load(p:&Path)->R<Vec<u8>>{let mut b=Vec::new();std::fs::File::open(p)?.take(477).read_to_end(&mut b)?;Ok(b)}
fn main()->R<()>{let a:Vec<_>=std::env::args().collect();if a.len()==2&&a[1]=="build"{use std::io::Write;std::io::stdout().write_all(&build())?;return Ok(())}if a.len()!=3{return Err("chain path and boundary required".into())}println!("{}",decision(&load(Path::new(&a[1]))?,a[2].parse()?));std::process::exit(1)}
#[cfg(test)]mod tests{use super::*;
#[test]fn parity(){let b=build();assert!(verify(&b));assert_eq!(Sha256::digest(&b)[..],unhex("d100fedd4ff9f4202193b4a58132f30e1202aa100b051e7d5b9f6f05580b8bad"));for i in 0..6{assert_ne!(decision(&b,i),"HISTORY_INVALID_HOLD");}assert_eq!(decision(&b,6),"HISTORY_INVALID_HOLD");}
#[test]fn adversarial(){let b=build();for i in 0..b.len(){let mut x=b.clone();x[i]^=1;assert!(!verify(&x));}for n in 0..b.len(){assert!(!verify(&b[..n]));}let mut x=b.clone();x.push(0);assert!(!verify(&x));let mut x=b.clone();x[8+13]^=1;let mut h=genesis();for(i,f)in x[8..].chunks_exact_mut(78).enumerate(){h=step(h,i as u64+1,&f[..46]);f[46..].copy_from_slice(&h);}assert!(!verify(&x));}
}
