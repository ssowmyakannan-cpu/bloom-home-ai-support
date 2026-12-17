"""Additional synthetic paraphrase evaluation; optional live answer/latency review."""
import argparse
import os
from math import ceil
from pathlib import Path
from statistics import mean, median
from time import perf_counter
from rag import load_documents, VectorIndex, answer_question, gemini_generator

ROOT = Path(__file__).resolve().parent
K = 3
CASES = [
    ('What fee applies if my UAE delivery order is worth AED 100?', 'shipping.txt', 'AED 20 standard delivery fee'),
    ('My order has been dispatched; when should I contact support about a missing tracking link?', 'shipping.txt', 'After two business days following dispatch'),
    ('What should I do if my delivered product is damaged?', 'returns.txt', 'Contact support within 48 hours with photographs'),
    ('Will the original delivery charge be refunded if I return something because I changed my mind?', 'returns.txt', 'Original delivery fee is not refunded for change-of-mind returns'),
    ('Does the Linen Cloud cushion cover come with a cushion insert?', 'products.txt', 'Insert sold separately'),
    ('What is the capacity of the Terra mug?', 'products.txt', '350 mL'),
    ('Can I change an order that has not been dispatched yet?', 'support.txt', 'Contact customer support before dispatch'),
    ('Is customer support available on Fridays, and at what hours?', 'support.txt', 'Monday to Friday, 9 AM to 5 PM UAE time'),
]


def score(sources, expected):
    ranked = list(dict.fromkeys(sources))[:K]
    rank = ranked.index(expected) + 1 if expected in ranked else 0
    return int(rank == 1), int(rank > 0), (1 / rank if rank else 0.0)


def latency(name, values):
    if values:
        print(f'{name}: P50 {median(values):.2f} ms; P95 {sorted(values)[ceil(.95*len(values))-1]:.2f} ms (n={len(values)})')


def setting(name):
    value = os.getenv(name, '').strip()
    if not value:
        import streamlit as st
        try:
            value = str(st.secrets.get(name, '')).strip()
        except Exception:
            pass
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true', help='Make up to eight Gemini calls; manual answer review')
    args = parser.parse_args()
    generate = None
    if args.live:
        key, model = setting('GEMINI_API_KEY'), setting('GEMINI_MODEL')
        if not key or not model:
            raise SystemExit('Configure Gemini locally before using --live.')
        generate = gemini_generator(key, model)
    index = VectorIndex(load_documents(ROOT / 'knowledge'))
    index.search(CASES[0][0], k=K)  # warm-up, not measured
    scores, retrieval_times, answer_times = [], [], []
    handoffs = 0
    for q, expected, fact in CASES:
        start = perf_counter()
        chunks = index.search(q, k=K)
        retrieval_times.append((perf_counter()-start)*1000)
        sources = [c.source for c in chunks]
        metrics = score(sources, expected)
        scores.append(metrics)
        print(f'\n{"HIT" if metrics[1] else "MISS"}: {q}\n  Expected: {expected}; retrieved: {", ".join(sources) or "none"}')
        if generate:
            start = perf_counter()
            result = answer_question(q, index.search, generate)
            answer_times.append((perf_counter()-start)*1000)
            handoffs += bool(result['needs_human'])
            print('  Expected fact:', fact)
            print('  Answer:', result['answer'])
            print('  Cited sources:', ', '.join(s['source'] for s in result['sources']) or 'none')
            print('  Human review required:', result['needs_human'])
    top1, recall, mrr = map(mean, zip(*scores))
    print(f'\nAdditional paraphrase set: {len(CASES)} questions; Top-1 {top1:.2%}; Recall@3 {recall:.2%}; MRR@3 {mrr:.4f}')
    latency('Warm retrieval', retrieval_times)
    if generate:
        latency('Warm answer pipeline (includes handoffs, excludes UI)', answer_times)
        print(f'Handoffs: {handoffs}/{len(CASES)}. Check answer content against expected facts manually; no automatic semantic accuracy score.')
    else:
        print('No Gemini calls; answer correctness and generation latency not measured.')
    print('Small synthetic paraphrase set on the same documents, not a representative production benchmark.')


if __name__ == '__main__':
    main()
