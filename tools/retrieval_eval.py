import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agent.components.retriever import Retriever


EVAL_CASES = [
    {
        "query": "Из полученного списка email получи последний",
        "relevant_name_substrings": ["last_email.lua"],
    },
    {
        "query": "Конвертируй recallTime в unix-формат",
        "relevant_name_substrings": ["iso_to_unix.lua"],
    },
    {
        "query": "Добавь счетчик попыток",
        "relevant_name_substrings": ["try_counter.lua"],
    },
]


def dcg_at_k(relevances: list[int], k: int) -> float:
    total = 0.0
    for idx, rel in enumerate(relevances[:k], start=1):
        total += (2**rel - 1) / math.log2(idx + 1)
    return total


def ndcg_at_k(relevances: list[int], k: int) -> float:
    actual = dcg_at_k(relevances, k)
    ideal = dcg_at_k(sorted(relevances, reverse=True), k)
    if ideal == 0:
        return 0.0
    return actual / ideal


def mrr_at_k(ranked_names: list[str], relevant_substrings: list[str], k: int) -> float:
    normalized = [name.lower() for name in ranked_names[:k]]
    rel = [s.lower() for s in relevant_substrings]
    for idx, name in enumerate(normalized, start=1):
        if any(substr in name for substr in rel):
            return 1.0 / idx
    return 0.0


def run_eval(k: int = 5) -> None:
    retriever = Retriever()

    ndcg_scores: list[float] = []
    mrr_scores: list[float] = []

    print("Retrieval evaluation")
    print("=" * 80)

    for case in EVAL_CASES:
        query = case["query"]
        relevant_substrings = case["relevant_name_substrings"]
        ranked = retriever.top_k_with_scores(query, k=k)
        ranked_names = [item.get("name", "") for item in ranked]

        relevances = []
        for name in ranked_names:
            is_rel = any(substr.lower() in name.lower() for substr in relevant_substrings)
            relevances.append(1 if is_rel else 0)

        ndcg = ndcg_at_k(relevances, k)
        mrr = mrr_at_k(ranked_names, relevant_substrings, k)
        ndcg_scores.append(ndcg)
        mrr_scores.append(mrr)

        print(f"Query: {query}")
        print(f"Top-{k}: {ranked_names}")
        print(f"NDCG@{k}: {ndcg:.4f} | MRR@{k}: {mrr:.4f}")
        print("-" * 80)

    mean_ndcg = sum(ndcg_scores) / len(ndcg_scores) if ndcg_scores else 0.0
    mean_mrr = sum(mrr_scores) / len(mrr_scores) if mrr_scores else 0.0

    print(f"Mean NDCG@{k}: {mean_ndcg:.4f}")
    print(f"Mean MRR@{k}: {mean_mrr:.4f}")


if __name__ == "__main__":
    run_eval(k=5)
