"""Durable provider-neutral viewer membership groups (application-owned)."""
from __future__ import annotations
import copy,json,os,re,secrets,stat,tempfile,threading
from pathlib import Path
SCHEMA=1; MAX_GROUPS=500; MAX_MEMBERS=100000; MAX_BYTES=32*1024*1024
ID=re.compile(r"^[A-Za-z0-9_-]{1,64}$"); _LOCKS={}; _GUARD=threading.Lock()
def _text(v,label,n,optional=False):
 if optional and v is None:return None
 if not isinstance(v,str) or not v.strip() or len(v)>n or any(ord(c)<32 or 0x7f<=ord(c)<=0x9f or 0xd800<=ord(c)<=0xdfff for c in v):raise ValueError(f"Invalid {label}.")
 return v.strip()
def validate_member(v):
 if not isinstance(v,dict) or set(v)-{"provider","platform","account_id","user_id","login","display_name"}:raise ValueError("Invalid member.")
 return {k:_text(v.get(k),k,n,k in ("login","display_name")) for k,n in (("provider",48),("platform",48),("account_id",256),("user_id",256),("login",128),("display_name",128))}
def member_key(v):
 m=validate_member(v);return json.dumps([m[k] for k in ("provider","platform","account_id","user_id")],ensure_ascii=False,separators=(",",":"))
def validate_document(v):
 if not isinstance(v,dict) or set(v)!={"schema_version","revision","groups"} or type(v.get("schema_version")) is not int or v["schema_version"]!=SCHEMA or type(v.get("revision")) is not int or v["revision"]<0 or not isinstance(v.get("groups"),list) or len(v["groups"])>MAX_GROUPS:raise ValueError("Invalid membership document.")
 groups=[];ids=set();names=set()
 for g in v["groups"]:
  if not isinstance(g,dict) or set(g)!={"id","name","members"}:raise ValueError("Invalid group.")
  gid=_text(g["id"],"group ID",64);name=_text(g["name"],"group name",80);members=g["members"]
  if not ID.fullmatch(gid) or not isinstance(members,list) or len(members)>MAX_MEMBERS or gid in ids or name.casefold() in names:raise ValueError("Invalid or duplicate group.")
  ids.add(gid);names.add(name.casefold());items=[];keys=set()
  for x in members:
   m=validate_member(x);k=member_key(m)
   if k in keys:raise ValueError("Duplicate member.")
   keys.add(k);items.append(m)
  groups.append({"id":gid,"name":name,"members":items})
 return {"schema_version":SCHEMA,"revision":v["revision"],"groups":groups}
class MembershipConflict(RuntimeError):pass
class MembershipGroupStore:
 def __init__(self,path):
  self.path=Path(path);self.lock_path=self.path.with_name(self.path.name+".lock")
  with _GUARD:self.thread_lock=_LOCKS.setdefault(str(self.path.absolute()),threading.RLock())
 def _guard(self):
  class G:
   def __init__(s,o):s.o=o
   def __enter__(s):
    o=s.o;o.path.parent.mkdir(parents=True,exist_ok=True);p=o.path.parent.lstat()
    if stat.S_ISLNK(p.st_mode) or not stat.S_ISDIR(p.st_mode):raise OSError("Unsafe membership directory.")
    if os.name=="posix" and (p.st_uid!=os.geteuid() or stat.S_IMODE(p.st_mode)&0o077):raise OSError("Unsafe membership directory permissions.")
    o.thread_lock.acquire()
    try:
     s.fd=os.open(o.lock_path,os.O_RDWR|os.O_CREAT|getattr(os,"O_NOFOLLOW",0),0o600);st=os.fstat(s.fd)
     if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1:raise OSError("Unsafe membership lock.")
     if os.name=="posix":
      if st.st_uid!=os.geteuid() or stat.S_IMODE(st.st_mode)&0o077:raise OSError("Unsafe membership lock permissions.")
      import fcntl;fcntl.flock(s.fd,fcntl.LOCK_EX)
     else:
      import msvcrt;os.lseek(s.fd,0,0);msvcrt.locking(s.fd,msvcrt.LK_LOCK,1)
     return s
    except BaseException:
     if hasattr(s,"fd"):os.close(s.fd)
     o.thread_lock.release();raise
   def __exit__(s,*a):
    try:
     if os.name=="posix":
      import fcntl;fcntl.flock(s.fd,fcntl.LOCK_UN)
     else:
      import msvcrt;os.lseek(s.fd,0,0);msvcrt.locking(s.fd,msvcrt.LK_UNLCK,1)
    finally:os.close(s.fd);s.o.thread_lock.release()
  return G(self)
 @staticmethod
 def _pairs(pairs):
  d={}
  for k,v in pairs:
   if k in d:raise ValueError("Duplicate JSON key.")
   d[k]=v
  return d
 def _read(self):
  try:fd=os.open(self.path,os.O_RDONLY|getattr(os,"O_NOFOLLOW",0))
  except FileNotFoundError:return {"schema_version":SCHEMA,"revision":0,"groups":[]}
  try:
   st=os.fstat(fd)
   if not stat.S_ISREG(st.st_mode) or st.st_size>MAX_BYTES:raise OSError("Unsafe or oversized membership file.")
   if os.name=="posix" and (st.st_uid!=os.geteuid() or st.st_nlink!=1 or stat.S_IMODE(st.st_mode)&0o077):raise OSError("Unsafe membership file permissions.")
   with os.fdopen(fd,"rb") as f:fd=-1;raw=f.read(MAX_BYTES+1)
  finally:
   if fd>=0:os.close(fd)
  if len(raw)>MAX_BYTES:raise ValueError("Membership file oversized.")
  try:v=json.loads(raw.decode("utf-8"),object_pairs_hook=self._pairs)
  except (UnicodeError,json.JSONDecodeError,RecursionError):raise ValueError("Membership file invalid.") from None
  return validate_document(v)
 def _write(self,d):
  raw=json.dumps(d,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()
  if len(raw)>MAX_BYTES:raise ValueError("Membership file oversized.")
  fd,tmp=tempfile.mkstemp(prefix=".membership-",dir=self.path.parent)
  try:
   if hasattr(os,"fchmod"):os.fchmod(fd,0o600)
   with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
   os.replace(tmp,self.path);dfd=os.open(self.path.parent,os.O_RDONLY|getattr(os,"O_DIRECTORY",0))
   try:os.fsync(dfd)
   finally:os.close(dfd)
  finally:
   try:os.unlink(tmp)
   except FileNotFoundError:pass
 def _check(self,d,expected):
  if expected is not None and (type(expected)is not int or expected!=d["revision"]):raise MembershipConflict("Stale membership revision.")
 def _group(self,d,gid):
  gid=_text(gid,"group ID",64)
  for g in d["groups"]:
   if g["id"]==gid:return g
  raise KeyError("Membership group not found.")
 def _commit(self,d):
  if d["revision"]>=2**63-1:raise OSError("Membership revision is exhausted.")
  d["revision"]+=1;self._write(d)
 def snapshot(self):
  with self._guard():return copy.deepcopy(self._read())
 def create_group(self,name,expected_revision=None):
  name=_text(name,"group name",80)
  with self._guard():
   d=self._read();self._check(d,expected_revision)
   if any(g["name"].casefold()==name.casefold() for g in d["groups"]):raise ValueError("Group name exists.")
   if len(d["groups"])>=MAX_GROUPS:raise ValueError("Maximum groups reached.")
   g={"id":secrets.token_urlsafe(12).replace("-","_"),"name":name,"members":[]};d["groups"].append(g);self._commit(d);return copy.deepcopy(g)
 def add_member(self,gid,member,expected_revision=None):
  m=validate_member(member);k=member_key(m)
  with self._guard():
   d=self._read();self._check(d,expected_revision);g=self._group(d,gid)
   for index, existing in enumerate(g["members"]):
    if member_key(existing)==k:
     # Stable identity preserves membership; refresh mutable labels when
     # Twitch login/display name changes instead of retaining stale labels.
     if existing == m:return False
     g["members"][index]=m;self._commit(d);return True
   if len(g["members"])>=MAX_MEMBERS:raise ValueError("Group full.")
   g["members"].append(m);self._commit(d);return True
 def remove_member(self,gid,member,expected_revision=None):
  k=member_key(member)
  with self._guard():
   d=self._read();self._check(d,expected_revision);g=self._group(d,gid);n=len(g["members"]);g["members"]=[x for x in g["members"] if member_key(x)!=k]
   if len(g["members"])==n:return False
   self._commit(d);return True
 def clear_members(self,gid,expected_revision=None):
  """Atomically remove every member from one group using optimistic revision control."""
  with self._guard():
   d=self._read();self._check(d,expected_revision);g=self._group(d,gid)
   removed=len(g["members"])
   if removed:
    g["members"]=[]
    self._commit(d)
   return removed
 def contains(self,gid,member):
  k=member_key(member)
  with self._guard():return any(member_key(x)==k for x in self._group(self._read(),gid)["members"])
 def rename_group(self,gid,name,expected_revision=None):
  name=_text(name,"group name",80)
  with self._guard():
   d=self._read();self._check(d,expected_revision);g=self._group(d,gid)
   if any(x["id"]!=gid and x["name"].casefold()==name.casefold() for x in d["groups"]):raise ValueError("Group name exists.")
   g["name"]=name;self._commit(d);return copy.deepcopy(g)
 def delete_group(self,gid,expected_revision=None):
  with self._guard():
   d=self._read();self._check(d,expected_revision);n=len(d["groups"]);d["groups"]=[x for x in d["groups"] if x["id"]!=gid]
   if len(d["groups"])==n:return False
   self._commit(d);return True
 def export_document(self):return self.snapshot()
 def preview_import(self,value):
  d=validate_document(value);c=self.snapshot()
  return {"valid":True,"group_count":len(d["groups"]),"member_count":sum(len(g["members"]) for g in d["groups"]),"source_revision":d["revision"],"current_revision":c["revision"],"replacement_required":True}
 def import_document(self,value,expected_revision):
  d=validate_document(value)
  with self._guard():
   c=self._read();self._check(c,expected_revision)
   if c["revision"]>=2**63-1:raise OSError("Membership revision is exhausted.")
   d["revision"]=c["revision"]+1;self._write(d);return copy.deepcopy(d)
