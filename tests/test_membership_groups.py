import os, tempfile, unittest
from unittest.mock import patch
from pathlib import Path
from membership_groups import MembershipGroupStore

class MembershipGroupTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
  self.path=Path(self.tmp.name)/"private"/"groups.json"
  self.store=MembershipGroupStore(self.path); self.store.create_group("Regulars",group_id="regulars")
 def ident(self,**kw):
  result=dict(provider="twitch",platform="twitch",account_id="channel-1",user_id="viewer-1"); result.update(kw); return result
 def test_add_check_remove_and_immutable_identity(self):
  self.assertEqual(self.store.add_member("regulars",**self.ident(login="old")), "added")
  self.assertTrue(self.store.contains("regulars",**self.ident()))
  self.assertFalse(self.store.contains("regulars",**self.ident(provider="youtube",platform="youtube")))
  self.assertEqual(self.store.add_member("regulars",**self.ident(login="changed")),"exists")
  self.assertEqual(self.store.remove_member("regulars",**self.ident()),"removed")
 def test_revision_conflict_does_not_mutate(self):
  rev=self.store.snapshot()["revision"]; self.store.add_member("regulars",**self.ident(),expected_revision=rev)
  with self.assertRaisesRegex(ValueError,"revision conflict"):
   self.store.remove_member("regulars",**self.ident(),expected_revision=rev)
  self.assertTrue(self.store.contains("regulars",**self.ident()))
 def test_stale_revision_rejected_for_noop_mutations(self):
  self.store.add_member("regulars",**self.ident())
  stale=self.store.snapshot()["revision"]-1
  with self.assertRaisesRegex(ValueError,"revision conflict"):
   self.store.add_member("regulars",**self.ident(),expected_revision=stale)
  with self.assertRaisesRegex(ValueError,"revision conflict"):
   self.store.remove_member("regulars",**self.ident(user_id="missing"),expected_revision=stale)
  with self.assertRaisesRegex(ValueError,"revision conflict"):
   self.store.rename_group("regulars","Regulars",expected_revision=stale)
  self.store.create_group("Empty",group_id="empty")
  stale=self.store.snapshot()["revision"]-1
  with self.assertRaisesRegex(ValueError,"revision conflict"):
   self.store.clear_members("empty",expected_revision=stale)


 def test_independent_store_instances_serialize_updates_and_revisions(self):
  second=MembershipGroupStore(self.path)
  revision=self.store.snapshot()["revision"]
  self.store.add_member("regulars",**self.ident(user_id="viewer-a"))
  second.add_member("regulars",**self.ident(user_id="viewer-b"))
  latest=MembershipGroupStore(self.path)
  self.assertTrue(latest.contains("regulars",**self.ident(user_id="viewer-a")))
  self.assertTrue(latest.contains("regulars",**self.ident(user_id="viewer-b")))
  with self.assertRaisesRegex(ValueError,"revision conflict"):
   second.create_group("Stale",group_id="stale",expected_revision=revision)
  self.assertEqual(latest.snapshot()["revision"],revision+2)

 def test_temp_descriptor_closes_when_permission_setup_fails(self):
  descriptors=[]
  calls=[]
  def fail_fchmod(fd,mode):
   calls.append(fd)
   if len(calls)==1:
    return original_fchmod(fd,mode)
   descriptors.append(fd)
   raise OSError("permission setup failed")
  original_fchmod=os.fchmod
  with patch("membership_groups.os.fchmod",side_effect=fail_fchmod):
   with self.assertRaisesRegex(OSError,"permission setup failed"):
    self.store.add_member("regulars",**self.ident())
  with self.assertRaises(OSError):
   os.fstat(descriptors[0])
  self.assertEqual(list(self.path.parent.glob(".membership-*")),[])

 def test_directory_fsync_failure_keeps_committed_state_in_memory(self):
  original_fsync=os.fsync
  calls=[]
  def fail_directory_fsync(fd):
   calls.append(fd)
   if len(calls)==2:
    raise OSError("directory fsync failed")
   return original_fsync(fd)
  with patch("membership_groups.os.fsync",side_effect=fail_directory_fsync):
   with self.assertWarnsRegex(RuntimeWarning,"durability is uncertain"):
    self.assertEqual(self.store.add_member("regulars",**self.ident()),"added")
  disk=MembershipGroupStore(self.path)
  self.assertTrue(self.store.contains("regulars",**self.ident()))
  self.assertTrue(disk.contains("regulars",**self.ident()))
  self.assertEqual(self.store.snapshot()["revision"],disk.snapshot()["revision"])

 def test_restart_and_private_permissions(self):
  self.store.add_member("regulars",**self.ident())
  self.assertEqual(self.path.stat().st_mode&0o777,0o600)
  self.assertTrue(MembershipGroupStore(self.path).contains("regulars",**self.ident()))
 def test_duplicate_group_name_and_bad_identity_rejected(self):
  with self.assertRaises(ValueError): self.store.create_group("REGULARS")
  with self.assertRaises(ValueError): self.store.add_member("regulars",**self.ident(user_id="１２３"))
 def test_unencodable_unicode_is_rejected_before_membership_persistence(self):
  with self.assertRaisesRegex(ValueError,"group name is invalid"):
   self.store.create_group("Bad\\ud800")
  with self.assertRaisesRegex(ValueError,"display_name is invalid"):
   self.store.add_member("regulars",**self.ident(display_name="Bad\\ud800"))
  self.assertFalse(self.store.contains("regulars",**self.ident()))

 def test_persisted_unencodable_group_name_is_rejected(self):
  self.path.parent.mkdir(parents=True,exist_ok=True)
  self.path.write_text('{"schema_version":1,"revision":0,"groups":{"bad":{"name":"Bad\\\\ud800","members":{}}}}')
  with self.assertRaisesRegex(ValueError,"group name is invalid"):
   MembershipGroupStore(self.path)

 def test_excessively_nested_membership_state_is_reported_as_invalid(self):
  self.path.parent.mkdir(parents=True,exist_ok=True)
  self.path.write_text("["*1500+"0"+"]"*1500)
  with self.assertRaisesRegex(ValueError,"membership state is invalid"):
   MembershipGroupStore(self.path)

 def test_boolean_schema_version_is_rejected(self):
  self.path.parent.mkdir(parents=True,exist_ok=True)
  self.path.write_text('{"schema_version":true,"revision":0,"groups":{}}')
  with self.assertRaisesRegex(ValueError,"schema is invalid"):
   MembershipGroupStore(self.path)
 def test_duplicate_persisted_group_names_are_rejected(self):
  self.path.parent.mkdir(parents=True,exist_ok=True)
  self.path.write_text('{"schema_version":1,"revision":0,"groups":{"one":{"name":"Regulars","members":{}},"two":{"name":"regulars","members":{}}}}')
  with self.assertRaisesRegex(ValueError,"names are duplicated"):
   MembershipGroupStore(self.path)
 def test_symlink_state_fails_closed(self):
  target=Path(self.tmp.name)/"target"; target.write_text('{"schema_version":1,"revision":0,"groups":{}}')
  self.path.symlink_to(target)
  with self.assertRaisesRegex(ValueError,"unsafe"): MembershipGroupStore(self.path)
 def test_legacy_mapping_calls_and_group_lifecycle(self):
  member=self.ident(login="viewer")
  self.assertEqual(self.store.add_member("regulars",member),"added")
  self.assertTrue(self.store.contains("regulars",member))
  renamed=self.store.rename_group("regulars","Community")
  self.assertEqual(renamed["name"],"Community")
  self.assertEqual(self.store.clear_members("regulars"),1)
  self.assertEqual(self.store.clear_members("regulars"),0)
  self.assertFalse(self.store.contains("regulars",member))
  self.assertTrue(self.store.delete_group("regulars"))
  with self.assertRaises(KeyError): self.store.rename_group("regulars","Missing")

 def test_unknown_group(self):
  with self.assertRaises(KeyError): self.store.contains("missing",**self.ident())

if __name__=="__main__": unittest.main()
