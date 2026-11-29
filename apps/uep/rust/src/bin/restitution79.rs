//! RESTITUTION-79: pinned checkpoint admission; synthetic witness registry, not identity authentication. .dlw
use sha2::{Digest,Sha256};
use std::collections::BTreeSet;
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
struct Claim{epoch:u64,digest:[u8;32]}
#[derive(Clone,Copy)]
struct Witness{root:u8,claim:Claim}
fn digest(b:&[u8])->[u8;32]{Sha256::digest(b).into()}
fn admit(bytes:&[u8],expected:Claim,highwater:u64,witnesses:&[Witness])->Result<(),&'static str>{
 if bytes.len()<208||bytes.len()>1024*1024{return Err("bounds")}
 let epoch=u64::from_be_bytes(bytes[..8].try_into().unwrap());
 if epoch<=highwater{return Err("stale")}
 let observed=Claim{epoch,digest:digest(bytes)};
 if observed!=expected{return Err("pinned commitment")}
 let mut roots=BTreeSet::new();
 for w in witnesses{
  if !(1..=3).contains(&w.root)||!roots.insert(w.root){return Err("witness ancestry")}
  if w.claim!=expected{return Err("witness disagreement")}
 }
 if roots.len()!=3{return Err("missing witness")}
 Ok(())
}
fn main(){
 let p=std::env::args().nth(1).expect("migration package");
 let b=std::fs::read(p).unwrap();
 let hex="667190a55cced3ea80e3d8b675c4a8330e7ae92f4f70ba04e52399e538a306ba";
 let mut h=[0;32];for i in 0..32{h[i]=u8::from_str_radix(&hex[2*i..2*i+2],16).unwrap();}
 let expected=Claim{epoch:1260,digest:h};
 let w=[Witness{root:1,claim:expected},Witness{root:2,claim:expected},Witness{root:3,claim:expected}];
 assert_eq!(admit(&b,expected,1080,&w),Ok(()));
 let mut changed=b.clone();changed[208]^=1;
 let forged=Claim{epoch:1260,digest:digest(&changed)};
 let forged_w=w.map(|x|Witness{root:x.root,claim:forged});
 assert_eq!(admit(&changed,expected,1080,&forged_w),Err("pinned commitment"));
 assert_eq!(admit(&b,expected,1260,&w),Err("stale"));
 assert_eq!(admit(&b,expected,1080,&w[..2]),Err("missing witness"));
 assert_eq!(admit(&b,expected,1080,&[w[0],w[0],w[2]]),Err("witness ancestry"));
 assert_eq!(admit(&b,expected,1080,&[w[0],w[1],forged_w[2]]),Err("witness disagreement"));
 assert_eq!(admit(&b,expected,1080,&[w[0],w[1],Witness{root:4,claim:expected}]),Err("witness ancestry"));
 assert_eq!(admit(&b[..100],expected,1080,&w),Err("bounds"));
 println!("{{\"accepted\":1,\"rejected\":7,\"witness_registry\":\"synthetic\",\"independent_identity_authentication\":false}}");
}
