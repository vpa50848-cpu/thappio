import os, pathlib, time, hmac, hashlib, secrets
import jwt, psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from fastapi import FastAPI, HTTPException, Depends, Header
from pydantic import BaseModel, Field

app = FastAPI()
SECRET = os.environ["JWT_SECRET"]

def q(sql, args=()):
    for attempt in range(3):  # retry connecting only, so a write never runs twice
        try:
            c = psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row, prepare_threshold=None, connect_timeout=5)
            break
        except psycopg.OperationalError:
            if attempt == 2: raise HTTPException(503, "Database is waking up, try again in a minute")
            time.sleep(attempt + 1)
    with c:
        cur = c.execute(sql, args)
        return cur.fetchall() if cur.description else []

def migrate():
    # schema.sql is safe to run repeatedly; add future changes to it
    q((pathlib.Path(__file__).parent.parent / "schema.sql").read_text())

def hash_pw(pw, salt=None):
    salt = salt or secrets.token_hex(16)
    return salt + "$" + hashlib.scrypt(pw.encode(), salt=salt.encode(), n=2**14, r=8, p=1).hex()

class Login(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=8, max_length=100)

class Label(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    design: dict

class Patch(BaseModel):
    active: bool | None = None
    password: str | None = Field(None, min_length=8, max_length=100)

def user(authorization: str = Header("")):
    try:
        uid = jwt.decode(authorization.removeprefix("Bearer "), SECRET, algorithms=["HS256"])["sub"]
    except jwt.PyJWTError:
        raise HTTPException(401, "Please sign in again")
    r = q("select id,username,role from app_users where id=%s and active", (int(uid),))
    if not r: raise HTTPException(401, "Account disabled")
    return r[0]

def admin(u=Depends(user)):
    if u["role"] != "admin": raise HTTPException(403, "Admin only")
    return u

@app.post("/api/login")
def login(b: Login):
    name = b.username.strip().lower()
    migrate()
    # first run: create the single admin from environment variables
    if not q("select 1 from app_users where role='admin'"):
        q("insert into app_users(username,password_hash,role) values(%s,%s,'admin') on conflict do nothing",
          (os.environ["ADMIN_USERNAME"].lower(), hash_pw(os.environ["ADMIN_PASSWORD"])))
    r = q("select * from app_users where username=%s and active", (name,))
    if not r or not hmac.compare_digest(hash_pw(b.password, r[0]["password_hash"].split("$")[0]), r[0]["password_hash"]):
        time.sleep(1)
        raise HTTPException(401, "Wrong username or password")
    token = jwt.encode({"sub": str(r[0]["id"]), "exp": int(time.time()) + 7*86400}, SECRET, "HS256")
    return {"token": token, "role": r[0]["role"], "username": name}

@app.get("/api/users")
def users(a=Depends(admin)):
    return q("select id,username,role,active from app_users order by id")

@app.post("/api/users")
def add_user(b: Login, a=Depends(admin)):
    r = q("insert into app_users(username,password_hash) values(%s,%s) on conflict do nothing returning id",
          (b.username.strip().lower(), hash_pw(b.password)))
    if not r: raise HTTPException(409, "Username already exists")
    return r[0]

@app.patch("/api/users/{i}")
def edit_user(i: int, b: Patch, a=Depends(admin)):
    if b.active is not None:
        q("update app_users set active=%s where id=%s and role='user'", (b.active, i))
    if b.password:
        q("update app_users set password_hash=%s where id=%s and role='user'", (hash_pw(b.password), i))
    return {"ok": True}

@app.delete("/api/users/{i}")
def del_user(i: int, a=Depends(admin)):
    q("delete from app_users where id=%s and role='user'", (i,))
    return {"ok": True}

@app.get("/api/labels")
def labels(trash: bool = False, u=Depends(user)):
    return q("select id,name,design from labels where user_id=%s and (deleted_at is not null)=%s order by updated_at desc", (u["id"], trash))

@app.post("/api/labels/{i}/restore")
def restore(i: int, u=Depends(user)):
    q("update labels set deleted_at=null where id=%s and user_id=%s", (i, u["id"]))
    return {"ok": True}

@app.post("/api/labels")
def create(b: Label, u=Depends(user)):
    return q("insert into labels(user_id,name,design) values(%s,%s,%s) returning id",
             (u["id"], b.name, Jsonb(b.design)))[0]

@app.put("/api/labels/{i}")
def update(i: int, b: Label, u=Depends(user)):
    r = q("update labels set name=%s,design=%s,updated_at=now() where id=%s and user_id=%s and deleted_at is null returning id",
          (b.name, Jsonb(b.design), i, u["id"]))
    if not r: raise HTTPException(404, "Label not found")
    return r[0]

@app.delete("/api/labels/{i}")
def delete(i: int, u=Depends(user)):
    q("update labels set deleted_at=now() where id=%s and user_id=%s", (i, u["id"]))
    return {"ok": True}

@app.get("/api/templates")
def templates(u=Depends(user)):
    return q("select id,name,design from templates order by name")

@app.post("/api/templates")
def add_template(b: Label, a=Depends(admin)):
    if len(str(b.design)) > 1_500_000: raise HTTPException(413, "Template is too large")
    return q("insert into templates(name,design) values(%s,%s) returning id", (b.name, Jsonb(b.design)))[0]

@app.delete("/api/templates/{i}")
def del_template(i: int, a=Depends(admin)):
    q("delete from templates where id=%s", (i,))
    return {"ok": True}

@app.get("/api/cron")
def cron(authorization: str = Header("")):
    if authorization != f"Bearer {os.environ['CRON_SECRET']}": raise HTTPException(401)
    migrate()
    q("delete from labels where deleted_at < now() - interval '30 days'")
    return {"database": "up"}

@app.get("/api/health")
def health():
    q("select 1")
    return {"status": "ok"}
