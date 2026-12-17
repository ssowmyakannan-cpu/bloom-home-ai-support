"""Local SQLite support queue. No external notifications or customer accounts."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4
from datetime import datetime, timezone

DB_PATH = Path(__file__).resolve().parent / 'support_data' / 'tickets.sqlite3'
STATUSES = ('Open', 'In progress', 'Resolved')


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


@contextmanager
def connect(path=DB_PATH):
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute('''CREATE TABLE IF NOT EXISTS tickets (
            id TEXT PRIMARY KEY, owner TEXT NOT NULL, request_key TEXT NOT NULL,
            question TEXT NOT NULL, context TEXT NOT NULL, status TEXT NOT NULL,
            reply TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            UNIQUE(owner, request_key), CHECK(status IN ('Open','In progress','Resolved'))
        )''')
        # One-time migration: preserve existing requests and their last saved replies.
        if conn.execute('PRAGMA user_version').fetchone()[0] < 1:
            _migrate(conn)
        with conn:
            yield conn
    finally:
        conn.close()


def _migrate(conn):
        conn.execute('BEGIN IMMEDIATE')
        try:
            conn.execute('''CREATE TABLE IF NOT EXISTS ticket_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_id TEXT NOT NULL REFERENCES tickets(id),
                sender TEXT NOT NULL CHECK(sender IN ('customer','agent')),
                text TEXT NOT NULL, created_at TEXT NOT NULL,
                message_key TEXT NOT NULL, UNIQUE(ticket_id, message_key)
            )''')
            if conn.execute('PRAGMA user_version').fetchone()[0] < 1:
                conn.execute("""INSERT OR IGNORE INTO ticket_messages
                    (ticket_id,sender,text,created_at,message_key)
                    SELECT id,'customer',question,created_at,'initial' FROM tickets""")
                conn.execute("""INSERT OR IGNORE INTO ticket_messages
                    (ticket_id,sender,text,created_at,message_key)
                    SELECT id,'agent',reply,updated_at,'legacy-reply' FROM tickets WHERE reply != ''""")
                conn.execute('PRAGMA user_version=1')
            conn.commit()
        except Exception:
            conn.rollback()
            raise


def create_ticket(owner, request_key, question, context='', path=DB_PATH):
    if not owner or not request_key or not question.strip() or len(question) > 500 or len(context) > 500:
        raise ValueError('Invalid support request.')
    with connect(path) as db:
        db.execute('BEGIN IMMEDIATE')
        old = db.execute('SELECT * FROM tickets WHERE owner=? AND request_key=?', (owner, request_key)).fetchone()
        if old:
            return dict(old)
        count = db.execute('SELECT COUNT(*) FROM tickets WHERE owner=?', (owner,)).fetchone()[0]
        if count >= 10:
            raise ValueError('Demo ticket limit reached for this conversation.')
        ticket_id = uuid4().hex
        stamp = now()
        db.execute('INSERT INTO tickets (id,owner,request_key,question,context,status,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?)',
                   (ticket_id, owner, request_key, question, context, 'Open', stamp, stamp))
        _append(db, ticket_id, 'customer', question, 'initial')
        return dict(db.execute('SELECT * FROM tickets WHERE id=?', (ticket_id,)).fetchone())


def customer_ticket(owner, request_key, path=DB_PATH):
    with connect(path) as db:
        row = db.execute('SELECT * FROM tickets WHERE owner=? AND request_key=?', (owner, request_key)).fetchone()
        return dict(row) if row else None


def agent_queue(path=DB_PATH):
    with connect(path) as db:
        return [dict(r) for r in db.execute("SELECT id, question, context, status, reply, created_at, updated_at FROM tickets ORDER BY CASE WHEN status='Resolved' THEN 1 ELSE 0 END, updated_at DESC, id DESC LIMIT 100")]


def update_ticket(ticket_id, status, reply, path=DB_PATH):
    if status not in STATUSES or not isinstance(reply, str) or len(reply) > 2000:
        raise ValueError('Invalid ticket update.')
    reply = reply.strip()
    if status == 'Resolved' and not reply:
        raise ValueError('Provide a reply before resolving the ticket.')
    with connect(path) as db:
        db.execute('BEGIN IMMEDIATE')
        old = db.execute('SELECT * FROM tickets WHERE id=?', (ticket_id,)).fetchone()
        if old is None:
            raise ValueError('Ticket not found.')
        if old['status'] == 'Resolved':
            raise ValueError('Conversation has ended.')
        if reply and reply != old['reply']:
            _append(db, ticket_id, 'agent', reply, uuid4().hex)
        db.execute('UPDATE tickets SET status=?, reply=?, updated_at=? WHERE id=?', (status, reply, now(), ticket_id))



def _append(db, ticket_id, sender, text, message_key):
    old = db.execute('SELECT sender,text FROM ticket_messages WHERE ticket_id=? AND message_key=?', (ticket_id, message_key)).fetchone()
    if old:
        if old['sender'] != sender or old['text'] != text:
            raise ValueError('Message key conflict.')
        return False
    count = db.execute('SELECT COUNT(*) FROM ticket_messages WHERE ticket_id=?', (ticket_id,)).fetchone()[0]
    if count >= 500:
        raise ValueError('Demo conversation limit reached. Please end the chat and start a new one.')
    db.execute('INSERT INTO ticket_messages (ticket_id,sender,text,created_at,message_key) VALUES (?,?,?,?,?)',
               (ticket_id, sender, text, now(), message_key))
    return True


def _thread(db, row):
    if row is None:
        return None
    result = dict(row)
    result['messages'] = [dict(m) for m in db.execute(
        'SELECT id,sender,text,created_at FROM ticket_messages WHERE ticket_id=? ORDER BY id', (row['id'],))]
    return result


def customer_thread(owner, request_key, path=DB_PATH):
    with connect(path) as db:
        db.execute('BEGIN')
        return _thread(db, db.execute('SELECT * FROM tickets WHERE owner=? AND request_key=?', (owner, request_key)).fetchone())


def agent_thread(ticket_id, path=DB_PATH):
    with connect(path) as db:
        db.execute('BEGIN')
        return _thread(db, db.execute('SELECT * FROM tickets WHERE id=?', (ticket_id,)).fetchone())


def _text(value, limit):
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
        raise ValueError('Enter a nonempty message of at most %d characters.' % limit)
    return value.strip()


def send_customer_message(owner, request_key, text, message_key, path=DB_PATH):
    text = _text(text, 500)
    if not message_key:
        raise ValueError('Missing message key.')
    with connect(path) as db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('SELECT id,status FROM tickets WHERE owner=? AND request_key=?', (owner, request_key)).fetchone()
        if row is None or row['status'] == 'Resolved':
            raise ValueError('No active human support conversation.')
        if _append(db, row['id'], 'customer', text, message_key):
            db.execute('UPDATE tickets SET updated_at=? WHERE id=?', (now(), row['id']))


def send_agent_message(ticket_id, text, message_key, path=DB_PATH):
    text = _text(text, 2000)
    if not message_key:
        raise ValueError('Missing message key.')
    with connect(path) as db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('SELECT status FROM tickets WHERE id=?', (ticket_id,)).fetchone()
        if row is None or row['status'] == 'Resolved':
            raise ValueError('This conversation has ended or is unavailable.')
        if _append(db, ticket_id, 'agent', text, message_key):
            db.execute("UPDATE tickets SET reply=?, status='In progress', updated_at=? WHERE id=?", (text, now(), ticket_id))


def end_customer_chat(owner, request_key, path=DB_PATH):
    with connect(path) as db:
        db.execute('BEGIN IMMEDIATE')
        cur = db.execute("UPDATE tickets SET status='Resolved',updated_at=? WHERE owner=? AND request_key=?", (now(), owner, request_key))
        if cur.rowcount != 1:
            raise ValueError('Conversation not found.')
