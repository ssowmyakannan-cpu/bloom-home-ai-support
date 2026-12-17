import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest
from tickets import (create_ticket, customer_thread, agent_thread, agent_queue,
                     send_customer_message, send_agent_message, end_customer_chat)


def test_continuous_chat(tmp_path):
    path = tmp_path/'tickets.db'
    ticket = create_ticket('customer','request','I need help',path=path)
    ident = ticket['id']
    send_customer_message('customer','request','My mug arrived broken','c1',path)
    send_agent_message(ident,'I can help with that.','a1',path)
    send_customer_message('customer','request','Can I get a replacement?','c2',path)
    send_agent_message(ident,'Yes, I can explain the next steps.','a2',path)
    expected = [('customer','I need help'),('customer','My mug arrived broken'),('agent','I can help with that.'),('customer','Can I get a replacement?'),('agent','Yes, I can explain the next steps.')]
    for thread in [customer_thread('customer','request',path),agent_thread(ident,path)]:
        assert [(m['sender'],m['text']) for m in thread['messages']] == expected
        assert thread['status']=='In progress'
    assert len(agent_queue(path)) == 1


def test_message_idempotency(tmp_path):
    path = tmp_path/'tickets.db'
    t = create_ticket('owner','key','Help',path=path)
    for _ in range(2):
        send_customer_message('owner','key','More details','one',path)
        send_agent_message(t['id'],'Reply','two',path)
    assert len(agent_thread(t['id'],path)['messages'])==3
    with pytest.raises(ValueError):
        send_customer_message('owner','key','Different text','one',path)


def test_customer_isolation(tmp_path):
    path = tmp_path/'tickets.db'
    t = create_ticket('owner','key','Help',path=path)
    assert customer_thread('other','key',path) is None
    with pytest.raises(ValueError): send_customer_message('other','key','hello','x',path)
    with pytest.raises(ValueError): end_customer_chat('other','key',path)
    assert agent_thread(t['id'],path)['status']=='Open'


def test_end_chat(tmp_path):
    path = tmp_path/'tickets.db'
    t = create_ticket('owner','key','Help',path=path)
    send_agent_message(t['id'],'Hello','one',path)
    end_customer_chat('owner','key',path)
    assert agent_thread(t['id'],path)['status']=='Resolved'
    with pytest.raises(ValueError): send_agent_message(t['id'],'Late reply','two',path)
    with pytest.raises(ValueError): send_customer_message('owner','key','Late question','three',path)
    assert len(agent_thread(t['id'],path)['messages'])==2


def test_legacy_migration(tmp_path):
    path=tmp_path/'old.db'
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE tickets (id TEXT PRIMARY KEY, owner TEXT NOT NULL, request_key TEXT NOT NULL, question TEXT NOT NULL, context TEXT NOT NULL, status TEXT NOT NULL, reply TEXT NOT NULL DEFAULT \'\', created_at TEXT NOT NULL, updated_at TEXT NOT NULL, UNIQUE(owner,request_key))')
        db.execute('INSERT INTO tickets VALUES (?,?,?,?,?,?,?,?,?)',('legacy','owner','key','Original question','','In progress','Original reply','2026-12-16T00:00:00+00:00','2026-12-16T00:01:00+00:00'))
    for _ in range(2):
        assert [m['text'] for m in agent_thread('legacy',path)['messages']]==['Original question','Original reply']
    send_agent_message('legacy','New reply','new',path)
    assert [m['text'] for m in agent_thread('legacy',path)['messages']]==['Original question','Original reply','New reply']


def test_concurrent_writes(tmp_path):
    path=tmp_path/'tickets.db'
    t=create_ticket('owner','key','Help',path=path)
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures=[pool.submit(send_customer_message,'owner','key',str(i),'c'+str(i),path) for i in range(10)] + [pool.submit(send_agent_message,t['id'],str(i),'a'+str(i),path) for i in range(10)]
        for f in futures: f.result()
    assert len(agent_thread(t['id'],path)['messages'])==21


def test_validation(tmp_path):
    path=tmp_path/'tickets.db'
    t=create_ticket('owner','key','Help',path=path)
    with pytest.raises(ValueError): send_customer_message('owner','key',' ','c1',path)
    with pytest.raises(ValueError): send_agent_message(t['id'],'a'*2001,'a1',path)
    assert len(agent_thread(t['id'],path)['messages'])==1
