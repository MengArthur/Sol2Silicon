"""Build the root-cause sentence table with the same BERTScore setup as the official scorer.

The official text score of a matched defect is the best BERTScore-F1 between our sentence and the
reference sentences of the defect's (hidden) root-cause category. For every candidate sentence i and
every category c we therefore store S[i][c] = max over the training sentences of category c (other than i).
At submission time the sentence with the highest expected score under the predicted category
probabilities is chosen (assemble.choose_reason).
Output: ~/solar/work/reason_table.json
"""
import collections

import numpy as np

from common import CAUSES, LABEL_MOD, TRAIN_ROOT, WORK, category, load_json, save_json


def collect():
    data = {"crack": collections.Counter(), "hotspot": collections.Counter()}
    for mod in ("EO", "IR"):
        for f in sorted((TRAIN_ROOT / mod / "label").glob("*.json")):
            for s in load_json(f)["shapes"]:
                if s["label"] in data and s.get("reason"):
                    data[s["label"]][s["reason"].strip()] += 1
    return data


def build_table(scorer):
    table = {}
    for label, cnt in collect().items():
        cats = CAUSES[LABEL_MOD[label]]
        sents = list(cnt)
        cat_of = [cats.index(category(label, s)) for s in sents]
        n = len(sents)
        _, _, Fm = scorer.score([sents[i] for i in range(n) for _ in range(n)],
                                [sents[j] for _ in range(n) for j in range(n)], batch_size=256)
        Fm = Fm.numpy().reshape(n, n)
        np.fill_diagonal(Fm, -9)                               # do not count a sentence as its own reference
        S = np.zeros((n, len(cats)))
        for c in range(len(cats)):
            cols = [j for j in range(n) if cat_of[j] == c]
            S[:, c] = Fm[:, cols].max(1) if cols else 0.0
        table[label] = {"cats": cats, "sentences": sents, "cat_of": cat_of, "count": [cnt[s] for s in sents],
                        "S": np.round(S, 4).tolist()}
        print(f"\n== {label}: {n} sentences;", {cats[c]: sum(cnt[s] for s, k in zip(sents, cat_of) if k == c)
                                                 for c in range(len(cats))})
        for c, name in enumerate(cats):
            own = [i for i in range(n) if cat_of[i] == c]
            if not own:
                continue
            i = max(own, key=lambda i: S[i, c])
            print(f"   {name:14s} best sentence scores {np.round(S[i], 3).tolist()} on {cats}\n      {sents[i]}")
    return table


def main():
    from bert_score import BERTScorer
    scorer = BERTScorer(model_type="bert-base-chinese", num_layers=8, lang="zh", rescale_with_baseline=True)
    save_json(build_table(scorer), WORK / "reason_table.json")
    print("\nwrote", WORK / "reason_table.json")


if __name__ == "__main__":
    main()
