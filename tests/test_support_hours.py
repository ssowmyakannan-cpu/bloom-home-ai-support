import json
from pathlib import Path
from rag import Chunk, answer_question, load_documents

QUESTION = 'Is customer support available on Fridays, and at what hours?'
SCHEDULE = 'The customer support team operates Monday to Friday, 9 AM to 5 PM UAE time.'

def no_llm(*args):
    raise AssertionError('Extractive FAQ should not call the model')

def refusal(*args):
    return json.dumps({'answer': '', 'citations': [], 'needs_human': True})

def test_friday_hours_regression():
    chunks = load_documents(Path(__file__).resolve().parents[1] / 'knowledge')
    result = answer_question(QUESTION, lambda q: chunks, no_llm)
    assert result['answer'] == SCHEDULE
    assert result['sources'] == [{'source': 'support.txt', 'quote': SCHEDULE}]
    assert result['mode'] == 'extractive' and not result['needs_human']

def test_updated_schedule_comes_from_evidence():
    text = 'The customer support team operates Tuesday to Saturday, 10 AM to 6 PM UAE time.'
    result = answer_question('What are your customer support opening hours?',
                             lambda q: [Chunk('D1', 'support.txt', text)], no_llm)
    assert result['answer'] == text and not result['needs_human']

def test_missing_schedule_still_escalates():
    result = answer_question(QUESTION, lambda q: [Chunk('D1', 'support.txt', 'Contact support.')], refusal)
    assert result['needs_human']

def test_conflicting_schedule_not_extracted():
    chunks = [Chunk('D1', 'support.txt', SCHEDULE), Chunk('D2', 'support.txt', SCHEDULE.replace('9 AM', '10 AM'))]
    assert answer_question(QUESTION, lambda q: chunks, refusal)['needs_human']

def test_holiday_and_multiple_intents_not_extracted():
    chunks = [Chunk('D1', 'support.txt', SCHEDULE)]
    for q in ('Is customer support available on Fridays during Eid?',
              'Is customer support available on Fridays, and can you refund my order?'):
        assert answer_question(q, lambda _: chunks, refusal)['needs_human']

def test_wrong_source_not_extracted():
    assert answer_question(QUESTION, lambda q: [Chunk('D1', 'products.txt', SCHEDULE)], refusal)['needs_human']
