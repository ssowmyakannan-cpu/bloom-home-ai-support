"""Evaluate the Bloom & Home demo's actual vector retrieval. No Gemini calls."""
from pathlib import Path
from statistics import median, mean
from time import perf_counter
from math import ceil
from rag import load_documents, VectorIndex

ROOT = Path(__file__).resolve().parent
K = 3
# Mirrors the current filter in rag.py. This is diagnostic only.
DISTANCE_THRESHOLD = 0.65
# Source-level labels derived from the original fictional store policies.
GOLDEN = [
    ('How long does standard delivery within the UAE take?', 'shipping.txt'),
    ('What is the minimum order value for free delivery?', 'shipping.txt'),
    ('Do you deliver internationally?', 'shipping.txt'),
    ('How many days do I have to return an unused item?', 'returns.txt'),
    ('Can I return a personalised item if I change my mind?', 'returns.txt'),
    ('How long does an approved refund take after inspection?', 'returns.txt'),
    ('What is the size of the Linen Cloud cushion cover?', 'products.txt'),
    ('Is the Terra ceramic mug microwave safe?', 'products.txt'),
    ('How should I wash the Oakwood serving board?', 'products.txt'),
    ('What are the customer support opening hours?', 'support.txt'),
    ('Can I cancel my order before dispatch?', 'support.txt'),
    ('Who handles payment disputes?', 'support.txt'),
]


def score_sources(sources, expected):
    # One labelled relevant source per question. Use ranked unique sources.
    ranked = list(dict.fromkeys(sources))[:K]
    rank = ranked.index(expected) + 1 if expected in ranked else 0
    return (int(rank == 1), int(rank > 0), int(rank > 0) / K,
            1 / rank if rank else 0.0)


def diagnose_miss(index, question, expected):
    # Separate raw query: include candidates normally filtered out by search().
    # Run after all benchmark queries so diagnostic calls are not timed.
    raw = index.collection.query(
        query_texts=[question],
        n_results=index.collection.count(),
        include=['metadatas', 'distances'],
    )
    candidates = list(zip(raw['metadatas'][0], raw['distances'][0]))
    print(f'\nQuestion: {question}')
    print(f'Expected: {expected}')
    expected_rows = []
    for rank, (metadata, distance) in enumerate(candidates, 1):
        source = metadata['source']
        distance = float(distance)
        similarity = 1.0 - distance
        reasons = []
        if rank > K:
            reasons.append('outside top 3')
        if distance > DISTANCE_THRESHOLD:
            reasons.append('above distance cutoff')
        status = ', '.join(reasons) or 'accepted'
        marker = ' [EXPECTED]' if source == expected else ''
        print(f'  {rank}. {source}{marker}: distance={distance:.4f}, '
              f'cosine similarity={similarity:.4f} | {status}')
        if source == expected:
            expected_rows.append((rank, distance))
    if not expected_rows:
        print('Diagnosis: expected source absent from raw results.')
    elif any(rank <= K and distance <= DISTANCE_THRESHOLD
             for rank, distance in expected_rows):
        print('Diagnosis: raw query includes an eligible expected source; '
              'check search implementation or ranking ties.')
    elif any(rank <= K for rank, _ in expected_rows):
        print('Diagnosis: expected source is in top 3 but rejected by distance cutoff.')
    elif any(distance <= DISTANCE_THRESHOLD for _, distance in expected_rows):
        print('Diagnosis: expected source meets cutoff but ranks outside top 3.')
    else:
        print('Diagnosis: expected source ranks outside top 3 and exceeds cutoff.')


def main():
    chunks = load_documents(ROOT / 'knowledge')
    available = {c.source for c in chunks}
    missing = {source for _, source in GOLDEN} - available
    if missing:
        raise SystemExit('Expected demo documents missing: ' + ', '.join(sorted(missing)))
    print('Building vector index (first run may download the embedding model)...', flush=True)
    start = perf_counter()
    index = VectorIndex(chunks)
    print(f'Index initialization: {perf_counter() - start:.2f} s; {len(chunks)} chunks')
    # Warm-up excluded from measured queries.
    index.search(GOLDEN[0][0], k=K)
    scores, times, misses = [], [], []
    for question, expected in GOLDEN:
        start = perf_counter()
        result = index.search(question, k=K)
        elapsed = (perf_counter() - start) * 1000
        sources = [item.source for item in result]
        metrics = score_sources(sources, expected)
        scores.append(metrics)
        times.append(elapsed)
        if not metrics[1]:
            misses.append((question, expected))
        print(f"{'HIT' if metrics[1] else 'MISS'} | {elapsed:.1f} ms | {question}")
        print(f"  Expected: {expected}; retrieved: {', '.join(sources) or '(none)'}")
    top1, recall, precision, mrr = map(mean, zip(*scores))
    print('\n--- Retrieval evaluation ---')
    print(f'Questions: {len(GOLDEN)}')
    print(f'Top-1 accuracy: {top1:.2%}')
    print(f'Recall@{K}: {recall:.2%}')
    print(f'Precision@{K} (fixed denominator): {precision:.2%}')
    print(f'MRR@{K}: {mrr:.4f}')
    print(f'P50 warm retrieval latency: {median(times):.2f} ms')
    print(f'P95 warm retrieval latency (nearest rank): {sorted(times)[ceil(.95*len(times))-1]:.2f} ms')
    print('Source-level synthetic labels; one relevant source per question. Other sources may also be useful.')
    print('With these labels, maximum Precision@3 is 33.33%.')
    print('No Gemini calls. This does not measure generated answer correctness or end-to-end chat latency.')
    print(f'\n--- Miss diagnostics ({len(misses)} of {len(GOLDEN)}) ---')
    print('Cosine distance: lower is better; similarity: higher is better.')
    print(f'Current search settings: k={K}, maximum distance={DISTANCE_THRESHOLD}')
    for question, expected in misses:
        diagnose_miss(index, question, expected)
    if not misses:
        print('All expected sources were retrieved.')


if __name__ == '__main__':
    main()
