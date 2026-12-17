from rag import topic_passages, load_documents
from pathlib import Path


def test_topics_preserved():
    passages = list(topic_passages('Heading\n\nFirst topic.\n\nSecond topic.'))
    assert passages == ['Heading First topic.', 'Second topic.']


def test_long_paragraph_overlap():
    words = [str(i) for i in range(25)]
    passages = [p.split() for p in topic_passages(' '.join(words), 10, 2)]
    assert all(len(p) <= 10 for p in passages)
    assert passages[0][-2:] == passages[1][:2]
    assert passages[-1][-1] == '24'
    assert set(w for p in passages for w in p) == set(words)


def test_demo_cancellation_and_dispute_topics():
    chunks = load_documents(Path(__file__).parent.parent / 'knowledge')
    support = [c.text for c in chunks if c.source == 'support.txt']
    assert any('cancelled before dispatch' in t and 'payment disputes' not in t for t in support)
    assert any('payment disputes' in t and 'cancelled before dispatch' not in t for t in support)
