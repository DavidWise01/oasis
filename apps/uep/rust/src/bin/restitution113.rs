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

const SD:&[u8]=b"OASIS/RESTITUTION/CUSTODY-QUARANTINE/SUCCESSOR/v1\0";
const SF:usize=104;
const LIMIT:usize=64;
fn successor_step(prev:[u8;32],seq:u64,id:[u8;32],evidence:[u8;32])->[u8;32]{
 let mut h=Sha256::new();h.update(SD);h.update(prev);h.update(seq.to_be_bytes());h.update(id);h.update(evidence);h.finalize().into()
}
fn succession(b:&[u8])->&'static str{
 if b.len()<476||b.len()>476+SF*LIMIT||(b.len()-476)%SF!=0||!verify(&b[..476]){return "HISTORY_INVALID_HOLD"}
 let mut prev=unhex(HEAD);let mut seen=std::collections::BTreeSet::new();
 for(i,f)in b[476..].chunks_exact(SF).enumerate(){
 let seq=u64::from_be_bytes(f[..8].try_into().unwrap());
 let id:[u8;32]=f[8..40].try_into().unwrap();let evidence:[u8;32]=f[40..72].try_into().unwrap();
 if seq!=7+i as u64||id==[0;32]||evidence==[0;32]||!seen.insert(id){return "SUCCESSOR_INVALID_HOLD"}
 prev=successor_step(prev,seq,id,evidence);if prev!=f[72..]{return "SUCCESSOR_INVALID_HOLD"}
 }
 if b.len()==476{"PINNED_HISTORY_HOLD"}else{"UNAUTHORIZED_SUCCESSOR_HOLD"}
}
fn main()->R<()>{let a:Vec<_>=std::env::args().collect();if a.len()!=2{return Err("chain path required".into())}let mut b=Vec::new();std::fs::File::open(&a[1])?.take((476+SF*LIMIT+1) as u64).read_to_end(&mut b)?;println!("{}",succession(&b));std::process::exit(1)}
#[cfg(test)]mod succession_tests{
 use super::*;
 fn append(b:&mut Vec<u8>,seq:u64,id:[u8;32],ev:[u8;32]){let prev=b[b.len()-32..].try_into().unwrap();b.extend(seq.to_be_bytes());b.extend(id);b.extend(ev);b.extend(successor_step(prev,seq,id,ev));}
 #[test]fn branches(){let g=build();assert_eq!(succession(&g),"PINNED_HISTORY_HOLD");for i in 1..=4u8{let mut b=g.clone();append(&mut b,7,[i;32],[9;32]);assert_eq!(succession(&b),"UNAUTHORIZED_SUCCESSOR_HOLD");assert_eq!(&b[..476],g);for off in 0..b.len(){let mut x=b.clone();x[off]^=1;assert!(matches!(succession(&x),"HISTORY_INVALID_HOLD"|"SUCCESSOR_INVALID_HOLD"));}}}
 #[test]fn bounds_and_identity(){let g=build();let mut b=g.clone();for i in 0..64u8{append(&mut b,7+i as u64,[i+1;32],[9;32]);assert_eq!(succession(&b),"UNAUTHORIZED_SUCCESSOR_HOLD");}append(&mut b,71,[65;32],[9;32]);assert_eq!(succession(&b),"HISTORY_INVALID_HOLD");for (seq,id,ev) in [(8,[1;32],[9;32]),(7,[0;32],[9;32]),(7,[1;32],[0;32])]{let mut b=g.clone();append(&mut b,seq,id,ev);assert_eq!(succession(&b),"SUCCESSOR_INVALID_HOLD");}let mut b=g.clone();append(&mut b,7,[1;32],[9;32]);append(&mut b,8,[1;32],[8;32]);assert_eq!(succession(&b),"SUCCESSOR_INVALID_HOLD");for n in 0..476{assert_eq!(succession(&g[..n]),"HISTORY_INVALID_HOLD");}}
}
