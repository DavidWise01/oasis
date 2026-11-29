// RESTITUTION-72: separate inclusive profiling and exact successor parity. .dlw
use std::time::Instant;
macro_rules! opening {($lib:ident,$dir:expr,$depth:expr)=>{{
 let read=|name:&str|std::fs::read($dir.join(name)).unwrap();
 let cp=$lib::checkpoint::decode(&read("root.checkpoint")).unwrap();
 let raw=read("anchors.bin");assert_eq!(raw.len(),144);
 let anchors:Vec<$lib::linked_segment::Anchor>=raw.chunks_exact(72).map(|b|$lib::linked_segment::Anchor{total:u64::from_be_bytes(b[..8].try_into().unwrap()),ancestry:b[8..40].try_into().unwrap(),closing:b[40..72].try_into().unwrap()}).collect();
 assert_eq!(anchors[1].total,1080);
 let n=if $depth==720{1}else{2};
 let anchor=&anchors[n-1];
 let root=$lib::multi_archive::recover(&read("root.archive"),&cp,&anchors[..n],anchor,|i|Ok(read(if i==0{"segment-720.bin"}else{"segment-1080.bin"}))).unwrap();
 if $depth==1080 {assert_eq!($lib::state_hash::encode(root.universe()).unwrap(),read("terminal.state"));}
 assert_eq!(root.universe().total_observations(),$depth);
 let p=$lib::working_projection::Projection::build(root.universe(),anchor.closing).unwrap();
 let u=p.compact(root.universe()).unwrap();
 let s=$lib::authenticated_state::State::build(&u,anchor.closing).unwrap();
 $lib::qualified_delta::Qualified::import(&s,&u,&s.root()).unwrap()
}}}
fn main(){
 let dir=std::path::PathBuf::from(std::env::args().nth(1).expect("archive directory"));
 let depth:u64=std::env::args().nth(2).expect("depth").parse().unwrap();assert!([720,1080].contains(&depth));
 let opening_a=opening!(base,dir,depth);let opening_b=opening!(opt,dir,depth);
 assert_eq!(opening_a.root().encode(),opening_b.root().encode());
 assert_eq!(base::state_hash::encode(opening_a.universe()).unwrap(),opt::state_hash::encode(opening_b.universe()).unwrap());
 println!("scenario,transition,operation,base_calls,opt_calls,base_inclusive_ns,opt_inclusive_ns");
 for scenario in ["balanced","scarcity","steady"] {
 let mut a=opening_a.clone();let mut b=opening_b.clone();

 for t in 0..360 {
 let funding=match scenario {"scarcity"=>500,"steady"=>600,_=>if t%30<10{500}else{750}};
 let s=base::equilibrium::Step{period:base::population::Period{enter:vec![],depart:vec![],award:100,funding},restitution:base::bridge::Shares{carbon:100,ai:25},revenue:base::dividend::Revenue{public_equity:600,licensing:0,automation_royalties:0,infrastructure_return:0},dividend_cap:100,resources:base::capacity::Input{inflow:[100;4],essential:[20;4],decay_bps:1000,work_ceiling:17}};
 let mut future=s.clone();future.period.funding=750;
 let req=base::executable::Request{present:s,requested:0,complete:0,accept:0,future:vec![future]};
 let raw=base::request_codec::encode(&req).unwrap();
 let q=opt::request_codec::decode(&raw).unwrap();
 assert_eq!(raw,opt::request_codec::encode(&q).unwrap());
 let run_a=||{let start=Instant::now();let v=a.advance(&req,a.root());(v,start.elapsed().as_nanos())};
 let run_b=||{let start=Instant::now();let v=b.advance(&q,b.root());(v,start.elapsed().as_nanos())};
 let ((x,_at),(y,_bt))=if t%2==0{let x=run_a();let y=run_b();(x,y)}else{let y=run_b();let x=run_a();(x,y)};
 let (x,_,_)=x.unwrap();let(y,_,_)=y.unwrap();
 let (pa,ca)=base::verification_profile::measure(||a.advance(&req,a.root())).unwrap();
 let (pb,cb)=opt::verification_profile::measure(||b.advance(&q,b.root())).unwrap();
 assert_eq!(pa.unwrap().0,x);assert_eq!(pb.unwrap().0,y);
 assert_eq!(base::verification_profile::NAMES,opt::verification_profile::NAMES);
 assert_eq!(ca.calls[3],cb.calls[3]);
 assert_eq!(ca.calls[6],cb.calls[6]+1);
 assert_eq!(base::state_hash::encode(x.universe()).unwrap(),opt::state_hash::encode(y.universe()).unwrap());
 assert_eq!(x.root().encode(),y.root().encode());
 x.verify_full(x.root()).unwrap();y.verify_full(y.root()).unwrap();
 assert_eq!(x.universe().total_observations(),depth+1+t as u64);
 for (i,name) in base::verification_profile::NAMES.iter().enumerate(){println!("{scenario},{t},{name},{},{},{},{}",ca.calls[i],cb.calls[i],ca.inclusive_ns[i],cb.inclusive_ns[i]);}
 a=x;b=y;
 }
 }
}
