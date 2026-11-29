//! RESTITUTION-102: fail-closed external witness preflight. .dlw
const DENIED:[&str;6]=["34cee7697aa8f06067e3ed2c9e29dc7549f8f15cff9593e3b335af3bfafba8ad","eddbeb8580be968205af8b00db47f987b72ecc92c626d582aa1b666a1960e752","eec42e1bc9e114ef3dbaaf3a7116756d23e3745486ebb185a7434e5165ce8442","c58c668c977e949fed8ddb954b987b5404d24a52f9e91fe5ba16105be0774cb8","3fbb7eb4231ee872e1ed4ebb9d27390b5326e212944c8f6af5f645a2abbca7f2","6d78a1e4e63757c8ab75fb1e8221783e0e871d1644e3a9d5b36632b102546b39"];
fn preflight(r:&[String])->&'static str{
 if r.len()!=3||r.iter().any(|s|s.len()!=64||!s.bytes().all(|b|b.is_ascii_digit()||(b'a'..=b'f').contains(&b))||s.bytes().all(|b|b==b'0')){return "MALFORMED_HOLD"}
 if r.iter().any(|s|DENIED.contains(&s.as_str())){return "SYNTHETIC_IDENTITY_HOLD"}
 if r[0]==r[1]||r[0]==r[2]||r[1]==r[2]{return "DUPLICATE_IDENTITY_HOLD"}
 "EXTERNAL_CUSTODY_UNPROVISIONED_HOLD"
}
fn main(){let r:Vec<_>=std::env::args().skip(1).collect();println!("{}",preflight(&r));std::process::exit(1);}
#[cfg(test)]
mod tests{use super::*;
fn fixture()->Vec<String>{vec!["a".repeat(64),"b".repeat(64),"c".repeat(64)]}
#[test]fn all_synthetic_positions(){for d in DENIED{for i in 0..3{let mut r=fixture();r[i]=d.into();assert_eq!(preflight(&r),"SYNTHETIC_IDENTITY_HOLD");}}}
#[test]fn duplicates(){for (i,j) in [(0,1),(0,2),(1,2)]{let mut r=fixture();r[i]=r[j].clone();assert_eq!(preflight(&r),"DUPLICATE_IDENTITY_HOLD");}}
#[test]fn malformed(){for s in ["","A","z"]{let mut r=fixture();r[0]=s.repeat(64);assert_eq!(preflight(&r),"MALFORMED_HOLD");}let mut r=fixture();r[0]="0".repeat(64);assert_eq!(preflight(&r),"MALFORMED_HOLD");assert_eq!(preflight(&[]),"MALFORMED_HOLD");let mut r=fixture();r.push("d".repeat(64));assert_eq!(preflight(&r),"MALFORMED_HOLD");}
#[test]fn unknown_never_authorized(){assert_eq!(preflight(&fixture()),"EXTERNAL_CUSTODY_UNPROVISIONED_HOLD");}
}
