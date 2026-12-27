import json,os,tempfile,unittest
from pathlib import Path
from membership_groups import MembershipConflict,MembershipGroupStore,validate_member
class MembershipGroupTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.store=MembershipGroupStore(Path(self.tmp.name)/"groups.json")
  self.member={"provider":"twitch","platform":"twitch","account_id":"broadcaster","user_id":"viewer","login":"old","display_name":"Viewer"}
 def tearDown(self):self.tmp.cleanup()
 def test_crud_persistence_and_mutable_labels(self):
  g=self.store.create_group("Regulars",expected_revision=0);self.assertTrue(self.store.add_member(g["id"],self.member,expected_revision=1))
  self.assertTrue(MembershipGroupStore(self.store.path).contains(g["id"],{**self.member,"login":"new"}))
  self.assertTrue(self.store.add_member(g["id"],{**self.member,"login":"new"}))
  refreshed=next(row for row in self.store.snapshot()["groups"] if row["id"]==g["id"])
  self.assertEqual(refreshed["members"][0]["login"],"new")
  self.assertFalse(self.store.add_member(g["id"],{**self.member,"login":"new"}))
  self.assertTrue(self.store.remove_member(g["id"],self.member))
 def test_identity_uses_provider_account_and_user_id(self):
  g=self.store.create_group("Regulars");self.store.add_member(g["id"],self.member)
  for change in ({"provider":"other"},{"account_id":"other"},{"user_id":"other"}):self.assertFalse(self.store.contains(g["id"],{**self.member,**change}))
 def test_stale_revision_and_unique_names(self):
  self.store.create_group("One",expected_revision=0)
  with self.assertRaises(MembershipConflict):self.store.create_group("Two",expected_revision=0)
  with self.assertRaises(ValueError):self.store.create_group("one")
 def test_export_preview_and_import(self):
  g=self.store.create_group("One");self.store.add_member(g["id"],self.member);doc=self.store.export_document()
  self.assertEqual(self.store.preview_import(doc)["member_count"],1);self.store.create_group("Two")
  with self.assertRaises(MembershipConflict):self.store.import_document(doc,expected_revision=1)
  restored=self.store.import_document(doc,expected_revision=3);self.assertEqual((restored["revision"],len(restored["groups"])),(4,1))
 def test_member_and_group_text_reject_unicode_controls_and_surrogates(self):
  for invalid in ("bad\u0085login","bad\ud800login","bad\udfffname"):
   with self.subTest(value=repr(invalid)):
    with self.assertRaises(ValueError):validate_member({**self.member,"login":invalid})
    with self.assertRaises(ValueError):self.store.create_group(invalid)

 def test_invalid_identity_and_duplicate_json_key_fail_closed(self):
  with self.assertRaises(ValueError):validate_member({**self.member,"user_id":"bad\n"})
  self.store.path.write_text('{"schema_version":1,"schema_version":1,"revision":0,"groups":[]}')
  with self.assertRaises(ValueError):self.store.snapshot()

 def test_group_mutation_fails_closed_when_revision_is_exhausted(self):
  self.store.create_group("Existing")
  document=self.store.snapshot();document["revision"]=2**63-1
  self.store.path.write_text(json.dumps(document),encoding="utf-8")
  if os.name=="posix":self.store.path.chmod(0o600)
  before=self.store.path.read_bytes()
  with self.assertRaisesRegex(OSError,"revision is exhausted"):
   self.store.create_group("Another")
  self.assertEqual(self.store.path.read_bytes(),before)
 def test_import_fails_closed_when_revision_is_exhausted(self):
  imported={"schema_version":1,"revision":0,"groups":[{"id":"imported","name":"Imported","members":[]}]}
  document=self.store.snapshot();document["revision"]=2**63-1
  self.store.path.write_text(json.dumps(document),encoding="utf-8")
  if os.name=="posix":self.store.path.chmod(0o600)
  before=self.store.path.read_bytes()
  with self.assertRaisesRegex(OSError,"revision is exhausted"):
   self.store.import_document(imported,expected_revision=2**63-1)
  self.assertEqual(self.store.path.read_bytes(),before)

 def test_clear_members_is_atomic_revisioned_and_idempotent(self):
  g=self.store.create_group("Regulars",expected_revision=0)
  self.store.add_member(g["id"],self.member,expected_revision=1)
  self.store.add_member(g["id"],{**self.member,"user_id":"viewer-2"},expected_revision=2)
  self.assertEqual(self.store.clear_members(g["id"],expected_revision=3),2)
  snapshot=self.store.snapshot()
  self.assertEqual(snapshot["revision"],4)
  self.assertEqual(next(row for row in snapshot["groups"] if row["id"]==g["id"])["members"],[])
  self.assertEqual(self.store.clear_members(g["id"],expected_revision=4),0)
  self.assertEqual(self.store.snapshot()["revision"],4)
  with self.assertRaises(MembershipConflict):
   self.store.clear_members(g["id"],expected_revision=3)
