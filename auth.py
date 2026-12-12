import os, re, hashlib, hmac, base64
from datetime import datetime, timezone
from mechworks.db import query, execute, audit

def hash_password(password):
    if len(password)<12: raise ValueError("Password must contain at least 12 characters.")
    salt=os.urandom(16)
    digest=hashlib.scrypt(password.encode(),salt=salt,n=2**14,r=8,p=1,dklen=32)
    return "scrypt$"+base64.b64encode(salt).decode()+"$"+base64.b64encode(digest).decode()

def verify_password(password, stored):
    try:
        scheme,salt_b64,digest_b64=stored.split("$",2)
        if scheme!="scrypt": return False
        salt=base64.b64decode(salt_b64,validate=True)
        expected=base64.b64decode(digest_b64,validate=True)
        actual=hashlib.scrypt(password.encode(),salt=salt,n=2**14,r=8,p=1,dklen=len(expected))
        return hmac.compare_digest(actual,expected)
    except (ValueError,TypeError):
        return False

def ensure_admin():
    if query("SELECT id FROM users WHERE username='admin'"): return
    password=os.environ.get("MECHWORKS_ADMIN_PASSWORD")
    if not password or len(password)<12:
        return
    execute("INSERT INTO users(username,password_hash,role,created_at) VALUES(?,?,?,?)",
            ("admin",hash_password(password),"admin",datetime.now(timezone.utc).isoformat()))

def authenticate(username,password):
    rows=query("SELECT * FROM users WHERE username=?",(username.strip(),))
    if not rows: return None
    row=rows[0]
    valid=verify_password(password,row["password_hash"])
    if not valid: return None
    audit(row["username"],"login","user",row["id"])
    return {"id":row["id"],"username":row["username"],"role":row["role"]}

def create_user(username,password,role):
    username=username.strip()
    if not re.fullmatch(r"[A-Za-z0-9_.-]{3,32}",username):
        raise ValueError("Username must be 3–32 characters: letters, numbers, dot, underscore or hyphen.")
    if role not in ("admin","technician","viewer"): raise ValueError("Invalid role.")
    execute("INSERT INTO users(username,password_hash,role,created_at) VALUES(?,?,?,?)",
            (username,hash_password(password),role,datetime.now(timezone.utc).isoformat()))
