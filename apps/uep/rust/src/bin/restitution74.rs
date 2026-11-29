//! RESTITUTION-74: identical native and WASM qualified execution, synthetic only. .dlw
use oasis_uep::{authenticated_state::State,qualified_delta::Qualified,executable::{Universe,Request},evidence::Ledger,state_hash,equilibrium::Step,population::Period,bridge::Shares,dividend::Revenue,capacity::Input};
use sha2::{Digest,Sha256};
fn transcript()->Vec<u8>{
 let u=Universe::new(Ledger::default(),[0;32]).unwrap();
 let s=State::build(&u,state_hash::fingerprint(&u).unwrap()).unwrap();
 let opening=Qualified::import(&s,&u,&s.root()).unwrap();
 let mut out=Vec::new();
 for mode in 0..3{
 let mut q=opening.clone();
 for t in 0..360u64{
 let funding=match mode{0=>if t%30<10{500}else{750},1=>500,_=>600};
 let step=Step{period:Period{enter:vec![],depart:vec![],award:100,funding},restitution:Shares{carbon:100,ai:25},revenue:Revenue{public_equity:600,licensing:0,automation_royalties:0,infrastructure_return:0},dividend_cap:100,resources:Input{inflow:[100;4],essential:[20;4],decay_bps:1000,work_ceiling:17}};
 let mut future=step.clone();future.period.funding=750;
 let req=Request{present:step,requested:0,complete:0,accept:0,future:vec![future]};
 let (next,_,_)=q.advance(&req,q.root()).unwrap();
 next.verify_full(next.root()).unwrap();
 let state=state_hash::encode(next.universe()).unwrap();
 let root=next.root().encode();
 out.extend_from_slice(&Sha256::digest(&state));out.extend_from_slice(&Sha256::digest(&root));
 q=next;
 }
 }
 out
}
#[cfg(target_arch="wasm32")]
thread_local!{static OUTPUT:std::cell::RefCell<Vec<u8>>=const{std::cell::RefCell::new(Vec::new())};}
#[cfg(target_arch="wasm32")]
#[no_mangle]pub extern "C" fn restitution74_run()->u32{OUTPUT.with(|o|{let b=transcript();let n=b.len() as u32;*o.borrow_mut()=b;n})}
#[cfg(target_arch="wasm32")]
#[no_mangle]pub extern "C" fn restitution74_byte(i:u32)->u32{OUTPUT.with(|o|o.borrow().get(i as usize).map_or(256,|&v|v as u32))}
fn main(){#[cfg(not(target_arch="wasm32"))]{std::fs::write(std::env::args().nth(1).expect("output"),transcript()).unwrap();}}
