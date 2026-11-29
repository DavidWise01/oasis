//! RESTITUTION-77: actual transferred historical tape and external anchor. .dlw
use oasis_uep::{checkpoint,multi_archive,linked_segment::Anchor as Legacy,working_projection::Projection,authenticated_state::State,qualified_delta::Qualified,qualified_recovery::{self,Tape,Anchor},authenticated_recovery::decode_commitment,state_hash,executable::Request,equilibrium::Step,population::Period,bridge::Shares,dividend::Revenue,capacity::Input};
const ROOT:&[u8]=include_bytes!("../../../UEP-259R-integrated-generations/root.archive");
const CP:&[u8]=include_bytes!("../../../UEP-259R-integrated-generations/root.checkpoint");
const A:&[u8]=include_bytes!("../../../UEP-259R-integrated-generations/anchors.bin");
const S1:&[u8]=include_bytes!("../../../UEP-259R-integrated-generations/segment-720.bin");
const S2:&[u8]=include_bytes!("../../../UEP-259R-integrated-generations/segment-1080.bin");
fn opening()->Qualified{
 let cp=checkpoint::decode(CP).unwrap();
 let anchors:Vec<Legacy>=A.chunks_exact(72).map(|b|Legacy{total:u64::from_be_bytes(b[..8].try_into().unwrap()),ancestry:b[8..40].try_into().unwrap(),closing:b[40..72].try_into().unwrap()}).collect();
 let root=multi_archive::recover(ROOT,&cp,&anchors,&anchors[1],|i|Ok(if i==0{S1}else{S2}.to_vec())).unwrap();
 assert_eq!(state_hash::encode(root.universe()).unwrap(),include_bytes!("../../../UEP-259R-integrated-generations/terminal.state"));
 let u=Projection::build(root.universe(),anchors[1].closing).unwrap().compact(root.universe()).unwrap();
 let s=State::build(&u,anchors[1].closing).unwrap();
 Qualified::import(&s,&u,&s.root()).unwrap()
}
fn req(t:u64)->Request{
 let s=Step{period:Period{enter:vec![],depart:vec![],award:100,funding:[500,750,600][(t%3) as usize]},restitution:Shares{carbon:100,ai:25},revenue:Revenue{public_equity:600,licensing:0,automation_royalties:0,infrastructure_return:0},dividend_cap:100,resources:Input{inflow:[100;4],essential:[20;4],decay_bps:1000,work_ceiling:17}};
 let mut f=s.clone();f.period.funding=750;
 Request{present:s,requested:0,complete:0,accept:0,future:vec![f]}
}
fn extend(mut t:Tape,from:u64,to:u64)->Tape{for i in from..to{t=t.append(&req(i)).unwrap();}t}
fn pack(t:&Tape)->Vec<u8>{let a=t.anchor().unwrap();let mut b=a.total.to_be_bytes().to_vec();b.extend(a.digest);b.extend(a.closing.encode());b.extend(t.encode().unwrap());b}
fn resume(input:&[u8])->Vec<u8>{
 assert!(input.len()>208&&input.len()<1024*1024);
 let q=opening();let a=Anchor{total:u64::from_be_bytes(input[..8].try_into().unwrap()),digest:input[8..40].try_into().unwrap(),closing:decode_commitment(&input[40..208]).unwrap()};
 assert_eq!(a.total,1260);
 let t=qualified_recovery::recover(&q,q.root(),&input[208..],&a).unwrap();
 assert_eq!(pack(&t),input);
 let mut bad=input[208..].to_vec();bad[0]^=1;assert!(qualified_recovery::recover(&q,q.root(),&bad,&a).is_err());
 let mut wrong=a.clone();wrong.digest[0]^=1;assert!(qualified_recovery::recover(&q,q.root(),&input[208..],&wrong).is_err());
 let end=extend(t,180,360);assert_eq!(end.anchor().unwrap().total,1440);
 end.projection().verify_full(end.projection().root()).unwrap();
 pack(&end)
}
#[cfg(target_arch="wasm32")]
thread_local!{static IN:std::cell::RefCell<Vec<u8>>=Default::default();static OUT:std::cell::RefCell<Vec<u8>>=Default::default();}
#[cfg(target_arch="wasm32")]
#[no_mangle]pub extern "C" fn r77_put(v:u32)->u32{IN.with(|b|{let mut b=b.borrow_mut();if v>255||b.len()>=1024*1024{return 1}b.push(v as u8);0})}
#[cfg(target_arch="wasm32")]
#[no_mangle]pub extern "C" fn r77_run()->u32{IN.with(|b|OUT.with(|o|{let x=resume(&b.borrow());let n=x.len() as u32;*o.borrow_mut()=x;n}))}
#[cfg(target_arch="wasm32")]
#[no_mangle]pub extern "C" fn r77_byte(i:u32)->u32{OUT.with(|b|b.borrow().get(i as usize).map_or(256,|v|*v as u32))}
fn main(){#[cfg(not(target_arch="wasm32"))]{let a:Vec<String>=std::env::args().collect();if a[1]=="produce"{let q=opening();let t=Tape::start(&q,q.root()).unwrap();let mid=extend(t.clone(),0,180);std::fs::write(&a[2],pack(&mid)).unwrap();std::fs::write(&a[3],pack(&extend(t,0,360))).unwrap();}else{std::fs::write(&a[3],resume(&std::fs::read(&a[2]).unwrap())).unwrap();}}}
