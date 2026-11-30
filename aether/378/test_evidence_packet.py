import base64,unittest
from evidence_packet import verify,assess,sha,digest
BODY=b"AETHER-378 test evidence\x00"
class Evidence378(unittest.TestCase):
 def setUp(self):
  self.event={"schema":"AETHER-378/event-v1","event_id":"challenged-event",
    "event_utc_claim":"2026-11-20T12:00:00Z","checkpoint_sha256":digest(BODY)}
  self.anchor={"schema":"AETHER-378/anchor-v1","checkpoint_sha256":digest(BODY),
   "event_sha256":sha(self.event),"source_ids":["archive-a","archive-b","archive-c"],
   "max_bytes":1024}
  self.pin=sha(self.anchor)
  self.packets=[{"schema":"AETHER-378/packet-v1","source_id":name,
   "archive_record_id":f"record-2026-{i}","original_url":"https://archive.example.org/record",
   "capture_b64":base64.b64encode(BODY).decode(),"capture_sha256":digest(BODY),
   "archived_utc_claim":"2026-11-10T12:00:00Z",
   "retrieved_utc_claim":"2026-11-30T12:00:00Z",
   "receipt_sha256":f"{i+1:064x}","transport_method_claim":"OFFLINE_EXPORT"}
   for i,name in enumerate(self.anchor["source_ids"])]
 def runit(self): return verify(self.anchor,self.pin,self.event,self.packets)
 def fail(self,s):
  with self.assertRaisesRegex(ValueError,s):self.runit()
 def repin(self):self.pin=sha(self.anchor)
 def test_good_still_hold(self):
  r=self.runit();self.assertEqual(r["matching_packet_count"],3)
  self.assertFalse(r["independent_custody_verified"])
 def test_anchor_changed(self):self.anchor["checkpoint_sha256"]="f"*64;self.fail("FROZEN_ANCHOR_CHANGED")
 def test_pin_changed(self):self.pin="f"*64;self.fail("FROZEN_ANCHOR_CHANGED")
 def test_body_changed(self):self.packets[0]["capture_b64"]=base64.b64encode(b"bad").decode();self.fail("CAPTURE_HASH_MISMATCH")
 def test_hash_changed(self):self.packets[0]["capture_sha256"]="f"*64;self.fail("CAPTURE_HASH_MISMATCH")
 def test_missing_packet(self):self.packets.pop();self.fail("PACKET_COUNT")
 def test_duplicate_source(self):self.packets[1]["source_id"]="archive-a";self.fail("DUPLICATE_OR_UNKNOWN_SOURCE")
 def test_unknown_source(self):self.packets[1]["source_id"]="unknown";self.fail("DUPLICATE_OR_UNKNOWN_SOURCE")
 def test_missing_record_id(self):self.packets[1]["archive_record_id"]="x";self.fail("ARCHIVE_RECORD_ID")
 def test_url(self):self.packets[1]["original_url"]="http://archive.example.org";self.fail("URL_CLAIM_FORMAT")
 def test_reused_receipt_digest(self):self.packets[1]["receipt_sha256"]=self.packets[0]["receipt_sha256"];self.fail("DUPLICATED_RECEIPT_DIGEST")
 def test_receipt_format(self):self.packets[1]["receipt_sha256"]="not-a-hash";self.fail("RECEIPT_FORMAT")
 def test_early_retrieval(self):self.packets[1]["retrieved_utc_claim"]="2026-11-01T12:00:00Z";self.fail("CLAIMED_TIME_ORDER")
 def test_late_archive(self):self.packets[1]["archived_utc_claim"]="2026-11-21T12:00:00Z";self.fail("CLAIMED_TIME_ORDER")
 def test_invalid_calendar(self):self.packets[1]["archived_utc_claim"]="2026-02-30T12:00:00Z";self.fail("INVALID_CALENDAR")
 def test_event_tamper(self):self.event["event_utc_claim"]="2026-11-19T12:00:00Z";self.fail("EVENT_PIN_CHANGED")
 def test_bad_base64(self):self.packets[1]["capture_b64"]="!!!!";self.fail("INVALID_BASE64")
 def test_overflow(self):self.anchor["max_bytes"]=2;self.repin();self.fail("BYTE_BOUND")
 def test_bool_max_bytes(self):self.anchor["max_bytes"]=True;self.repin();self.fail("SIZE_BOUND")
 def test_bad_transport(self):self.packets[1]["transport_method_claim"]="TRUSTED";self.fail("TRANSPORT_CLAIM")
 def test_fixed_pin_blocks_repin(self):self.anchor["source_ids"][0]="fake";self.fail("FROZEN_ANCHOR_CHANGED")
 def test_all_input_repin(self):
  altered=b"controlled replacement"
  self.anchor["checkpoint_sha256"]=digest(altered)
  self.event["checkpoint_sha256"]=digest(altered)
  self.anchor["event_sha256"]=sha(self.event)
  for p in self.packets:
   p["capture_b64"]=base64.b64encode(altered).decode()
   p["capture_sha256"]=digest(altered)
  self.repin()
  r=self.runit();self.assertTrue(r["packet_agreement"])
  self.assertFalse(r["trusted_timestamp_verified"])
 def test_quarantine(self):
  r=assess({},self.pin,self.event,self.packets)
  self.assertEqual(r["classification"],"QUARANTINE_HOLD")
  self.assertFalse(r["physical_act_allowed"])
if __name__=="__main__":unittest.main()
