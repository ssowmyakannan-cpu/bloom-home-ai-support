import pytest
from support_logic import quick_reply
from tickets import create_ticket, customer_ticket, agent_queue, update_ticket

@pytest.mark.parametrize('q', ['hi','Hello!','good morning','Thanks','Bye'])
def test_greetings(q):
    assert quick_reply(q)['needs_human'] is False

@pytest.mark.parametrize('q', ['human','I need a human agent','How can I contact customer support?'])
def test_human(q):
    assert quick_reply(q)['needs_human'] is True

def test_normal_question():
    assert quick_reply('How long does delivery take?') is None

def test_ticket_flow(tmp_path):
    path = tmp_path / 'tickets.db'
    t = create_ticket('owner1','req1','My item is damaged',path=path)
    assert t['status']=='Open'
    assert create_ticket('owner1','req1','My item is damaged',path=path)['id']==t['id']
    assert len(agent_queue(path)) == 1
    assert customer_ticket('owner2','req1',path) is None
    update_ticket(t['id'],'In progress','We are reviewing this.',path)
    assert customer_ticket('owner1','req1',path)['reply']=='We are reviewing this.'
    update_ticket(t['id'],'Resolved','Demo resolution.',path)
    assert customer_ticket('owner1','req1',path)['status']=='Resolved'

def test_invalid_updates(tmp_path):
    path = tmp_path/'tickets.db'
    t = create_ticket('owner','key','Question',path=path)
    with pytest.raises(ValueError): update_ticket(t['id'],'Resolved','',path)
    with pytest.raises(ValueError): update_ticket(t['id'],'Invalid','x',path)

def test_session_cap(tmp_path):
    path = tmp_path/'tickets.db'
    for i in range(10): create_ticket('owner',str(i),'Question',path=path)
    with pytest.raises(ValueError): create_ticket('owner','11','Question',path=path)
