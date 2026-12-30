"""Durable provider-neutral viewer membership groups."""
from __future__ import annotations
import json, os, re, stat, tempfile, threading, unicodedata, uuid, warnings
from contextlib import contextmanager
from pathlib import Path

_SCHEMA=1
_MAX_GROUPS=100
_MAX_MEMBERS=10000
_ID=re.compile(r"^[A-Za-z0-9:_-]{1,128}$")
_PROVIDER=re.compile(r"^[a-z][a-z0-9_-]{0,31}$")

def _value(value, field, limit=64):
    if not isinstance(value,str): raise ValueError(f"{field} must be text")
    value=unicodedata.normalize("NFKC",value).strip()
    if not value or len(value)>limit or any(ord(c)<32 for c in value): raise ValueError(f"{field} is invalid")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ValueError(f"{field} is invalid") from exc
    return value

def _identity(provider,platform,account_id,user_id):
    p=_value(provider,"provider",32).lower(); pl=_value(platform,"platform",32).lower()
    a=_value(account_id,"account_id",128); u=_value(user_id,"user_id",128)
    if not _PROVIDER.fullmatch(p) or not _PROVIDER.fullmatch(pl) or not _ID.fullmatch(a) or not _ID.fullmatch(u):
        raise ValueError("provider-qualified user identity is invalid")
    return p,pl,a,u

class MembershipConflict(ValueError):
    """Optimistic-concurrency conflict for membership group updates."""


class MembershipGroupStore:
    """Atomic JSON store; immutable provider IDs, never mutable login labels, define membership."""
    def __init__(self,path):
        self.path=Path(path); self._lock=threading.RLock()
        self._state=self._load()


    @contextmanager
    def _process_lock(self):
        """Serialize read-modify-write transactions across runtime processes."""
        self.path.parent.mkdir(parents=True,exist_ok=True)
        lock_path=self.path.with_name(self.path.name+".lock")
        fd=os.open(lock_path,os.O_CREAT|os.O_RDWR|getattr(os,"O_NOFOLLOW",0),0o600)
        try:
            os.fchmod(fd,0o600)
            if os.name=="nt":
                import msvcrt
                if os.fstat(fd).st_size==0:
                    os.write(fd,b"\\0")
                os.lseek(fd,0,os.SEEK_SET)
                msvcrt.locking(fd,msvcrt.LK_LOCK,1)
                try: yield
                finally:
                    os.lseek(fd,0,os.SEEK_SET)
                    msvcrt.locking(fd,msvcrt.LK_UNLCK,1)
            else:
                import fcntl
                fcntl.flock(fd,fcntl.LOCK_EX)
                try: yield
                finally: fcntl.flock(fd,fcntl.LOCK_UN)
        finally:
            os.close(fd)

    def _empty(self): return {"schema_version":_SCHEMA,"revision":0,"groups":{}}

    def _load(self):
        flags=os.O_RDONLY|getattr(os,"O_NOFOLLOW",0)|getattr(os,"O_CLOEXEC",0)
        try:
            fd=os.open(self.path,flags)
        except FileNotFoundError:
            return self._empty()
        except OSError as exc:
            import errno
            if exc.errno==errno.ELOOP:
                raise ValueError("membership state file is unsafe") from exc
            raise
        try:
            st=os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_mode & 0o077:
                raise ValueError("membership state permissions are unsafe")
            if st.st_size>16*1024*1024:
                raise ValueError("membership state is too large")
            with os.fdopen(fd,"rb") as source:
                fd=None
                raw=source.read(16*1024*1024+1)
            if len(raw)>16*1024*1024:
                raise ValueError("membership state is too large")
            state=json.loads(raw.decode("utf-8"))
        except (OSError,UnicodeError,json.JSONDecodeError,RecursionError) as exc:
            raise ValueError("membership state is invalid") from exc
        finally:
            if fd is not None:
                os.close(fd)
        if (not isinstance(state,dict) or type(state.get("schema_version")) is not int or state.get("schema_version")!=_SCHEMA or type(state.get("revision")) is not int
            or state["revision"]<0 or not isinstance(state.get("groups"),dict) or len(state["groups"])>_MAX_GROUPS):
            raise ValueError("membership state schema is invalid")
        seen_names=set()
        for gid,g in state["groups"].items():
            if (not isinstance(gid,str) or not _ID.fullmatch(gid) or not isinstance(g,dict)
                or not isinstance(g.get("name"),str) or _value(g["name"],"group name")!=g["name"]
                or not isinstance(g.get("members"),dict) or len(g["members"])>_MAX_MEMBERS):
                raise ValueError("membership group record is invalid")
            normalized_name=g["name"].casefold()
            if normalized_name in seen_names: raise ValueError("membership group names are duplicated")
            seen_names.add(normalized_name)
            for key,m in g["members"].items():
                if not isinstance(m,dict) or m.get("identity_key")!=key: raise ValueError("membership member record is invalid")
                if key!=":".join(_identity(m.get("provider"),m.get("platform"),m.get("account_id"),m.get("user_id"))):
                    raise ValueError("membership member identity is inconsistent")
                for f in ("login","display_name"):
                    if m.get(f) is not None: _value(m[f],f)
        return state

    def _save(self,state):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        fd,tmp=tempfile.mkstemp(prefix=".membership-",dir=self.path.parent)
        try:
            os.fchmod(fd,0o600)
            out=os.fdopen(fd,"w",encoding="utf-8")
            fd=None  # Ownership transfers to the file object only after fdopen succeeds.
            with out:
                json.dump(state,out,ensure_ascii=False,sort_keys=True,separators=(",",":")); out.flush(); os.fsync(out.fileno())
            os.replace(tmp,self.path)
            # Replacement is already visible. A directory-fsync failure means
            # durability is uncertain, not that the transaction was rolled back.
            try:
                dfd=os.open(self.path.parent,os.O_RDONLY|getattr(os,"O_DIRECTORY",0))
                try: os.fsync(dfd)
                finally: os.close(dfd)
            except OSError as exc:
                warnings.warn("membership state was replaced but directory fsync failed; durability is uncertain",RuntimeWarning)
        except BaseException:
            if fd is not None:
                try: os.close(fd)
                except OSError: pass
            try: os.unlink(tmp)
            except OSError: pass
            raise

    def _check_revision(self,expected_revision):
        if expected_revision is not None and (type(expected_revision) is not int or expected_revision!=self._state["revision"]):
            raise MembershipConflict("membership revision conflict")

    def _commit(self,state,expected_revision):
        self._check_revision(expected_revision)
        state["revision"]=self._state["revision"]+1
        self._save(state)
        self._state=state
        return state["revision"]

    def snapshot(self):
        with self._lock:
            self._state=self._load()
            return json.loads(json.dumps(self._state))

    def create_group(self,name,*,group_id=None,expected_revision=None):
        name=_value(name,"group name")
        with self._lock, self._process_lock():
            self._state=self._load()
            s=self.snapshot()
            if len(s["groups"])>=_MAX_GROUPS: raise ValueError("membership group limit reached")
            if any(g["name"].casefold()==name.casefold() for g in s["groups"].values()): raise ValueError("membership group name already exists")
            gid=_value(group_id or str(uuid.uuid4()),"group_id",128)
            if not _ID.fullmatch(gid) or gid in s["groups"]: raise ValueError("group_id is invalid or already exists")
            s["groups"][gid]={"name":name,"members":{}}
            self._commit(s,expected_revision)
            return {"id":gid,"name":name,"member_count":0,"revision":self._state["revision"]}

    def add_member(self,group_id,member=None,*,provider=None,platform=None,account_id=None,user_id=None,login=None,display_name=None,expected_revision=None):
        if member is not None:
            if not isinstance(member,dict) or set(member)-{"provider","platform","account_id","user_id","login","display_name"}:
                raise ValueError("membership member must be a provider-qualified identity")
            provider=member.get("provider"); platform=member.get("platform")
            account_id=member.get("account_id"); user_id=member.get("user_id")
            login=member.get("login"); display_name=member.get("display_name")
        ident=_identity(provider,platform,account_id,user_id); key=":".join(ident)
        labels={f:(_value(v,f) if v is not None else None) for f,v in (("login",login),("display_name",display_name))}
        with self._lock, self._process_lock():
            self._state=self._load()
            self._check_revision(expected_revision)
            s=self.snapshot(); g=s["groups"].get(group_id)
            if g is None: raise KeyError("membership group not found")
            if key in g["members"]: return "exists"
            if len(g["members"])>=_MAX_MEMBERS: raise ValueError("membership group member limit reached")
            g["members"][key]={"identity_key":key,"provider":ident[0],"platform":ident[1],"account_id":ident[2],"user_id":ident[3],**labels}
            self._commit(s,expected_revision); return "added"

    def remove_member(self,group_id,member=None,*,provider=None,platform=None,account_id=None,user_id=None,expected_revision=None):
        if member is not None:
            if not isinstance(member,dict) or set(member)-{"provider","platform","account_id","user_id"}:
                raise ValueError("membership member must be a provider-qualified identity")
            provider=member.get("provider"); platform=member.get("platform")
            account_id=member.get("account_id"); user_id=member.get("user_id")
        key=":".join(_identity(provider,platform,account_id,user_id))
        with self._lock, self._process_lock():
            self._state=self._load()
            self._check_revision(expected_revision)
            s=self.snapshot(); g=s["groups"].get(group_id)
            if g is None: raise KeyError("membership group not found")
            if key not in g["members"]: return "not_found"
            del g["members"][key]; self._commit(s,expected_revision); return "removed"

    def contains(self,group_id,member=None,*,provider=None,platform=None,account_id=None,user_id=None):
        if member is not None:
            if not isinstance(member,dict) or set(member)-{"provider","platform","account_id","user_id"}:
                raise ValueError("membership member must be a provider-qualified identity")
            provider=member.get("provider"); platform=member.get("platform")
            account_id=member.get("account_id"); user_id=member.get("user_id")
        key=":".join(_identity(provider,platform,account_id,user_id))
        with self._lock:
            self._state=self._load()
            g=self._state["groups"].get(group_id)
            if g is None: raise KeyError("membership group not found")
            return key in g["members"]

    def list_groups(self):
        with self._lock:
            self._state=self._load()
            return [{"id":gid,"name":g["name"],"member_count":len(g["members"])} for gid,g in sorted(self._state["groups"].items())]

    def rename_group(self,group_id,name,*,expected_revision=None):
        name=_value(name,"group name")
        with self._lock, self._process_lock():
            self._state=self._load()
            self._check_revision(expected_revision)
            s=self.snapshot(); group=s["groups"].get(group_id)
            if group is None: raise KeyError("membership group not found")
            if any(gid!=group_id and item["name"].casefold()==name.casefold()
                   for gid,item in s["groups"].items()):
                raise ValueError("membership group name already exists")
            if group["name"]==name:
                return {"id":group_id,"name":name,"member_count":len(group["members"]),"revision":self._state["revision"]}
            group["name"]=name; self._commit(s,expected_revision)
            return {"id":group_id,"name":name,"member_count":len(group["members"]),"revision":self._state["revision"]}

    def delete_group(self,group_id,*,expected_revision=None):
        with self._lock, self._process_lock():
            self._state=self._load()
            self._check_revision(expected_revision)
            s=self.snapshot()
            if group_id not in s["groups"]: raise KeyError("membership group not found")
            del s["groups"][group_id]; self._commit(s,expected_revision)
            return True

    def clear_members(self,group_id,*,expected_revision=None):
        with self._lock, self._process_lock():
            self._state=self._load()
            self._check_revision(expected_revision)
            s=self.snapshot(); group=s["groups"].get(group_id)
            if group is None: raise KeyError("membership group not found")
            removed=len(group["members"])
            if removed:
                group["members"]={}; self._commit(s,expected_revision)
            return removed
