// RESTITUTION-64: matched historical successor execution. .dlw
use std::time::Instant;
macro_rules! opening {($lib:ident)=>{{
 let u=$lib::executable::Universe::new($lib::evidence::Ledger::default(),[0;32]).unwrap();
 let s=$lib::authenticated_state::State::build(&u,$lib::state_hash::fingerprint(&u).unwrap()).unwrap();
 $lib::qualified_delta::Qualified::import(&s,&u,&s.root()).unwrap()
}}}
fn main(){
 println!("scenario,transition,base_ns,opt_ns");
 for scenario in ["balanced","scarcity","churn"] {
 let mut a=opening!(base);let mut b=opening!(opt);
 let mut current="A_1".to_string();
 for t in 0..360 {
 let funding=match scenario {"scarcity"=>500,"churn"=>600,_=>if t%30<10{500}else{750}};
 let mut s=base::equilibrium::Step{period:base::population::Period{enter:vec![],depart:vec![],award:100,funding},restitution:base::bridge::Shares::default(),revenue:base::dividend::Revenue{public_equity:0,licensing:0,automation_royalties:0,infrastructure_return:0},dividend_cap:0,resources:base::capacity::Input{inflow:[100;4],essential:[20;4],decay_bps:0,work_ceiling:17}};
 let future=s.clone();
 if scenario=="churn"||t%30==0 {let id=format!("P_{t}");s.period.enter=vec![id.clone()];s.period.depart=vec![std::mem::replace(&mut current,id)];}
 let req=base::executable::Request{present:s,requested:0,complete:0,accept:0,future:vec![future]};
 let raw=base::request_codec::encode(&req).unwrap();
 let q=opt::request_codec::decode(&raw).unwrap();
 assert_eq!(raw,opt::request_codec::encode(&q).unwrap());
 let run_a=||{let start=Instant::now();let v=a.advance(&req,a.root());(v,start.elapsed().as_nanos())};
 let run_b=||{let start=Instant::now();let v=b.advance(&q,b.root());(v,start.elapsed().as_nanos())};
 let ((x,at),(y,bt))=if t%2==0{let x=run_a();let y=run_b();(x,y)}else{let y=run_b();let x=run_a();(x,y)};
 let (x,_,_)=x.unwrap();let(y,_,_)=y.unwrap();
 assert_eq!(base::state_hash::encode(x.universe()).unwrap(),opt::state_hash::encode(y.universe()).unwrap());
 assert_eq!(x.root().encode(),y.root().encode());
 x.verify_full(x.root()).unwrap();y.verify_full(y.root()).unwrap();
 println!("{scenario},{t},{at},{bt}");a=x;b=y;
 }
 }
}
