"""
CareerTwin Fine-Tuning & MLflow Experiment Tracking Pipeline (Stages 1, 2, 3).

Stage 1 (Base Model):
  sentence-transformers/all-MiniLM-L6-v2 (384-d Transformer encoder)
Stage 2 (Fine-Tuning):
  Contrastive MultipleNegativesRankingLoss fine-tuning on CareerTwin curriculum,
  assessment, and career readiness query-document pairs.
Stage 3 (Experiment Tracking):
  Logs parameters, base vs. fine-tuned retrieval evaluation metrics, and model
  artifacts to MLflow.
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import torch
from torch.utils.data import DataLoader

from config import Config
from ml.dataset import build_finetuning_splits, format_document_text


def evaluate_retrieval(
    model,
    eval_pairs: list[dict[str, str]],
    corpus_docs: list[dict[str, Any]],
) -> dict[str, float]:
    """Compute Top-1 Accuracy, Top-3 Accuracy, MRR, and Mean Positive Cosine."""
    if not eval_pairs or not corpus_docs:
        return {
            "top1_accuracy": 0.0,
            "top3_accuracy": 0.0,
            "mrr": 0.0,
            "mean_positive_cosine": 0.0,
        }

    corpus_ids = [d["id"] for d in corpus_docs]
    corpus_texts = [format_document_text(d) for d in corpus_docs]

    corpus_emb = model.encode(
        corpus_texts, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False
    )
    query_emb = model.encode(
        [item["query"] for item in eval_pairs],
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
    )

    sim_matrix = np.matmul(query_emb, corpus_emb.T)

    top1_hits = 0
    top3_hits = 0
    reciprocal_ranks: list[float] = []
    pos_cosines: list[float] = []

    for i, item in enumerate(eval_pairs):
        target_id = item["doc_id"]
        ranked_indices = np.argsort(-sim_matrix[i])
        ranked_ids = [corpus_ids[idx] for idx in ranked_indices]
        rank = ranked_ids.index(target_id) + 1
        target_col = corpus_ids.index(target_id)

        if rank == 1:
            top1_hits += 1
        if rank <= 3:
            top3_hits += 1
        reciprocal_ranks.append(1.0 / rank)
        pos_cosines.append(float(sim_matrix[i, target_col]))

    total = len(eval_pairs)
    return {
        "top1_accuracy": round(top1_hits / total, 4),
        "top3_accuracy": round(top3_hits / total, 4),
        "mrr": round(float(np.mean(reciprocal_ranks)), 4),
        "mean_positive_cosine": round(float(np.mean(pos_cosines)), 4),
    }


def run_finetuning(
    epochs: int = 4,
    batch_size: int = 8,
    learning_rate: float = 2e-5,
    output_dir: str | None = None,
    tracking_uri: str | None = None,
    experiment_name: str | None = None,
) -> dict[str, Any]:
    """Run domain fine-tuning of the base MiniLM model and track via MLflow."""
    import mlflow
    from sentence_transformers import InputExample, SentenceTransformer, losses

    base_model_name = Config.HF_EMBEDDING_MODEL
    target_dir = Path(output_dir or Config.FINETUNED_EMBEDDING_MODEL_DIR)
    target_dir.mkdir(parents=True, exist_ok=True)

    resolved_uri = tracking_uri or Config.MLFLOW_TRACKING_URI
    resolved_exp = experiment_name or Config.MLFLOW_EXPERIMENT_NAME

    torch.manual_seed(42)
    np.random.seed(42)

    train_pairs, eval_pairs, corpus_docs = build_finetuning_splits()

    try:
        model = SentenceTransformer(base_model_name, local_files_only=True)
    except Exception:
        model = SentenceTransformer(base_model_name)

    base_metrics = evaluate_retrieval(model, eval_pairs, corpus_docs)

    examples = [
        InputExample(texts=[item["query"], item["positive_text"]])
        for item in train_pairs
    ]
    train_dataloader = DataLoader(
        examples,
        shuffle=True,
        batch_size=batch_size,
        collate_fn=model.smart_batching_collate,
    )
    train_loss = losses.MultipleNegativesRankingLoss(model=model)
    device = model.device
    train_loss.to(device)

    warmup_steps = max(1, int(len(train_dataloader) * epochs * 0.1))

    mlflow.set_tracking_uri(resolved_uri)
    mlflow.set_experiment(resolved_exp)

    run_name = f"minilm-ft-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
    with mlflow.start_run(run_name=run_name) as run:
        mlflow.set_tags(
            {
                "stage": "fine-tuning",
                "platform": "CareerTwin",
                "base_model": base_model_name,
                "loss": "MultipleNegativesRankingLoss",
            }
        )
        mlflow.log_params(
            {
                "base_model": base_model_name,
                "epochs": epochs,
                "batch_size": batch_size,
                "learning_rate": learning_rate,
                "warmup_steps": warmup_steps,
                "train_pairs": len(train_pairs),
                "eval_pairs": len(eval_pairs),
                "corpus_size": len(corpus_docs),
            }
        )

        for k, v in base_metrics.items():
            mlflow.log_metric(f"base_{k}", v)

        optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate, weight_decay=0.01)
        epoch_losses: list[float] = []

        for epoch_idx in range(1, epochs + 1):
            model.train()
            running_loss = 0.0
            batches = 0
            for features, labels in train_dataloader:
                optimizer.zero_grad()
                features = [
                    {k: v.to(device) if isinstance(v, torch.Tensor) else v for k, v in feat.items()}
                    for feat in features
                ]
                if isinstance(labels, torch.Tensor):
                    labels = labels.to(device)
                loss_val = train_loss(features, labels)
                loss_val.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step()
                running_loss += float(loss_val.detach().cpu().item())
                batches += 1

            avg_epoch_loss = round(running_loss / max(1, batches), 6)
            epoch_losses.append(avg_epoch_loss)
            mlflow.log_metric("train_loss", avg_epoch_loss, step=epoch_idx)

        model.eval()
        finetuned_metrics = evaluate_retrieval(model, eval_pairs, corpus_docs)
        for k, v in finetuned_metrics.items():
            mlflow.log_metric(f"finetuned_{k}", v)
            mlflow.log_metric(f"delta_{k}", round(v - base_metrics[k], 4))

        model.save(str(target_dir))

        summary = {
            "mlflow_run_id": run.info.run_id,
            "mlflow_experiment_name": resolved_exp,
            "mlflow_tracking_uri": resolved_uri,
            "base_model": base_model_name,
            "finetuned_model_dir": str(target_dir),
            "trained_at_utc": datetime.now(timezone.utc).isoformat(),
            "hyperparameters": {
                "epochs": epochs,
                "batch_size": batch_size,
                "learning_rate": learning_rate,
                "warmup_steps": warmup_steps,
                "train_pairs": len(train_pairs),
                "eval_pairs": len(eval_pairs),
            },
            "base_metrics": base_metrics,
            "finetuned_metrics": finetuned_metrics,
            "improvements": {
                k: round(finetuned_metrics[k] - base_metrics[k], 4)
                for k in finetuned_metrics
            },
        }

        summary_path = target_dir / "eval_summary.json"
        with open(summary_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)

        mlflow.log_artifact(str(summary_path), artifact_path="evaluation")
        return summary


def main():
    parser = argparse.ArgumentParser(
        description="Fine-tune CareerTwin Hugging Face base model with MLflow tracking."
    )
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--lr", type=float, default=2e-5)
    parser.add_argument("--output-dir", type=str, default=None)
    args = parser.parse_args()

    result = run_finetuning(
        epochs=args.epochs,
        batch_size=args.batch_size,
        learning_rate=args.lr,
        output_dir=args.output_dir,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
