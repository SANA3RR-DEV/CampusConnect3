"""SQLite persistence. Graph/trie are rebuilt in memory from persisted rows."""
import os, sqlite3, threading, time, uuid
from pathlib import Path
from .dsa import SocialGraph, UserTrie, merge_newest_first

DB_PATH = os.getenv("CAMPUSCONNECT_DB", str(Path(__file__).resolve().parents[1] / "campusconnect.db"))
_lock = threading.RLock()

def connect():
    db = sqlite3.connect(DB_PATH, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db

def initialize():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, name TEXT NOT NULL, programme TEXT DEFAULT '', year TEXT DEFAULT '', bio TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS connection_requests(id TEXT PRIMARY KEY, sender TEXT NOT NULL REFERENCES users(id), receiver TEXT NOT NULL REFERENCES users(id), status TEXT NOT NULL DEFAULT 'pending', created_at INTEGER NOT NULL, UNIQUE(sender, receiver));
        CREATE TABLE IF NOT EXISTS connections(user_a TEXT NOT NULL REFERENCES users(id), user_b TEXT NOT NULL REFERENCES users(id), PRIMARY KEY(user_a,user_b), CHECK(user_a < user_b));
        CREATE TABLE IF NOT EXISTS posts(id TEXT PRIMARY KEY, author_id TEXT NOT NULL REFERENCES users(id), body TEXT NOT NULL, created_at INTEGER NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_posts_author_time ON posts(author_id, created_at DESC);
        """)

def load_indexes():
    graph = SocialGraph(); trie = UserTrie()
    with connect() as db:
        for row in db.execute("SELECT id, username, name FROM users"):
            graph.add_user(row['id']); trie.insert(row['username'], row['id']); trie.insert(row['name'], row['id'])
        for row in db.execute("SELECT user_a,user_b FROM connections"):
            graph.add_connection(row['user_a'], row['user_b'])
    return graph, trie

def user_dict(row): return dict(row) if row else None

def create_user(username, name, programme='', year='', bio=''):
    username = username.strip().lstrip('@').lower()
    if len(username) < 3: raise ValueError('Username must contain at least 3 characters')
    if len(name.strip()) < 2: raise ValueError('Name must contain at least 2 characters')
    uid = str(uuid.uuid4())
    with _lock, connect() as db:
        db.execute('INSERT INTO users(id,username,name,programme,year,bio) VALUES(?,?,?,?,?,?)',(uid,username,name.strip(),programme,year,bio))
    return {'id':uid,'username':username,'name':name.strip(),'programme':programme,'year':year,'bio':bio}

def get_user(uid):
    with connect() as db: return user_dict(db.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone())

def list_users():
    with connect() as db: return [dict(r) for r in db.execute('SELECT * FROM users ORDER BY name')]

def send_request(sender, receiver):
    if sender == receiver: raise ValueError('Cannot connect to yourself')
    with _lock, connect() as db:
        for uid in (sender,receiver):
            if not db.execute('SELECT 1 FROM users WHERE id=?',(uid,)).fetchone(): raise LookupError(f'User not found: {uid}')
        pair = db.execute('SELECT 1 FROM connections WHERE user_a=? AND user_b=?',(min(sender,receiver),max(sender,receiver))).fetchone()
        if pair: raise ValueError('Already connected')
        existing = db.execute("SELECT id,status FROM connection_requests WHERE sender=? AND receiver=?",(sender,receiver)).fetchone()
        if existing and existing['status']=='pending': raise ValueError('Request already pending')
        # An incoming pending request can be accepted directly.
        incoming = db.execute("SELECT id FROM connection_requests WHERE sender=? AND receiver=? AND status='pending'",(receiver,sender)).fetchone()
        if incoming: return {'request_id':incoming['id'],'status':'incoming_request_exists'}
        rid=str(uuid.uuid4()); db.execute('INSERT OR REPLACE INTO connection_requests VALUES(?,?,?,?,?)',(rid,sender,receiver,'pending',int(time.time())))
    return {'request_id':rid,'status':'pending'}

def accept_request(request_id):
    with _lock, connect() as db:
        row=db.execute("SELECT sender,receiver FROM connection_requests WHERE id=? AND status='pending'",(request_id,)).fetchone()
        if not row: raise LookupError('Pending request not found')
        a,b=sorted((row['sender'],row['receiver']))
        db.execute('INSERT OR IGNORE INTO connections(user_a,user_b) VALUES(?,?)',(a,b))
        db.execute("UPDATE connection_requests SET status='accepted' WHERE id=?",(request_id,))
    return {'status':'accepted','user_a':a,'user_b':b}

def update_request(request_id, status):
    with _lock, connect() as db:
        cur=db.execute("UPDATE connection_requests SET status=? WHERE id=? AND status='pending'",(status,request_id))
        if cur.rowcount==0: raise LookupError('Pending request not found')
    return {'status':status}

def remove_connection(a,b):
    with _lock, connect() as db: db.execute('DELETE FROM connections WHERE user_a=? AND user_b=?',(min(a,b),max(a,b)))
    return {'status':'removed'}

def pending_requests(uid):
    with connect() as db:
        return [dict(r) for r in db.execute("SELECT r.id AS request_id,r.sender,r.receiver,r.created_at,u.name,u.username FROM connection_requests r JOIN users u ON u.id=r.sender WHERE r.receiver=? AND r.status='pending' ORDER BY r.created_at DESC",(uid,))]

def create_post(author_id, body):
    if not body.strip(): raise ValueError('Post cannot be empty')
    pid=str(uuid.uuid4()); created=int(time.time())
    with _lock, connect() as db:
        if not db.execute('SELECT 1 FROM users WHERE id=?',(author_id,)).fetchone(): raise LookupError('User not found')
        db.execute('INSERT INTO posts VALUES(?,?,?,?)',(pid,author_id,body.strip(),created))
    return {'id':pid,'author_id':author_id,'body':body.strip(),'created_at':created}

def feed(uid, limit=50):
    graph,_=load_indexes()
    visible={uid}|graph.adjacency.get(uid,set())
    streams=[]
    with connect() as db:
        for author in visible:
            rows=[dict(r) for r in db.execute('SELECT * FROM posts WHERE author_id=? ORDER BY created_at DESC,id DESC',(author,))]
            streams.append(rows)
    return merge_newest_first(streams,limit)
