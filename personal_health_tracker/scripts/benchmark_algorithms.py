"""Compare the current symptom model with NB alternatives on one fixed hold-out.

Expected input: the original 377-symptom binary matrix (diseases + 377 symptom columns).
This script does not alter the source dataset or write a replacement model.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from sklearn.metrics import f1_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder


def score_metrics(scores, truth):
    scores = np.asarray(scores)
    top = np.argpartition(scores, -5, axis=1)[:, -5:]
    top = top[np.arange(len(top))[:, None],
              np.argsort(scores[np.arange(len(scores))[:, None], top], axis=1)[:, ::-1]]
    pred = top[:, 0]
    return {
        "top1_accuracy": round(float(np.mean(pred == truth)), 4),
        "top3_accuracy": round(float(np.mean([y in row for y, row in zip(truth, top[:, :3])])), 4),
        "top5_accuracy": round(float(np.mean([y in row for y, row in zip(truth, top)])), 4),
        "macro_f1": round(float(f1_score(truth, pred, average="macro", zero_division=0)), 4),
    }


def run(data_path, sample_size=0, seed=42):
    data = pd.read_csv(data_path)
    if data.shape[1] != 378 or data.columns[0] != "diseases":
        raise ValueError("Cần data_en.csv có cột diseases và đúng 377 cột triệu chứng.")
    X = data.iloc[:, 1:].to_numpy(dtype=np.uint8)
    y = data.iloc[:, 0].astype(str).to_numpy()
    counts = pd.Series(y).value_counts()
    common = np.flatnonzero(np.isin(y, counts[counts >= 2].index))
    rare = np.flatnonzero(~np.isin(y, counts[counts >= 2].index))
    train_common, test_idx = train_test_split(
        common, test_size=0.2, random_state=seed, stratify=y[common]
    )
    train_idx = np.concatenate([train_common, rare])
    encoder = LabelEncoder().fit(y[train_idx])
    y_train = encoder.transform(y[train_idx])
    y_test_all = encoder.transform(y[test_idx])
    X_train = csr_matrix(X[train_idx], dtype=np.float32)
    X_test = csr_matrix(X[test_idx], dtype=np.float32)

    rng = np.random.default_rng(seed)
    if sample_size and sample_size > 0:
        n = min(sample_size, len(test_idx))
        sample_idx = np.sort(rng.choice(len(test_idx), size=n, replace=False))
        X_eval = X_test[sample_idx]
        y_eval = y_test_all[sample_idx]
    else:
        n = len(test_idx)
        X_eval = X_test
        y_eval = y_test_all

    class_count = len(encoder.classes_)
    feature_count = X.shape[1]
    one_hot = csr_matrix(
        (np.ones(len(y_train), dtype=np.float32), (y_train, np.arange(len(y_train)))),
        shape=(class_count, len(y_train))
    )
    feature_by_class = (one_hot @ X_train).toarray()
    row_count = np.bincount(y_train, minlength=class_count).astype(np.float32)
    alpha = 0.5

    results = {
        "dataset_rows": int(len(data)),
        "symptom_features": int(feature_count),
        "disease_classes": int(class_count),
        "train_rows": int(len(train_idx)),
        "holdout_rows": int(len(test_idx)),
        "evaluated_holdout_sample": int(n),
        "seed": int(seed),
    }

    # Baseline used by bot.py: positive symptoms only, no class prior.
    p_base = (feature_by_class + alpha) / (row_count[:, None] + 1.0)
    scores = X_eval @ np.log(np.clip(p_base, 1e-12, 1)).T
    results["baseline_current_positive_only"] = score_metrics(scores, y_eval)
    del scores, p_base

    # Alternative 1: Bernoulli NB also models absent symptoms.
    p_bern = (feature_by_class + alpha) / (row_count[:, None] + 2 * alpha)
    log_p = np.log(np.clip(p_bern, 1e-12, 1))
    log_not_p = np.log(np.clip(1 - p_bern, 1e-12, 1))
    scores = (X_eval @ (log_p - log_not_p).T) + log_not_p.sum(axis=1)[None, :]
    results["bernoulli_naive_bayes"] = score_metrics(scores, y_eval)
    del scores, p_bern, log_p, log_not_p

    # Alternative 2: Multinomial NB with class prior and normalized feature counts.
    p_multi = (feature_by_class + alpha) / (
        feature_by_class.sum(axis=1, keepdims=True) + alpha * feature_count
    )
    scores = (X_eval @ np.log(np.clip(p_multi, 1e-12, 1)).T) + np.log(
        row_count / row_count.sum()
    )[None, :]
    results["multinomial_naive_bayes"] = score_metrics(scores, y_eval)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True, help="Đường dẫn đến data_en.csv gốc")
    parser.add_argument("--sample-size", type=int, default=0, help="0 = dùng toàn bộ hold-out; số dương = lấy mẫu nhanh")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", default="")
    args = parser.parse_args()
    result = run(args.data, args.sample_size, args.seed)
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    print(rendered)
    if args.output:
        Path(args.output).write_text(rendered + "\n", encoding="utf-8")
