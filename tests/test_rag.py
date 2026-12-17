import json
from pathlib import Path
from rag import Chunk, load_documents, answer_question, retrieval_query

C = Chunk('D1','shipping.txt','Standard delivery costs AED 20.')

def search(q): return [C]

def generate(s,p):
    return json.dumps({'answer':'Standard delivery costs AED 20.', 'needs_human':False,
                       'citations':[{'id':'D1','quote':C.text}]})

def test_grounded_answer():
    result = answer_question('How much is shipping?', search, generate)
    assert not result['needs_human'] and result['sources'][0]['source']=='shipping.txt'

def test_outside_scope():
    def forbidden(*args): raise AssertionError('Should not call tool')
    assert answer_question('Recommend a movie', forbidden, forbidden)['needs_human']

def test_empty_retrieval():
    assert answer_question('Shipping?', lambda q: [], generate)['needs_human']

def test_fabricated_source():
    result = answer_question('Shipping?',search,lambda *a: json.dumps({'answer':'x','needs_human':False,'citations':[{'id':'D99','quote':C.text}]}))
    assert result['needs_human']

def test_fabricated_quote():
    result = answer_question('Shipping?',search,lambda *a: json.dumps({'answer':'x','needs_human':False,'citations':[{'id':'D1','quote':'Shipping costs AED 0.'}]}))
    assert result['needs_human']

def test_invalid_json():
    assert answer_question('Shipping?',search,lambda *a:'oops')['needs_human']

def test_followup():
    assert retrieval_query('What about fees?', 'What is the shipping policy?').startswith('What is the shipping policy?')

def test_load_demo_documents():
    chunks = load_documents(Path(__file__).parent.parent / 'knowledge')
    assert len(chunks)>=4 and len({c.id for c in chunks})==len(chunks)
