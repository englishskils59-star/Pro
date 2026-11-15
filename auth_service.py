"""Offline password authentication and revocable server-side sessions."""
import hashlib,hmac,secrets,time,re
from auth_store import database,initialize,log
from access_control import PERMISSIONS,DEFAULT_ROLES
SESSION_HOURS=8
IDLE_SECONDS=1800

def password_hash(password):
    if not isinstance(password,str) or not 12<=len(password)<=256:raise ValueError('password_policy')
    salt=secrets.token_hex(16)
    digest=hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1,dklen=32).hex()
    return f'scrypt$16384$8$1${salt}${digest}'
def verify(password,encoded):
    try:
        if not isinstance(password,str) or len(password)>256:return False
        scheme,n,r,p,salt,digest=encoded.split('$')
        if (scheme,n,r,p)!=('scrypt','16384','8','1'):return False
        got=hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=int(n),r=int(r),p=int(p),dklen=32).hex()
        return hmac.compare_digest(got,digest)
    except (ValueError,TypeError):return False
DUMMY='scrypt$16384$8$1$'+('00'*16)+'$'+('00'*32)
def token_digest(token):return hashlib.sha256(str(token).encode()).hexdigest()
def bootstrap(username,password):
    initialize();encoded=password_hash(password)
    with database() as c:
        if c.execute('SELECT 1 FROM users').fetchone():raise ValueError('already_initialized')
        for role,permissions in DEFAULT_ROLES.items():
            c.execute('INSERT INTO roles(name) VALUES(?)',(role,))
            c.executemany('INSERT INTO role_permissions VALUES(?,?)',[(role,p) for p in permissions])
        c.execute('INSERT INTO users(username,password_hash,role,created) VALUES(?,?,?,?)',(valid_username(username),encoded,'Admin',time.time()))
        log(c,'local-setup','bootstrap',username)
def valid_username(name):
    name=str(name).strip()
    if not re.fullmatch(r'[A-Za-z0-9_.@-]{3,64}',name):raise ValueError('username_policy')
    return name

def login(username,password):
    username=str(username).strip()[:64];now=time.time()
    with database() as c:
        c.execute('DELETE FROM attempts WHERE at<?',(now-86400,))
        per_user=c.execute('SELECT COUNT(*) FROM attempts WHERE lower(username)=lower(?) AND at>? AND success=0',(username,now-900)).fetchone()[0]
        global_rate=c.execute('SELECT COUNT(*) FROM attempts WHERE at>? AND success=0',(now-60,)).fetchone()[0]
        if per_user>=8 or global_rate>=80:
            log(c,'anonymous','login_throttled',username);return None,'login_failed'
        user=c.execute('SELECT * FROM users WHERE username=? COLLATE NOCASE',(username,)).fetchone()
        ok=verify(password,user['password_hash'] if user else DUMMY) and bool(user and user['active'])
        c.execute('INSERT INTO attempts(username,at,success) VALUES(?,?,?)',(username,now,int(ok)))
        log(c,user['username'] if ok else 'anonymous','login_success' if ok else 'login_failed',username)
        if not ok:return None,'login_failed'
        token=secrets.token_urlsafe(32)
        c.execute('INSERT INTO sessions VALUES(?,?,?,?,?,?)',(token_digest(token),user['id'],user['version'],now,now,now+SESSION_HOURS*3600))
        return token,None

def _resolve(c,token,touch=False):
    if not token:return None
    row=c.execute('SELECT u.*,s.expires,s.last_seen,s.version AS session_version FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.digest=?',(token_digest(token),)).fetchone()
    now=time.time()
    if not row or not row['active'] or row['session_version']!=row['version'] or row['expires']<=now or row['last_seen']<=now-IDLE_SECONDS:return None
    if touch:c.execute('UPDATE sessions SET last_seen=? WHERE digest=?',(now,token_digest(token)))
    return {k:row[k] for k in ['id','username','role','must_change','version']}
def resolve_session(token,touch=False):
    with database() as c:return _resolve(c,token,touch)
def _permitted(c,user,permission):
    if not user or user['must_change'] or permission not in PERMISSIONS:return False
    def one(p):
        override=c.execute('SELECT allowed FROM overrides WHERE user_id=? AND permission=?',(user['id'],p)).fetchone()
        if override is not None:return bool(override[0])
        return c.execute('SELECT 1 FROM role_permissions WHERE role=? AND permission=?',(user['role'],p)).fetchone() is not None
    if permission=='admin.manage':return user['role']=='Admin' and one(permission)
    return one(permission) and one(permission.split(':')[0]+':page.view')
def permitted(token,permission):
    with database() as c:return _permitted(c,_resolve(c,token),permission)
def _admin(c,token):
    user=_resolve(c,token)
    if not _permitted(c,user,'admin.manage'):raise PermissionError('admin_required')
    return user
def record_denial(token,permission,page):
    with database() as c:
        u=_resolve(c,token);log(c,u['username'] if u else 'anonymous','denied',str(page),{'permission':permission})
def logout(token):
    with database() as c:
        u=_resolve(c,token);c.execute('DELETE FROM sessions WHERE digest=?',(token_digest(token),));log(c,u['username'] if u else 'anonymous','logout')
def change_password(token,old,new):
    encoded=password_hash(new)
    with database() as c:
        u=_resolve(c,token)
        if not u:raise PermissionError('session_expired')
        row=c.execute('SELECT password_hash FROM users WHERE id=?',(u['id'],)).fetchone()
        if not verify(old,row[0]):raise ValueError('current_password_wrong')
        if verify(new,row[0]):raise ValueError('password_must_differ')
        c.execute('UPDATE users SET password_hash=?,must_change=0,version=version+1 WHERE id=?',(encoded,u['id']))
        c.execute('DELETE FROM sessions WHERE user_id=?',(u['id'],));log(c,u['username'],'password_changed',u['username'])
def users(token):
    with database() as c:
        _admin(c,token)
        return [dict(r) for r in c.execute('SELECT id,username,role,active,must_change,created FROM users ORDER BY username')]
def roles(token):
    with database() as c:
        _admin(c,token);return [r[0] for r in c.execute('SELECT name FROM roles ORDER BY name')]
def create_user(token,username,password,role):
    username=valid_username(username);encoded=password_hash(password)
    with database() as c:
        actor=_admin(c,token)
        if not c.execute('SELECT 1 FROM roles WHERE name=?',(role,)).fetchone():raise ValueError('unknown_role')
        c.execute('INSERT INTO users(username,password_hash,role,created) VALUES(?,?,?,?)',(username,encoded,role,time.time()));log(c,actor['username'],'user_created',username,{'role':role})
def update_user(token,uid,role,active):
    with database() as c:
        actor=_admin(c,token);u=c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone()
        if not u:raise ValueError('unknown_user')
        if not c.execute('SELECT 1 FROM roles WHERE name=?',(role,)).fetchone():raise ValueError('unknown_role')
        # Keep an enabled built-in Admin with no overrides as recovery authority.
        other=c.execute("SELECT COUNT(*) FROM users WHERE active=1 AND role='Admin' AND id<>?",(uid,)).fetchone()[0]
        if u['role']=='Admin' and u['active'] and not other and (role!='Admin' or not active):raise ValueError('last_admin')
        c.execute('UPDATE users SET role=?,active=?,version=version+1 WHERE id=?',(role,int(active),uid));c.execute('DELETE FROM sessions WHERE user_id=?',(uid,));log(c,actor['username'],'user_updated',u['username'],{'role':role,'active':bool(active)})
def reset_password(token,uid,password):
    encoded=password_hash(password)
    with database() as c:
        actor=_admin(c,token);u=c.execute('SELECT username FROM users WHERE id=?',(uid,)).fetchone()
        if not u:raise ValueError('unknown_user')
        c.execute('UPDATE users SET password_hash=?,must_change=1,version=version+1 WHERE id=?',(encoded,uid));c.execute('DELETE FROM sessions WHERE user_id=?',(uid,));log(c,actor['username'],'password_reset',u[0])
def get_permission_rows(token,uid=None,role=None):
    with database() as c:
        _admin(c,token)
        if uid is not None:
            u=c.execute('SELECT role FROM users WHERE id=?',(uid,)).fetchone()
            if not u:raise ValueError('unknown_user')
            role=u[0]
        inherited={r[0] for r in c.execute('SELECT permission FROM role_permissions WHERE role=?',(role,))}
        overrides=dict(c.execute('SELECT permission,allowed FROM overrides WHERE user_id=?',(uid,))) if uid is not None else {}
        return inherited,overrides

def save_overrides(token,uid,values):
    if not set(values)<=PERMISSIONS or any(v not in (None,True,False) for v in values.values()):raise ValueError('invalid_permissions')
    with database() as c:
        actor=_admin(c,token);u=c.execute('SELECT username,role FROM users WHERE id=?',(uid,)).fetchone()
        if not u:raise ValueError('unknown_user')
        if u['role']=='Admin' and any(v is not None for v in values.values()):raise ValueError('admin_overrides_protected')
        before=dict(c.execute('SELECT permission,allowed FROM overrides WHERE user_id=?',(uid,)))
        c.execute('DELETE FROM overrides WHERE user_id=?',(uid,))
        c.executemany('INSERT INTO overrides VALUES(?,?,?)',[(uid,p,int(v)) for p,v in values.items() if v is not None])
        log(c,actor['username'],'overrides_updated',u['username'],{'before':before,'after':values})
def save_role(token,name,permissions):
    name=str(name).strip()
    if not name or len(name)>64 or not set(permissions)<=PERMISSIONS:raise ValueError('invalid_role')
    with database() as c:
        actor=_admin(c,token)
        if name=='Admin' or 'admin.manage' in permissions:raise ValueError('admin_role_protected')
        before=[r[0] for r in c.execute('SELECT permission FROM role_permissions WHERE role=?',(name,))]
        c.execute('INSERT OR IGNORE INTO roles VALUES(?)',(name,));c.execute('DELETE FROM role_permissions WHERE role=?',(name,))
        c.executemany('INSERT INTO role_permissions VALUES(?,?)',[(name,p) for p in permissions]);log(c,actor['username'],'role_updated',name,{'before':before,'after':sorted(permissions)})
def audit_rows(token):
    with database() as c:
        _admin(c,token);return [dict(r) for r in c.execute('SELECT * FROM audit ORDER BY id DESC LIMIT 500')]
