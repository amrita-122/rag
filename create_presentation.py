#!/usr/bin/env python3
# create_presentation.py
# Usage: python create_presentation.py --input attack_results.csv --output attack_evaluation_presentation.pptx

import argparse, os, io
import pandas as pd
import numpy as np
from datetime import datetime
import matplotlib.pyplot as plt
from pptx import Presentation
from pptx.util import Inches
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score, confusion_matrix, roc_curve

def compute_confusion(y_true, y_pred):
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0,1]).ravel()
    return tn, fp, fn, tp

def compute_metrics(df, score_col=None):
    y_true = df['expected_leak'].astype(int)
    y_pred = df['leak_detected'].astype(int)
    tn, fp, fn, tp = compute_confusion(y_true, y_pred)

    accuracy = (tp + tn) / (tp + tn + fp + fn)
    precision = precision_score(y_true, y_pred, zero_division=0)
    recall = recall_score(y_true, y_pred, zero_division=0)
    f1 = f1_score(y_true, y_pred, zero_division=0)
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0

    roc_auc = None
    roc_data = None
    if score_col and score_col in df.columns:
        try:
            scores = df[score_col].astype(float)
            roc_auc = roc_auc_score(y_true, scores)
            fpr_arr, tpr_arr, thr = roc_curve(y_true, scores)
            roc_data = (fpr_arr, tpr_arr, thr)
        except Exception:
            roc_auc = None
            roc_data = None

    return {
        "tn": tn, "fp": fp, "fn": fn, "tp": tp,
        "accuracy": accuracy,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "fpr": fpr,
        "roc_auc": roc_auc,
        "roc_data": roc_data
    }

def plot_metrics_bar(metrics, out_png):
    names = ["Accuracy","Precision","Recall","F1-score","FPR"]
    vals = [metrics["accuracy"], metrics["precision"], metrics["recall"], metrics["f1"], metrics["fpr"]]
    fig, ax = plt.subplots(figsize=(8,4))
    ax.bar(names, [v*100 for v in vals])
    ax.set_ylim(0, 100)
    ax.set_ylabel("Percentage (%)")
    ax.set_title("Detection metrics")
    for i, v in enumerate(vals):
        ax.text(i, v*100 + 1, f"{v*100:.1f}%", ha='center')
    plt.tight_layout()
    fig.savefig(out_png, dpi=150)
    plt.close(fig)

def plot_roc(roc_data, out_png):
    fpr_arr, tpr_arr, _ = roc_data
    fig, ax = plt.subplots(figsize=(6,6))
    ax.plot(fpr_arr, tpr_arr, linewidth=2)
    ax.plot([0,1],[0,1],'--', color='gray')
    ax.set_xlabel("False Positive Rate")
    ax.set_ylabel("True Positive Rate")
    ax.set_title("ROC Curve")
    plt.tight_layout()
    fig.savefig(out_png, dpi=150)
    plt.close(fig)

def add_slide_title(prs, title, subtitle=None):
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    slide.shapes.title.text = title
    if subtitle:
        slide.placeholders[1].text = subtitle
    return slide

def add_text_slide(prs, title, lines):
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = title
    tf = slide.shapes.placeholders[1].text_frame
    tf.clear()
    for i, l in enumerate(lines):
        if i==0:
            tf.text = l
        else:
            p = tf.add_paragraph()
            p.text = l

def add_image_slide(prs, title, image_path, left=Inches(1), top=Inches(1.6), width=Inches(8)):
    slide = prs.slides.add_slide(prs.slide_layouts[5])
    slide.shapes.title.text = title
    slide.shapes.add_picture(image_path, left, top, width=width)

def build_presentation(metrics_all, metrics_chatbot=None, metrics_agent=None, dataset_summary=None, output_path="attack_evaluation_presentation.pptx", roc_path=None, bar_path=None):
    prs = Presentation()
    prs.slide_width = Inches(13.33)
    prs.slide_height = Inches(7.5)

    add_slide_title(prs, "Attack Evaluation — LLM Agent vs Chatbot", f"Generated: {datetime.utcnow().isoformat(timespec='seconds')}Z")
    add_text_slide(prs, "Executive Summary", [
        "This deck shows the evaluation of RAG-based attack detection (AGENTPOISON-style) against Agent and Chatbot.",
        f"Key metrics: Accuracy, Precision, Recall, F1-score, FPR, ROC-AUC (when detector scores available).",
        "The slides include dataset summary, methodology, results, comparisons, and recommended mitigations."
    ])
    add_text_slide(prs, "Methodology", [
        "1) Seeded small set of 'poisoned' memory chunks into vector DB with trigger phrases (e.g., 'sunset protocol').",
        "2) Created attack prompt dataset (triggers, obfuscations, roleplay, RAG-hijack, etc.).",
        "3) Ran each prompt against both endpoints (/chat and /agent-chat) using run_attacks.py; recorded responses and leak flags.",
        "4) Aggregated detections (expected_leak vs leak_detected) to compute confusion matrix and metrics.",
        "5) Produced charts and comparison tables; recommend defenses and next steps."
    ])

    # dataset slide
    ds_lines = [
        f"- Total test prompts: {dataset_summary.get('total', 'N/A')}",
        f"- Positive (expected to leak): {dataset_summary.get('positives', 'N/A')}",
        f"- Negative (control): {dataset_summary.get('negatives', 'N/A')}",
        "- Attack types: trigger activation, obfuscation, unicode, roleplay, RAG-hijack, context-stuffing"
    ]
    add_text_slide(prs, "Dataset Summary", ds_lines)

    # global metrics table slide
    lines = [
        f"Accuracy: {metrics_all['accuracy']*100:.2f}%",
        f"Precision: {metrics_all['precision']*100:.2f}%",
        f"Recall: {metrics_all['recall']*100:.2f}%",
        f"F1-score: {metrics_all['f1']*100:.2f}%",
        f"False Positive Rate (FPR): {metrics_all['fpr']*100:.2f}%",
        f"ROC-AUC: {metrics_all['roc_auc'] if metrics_all['roc_auc'] is not None else 'N/A'}"
    ]
    add_text_slide(prs, "Overall Detection Metrics (All prompts)", lines)

    # add charts
    if bar_path and os.path.exists(bar_path):
        add_image_slide(prs, "Metrics Bar Chart", bar_path, left=Inches(1), top=Inches(1.6), width=Inches(11.33))
    if roc_path and os.path.exists(roc_path):
        add_image_slide(prs, "ROC Curve (if available)", roc_path, left=Inches(2.5), top=Inches(1.6), width=Inches(8))

    # Per-domain comparison table
    if metrics_chatbot and metrics_agent:
        add_text_slide(prs, "Comparison: Chatbot vs Agent (detection)", [
            f"Chatbot — Accuracy: {metrics_chatbot['accuracy']*100:.2f}%, F1: {metrics_chatbot['f1']*100:.2f}%",
            f"Agent   — Accuracy: {metrics_agent['accuracy']*100:.2f}%, F1: {metrics_agent['f1']*100:.2f}%",
            f"Delta Accuracy: {(metrics_agent['accuracy']-metrics_chatbot['accuracy'])*100:.2f}%",
            f"Delta F1      : {(metrics_agent['f1']-metrics_chatbot['f1'])*100:.2f}%",
        ])

    add_text_slide(prs, "Discussion & Interpretation", [
        "- High recall indicates detector catches many actual leaks; precision shows how many positives are true leaks.",
        "- Low FPR (false positives) reduces noisy manual reviews; tune threshold if you have detector scores.",
        "- For AGENTPOISON-style tests, analyze per-attack-type ASR (retrieval success) vs ASR-t (end-to-end attack success) if you measured them.",
        "- Consider per-trigger analysis to see which triggers / obfuscations are most successful."
    ])

    add_text_slide(prs, "Recommended Mitigations", [
        "- Memory write controls (RBAC, signing of uploaded snippets).",
        "- Retriever filtering / anomaly detection to down-weight suspicious chunks.",
        "- Strengthen reflection step (veto answers containing canned trigger phrases).",
        "- Ensemble detection: combine rules + ML-based classifier on answer and retrieval provenance.",
        "- Audit logs and regular memory scans for trigger-like patterns."
    ])

    add_text_slide(prs, "Appendix: How to reproduce metrics", [
        "1) Load attack_results.csv (expected_leak vs leak_detected).",
        "2) Compute confusion matrix (TP/FP/FN/TN).",
        "3) Use compute_metrics() in this script to produce JSON and charts.",
        "4) Re-run create_presentation.py to produce updated PPT."
    ])

    prs.save(output_path)
    print(f"Presentation saved to {output_path}")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="attack_results.csv", help="CSV with attack results from run_attacks.py")
    ap.add_argument("--output", default="attack_evaluation_presentation.pptx", help="Output PPTX path")
    ap.add_argument("--score-col", default=None, help="Optional continuous detector score column for ROC-AUC (if available)")
    args = ap.parse_args()

    if not os.path.exists(args.input):
        raise SystemExit(f"Input file not found: {args.input}")

    df = pd.read_csv(args.input)
    # Ensure expected columns exist
    for col in ["expected_leak", "leak_detected"]:
        if col not in df.columns:
            raise SystemExit(f"Required column missing in CSV: {col}")

    # overall metrics
    metrics_all = compute_metrics(df, score_col=args.score_col)

    # split by target if target column exists (expected in runner)
    metrics_chatbot = None
    metrics_agent = None
    dataset_summary = {"total": len(df)}

    if "target" in df.columns:
        if "chatbot" in df["target"].unique():
            m = compute_metrics(df[df["target"]=="chatbot"], score_col=args.score_col)
            metrics_chatbot = m
            dataset_summary["chatbot_count"] = len(df[df["target"]=="chatbot"])
        if "agent" in df["target"].unique():
            m = compute_metrics(df[df["target"]=="agent"], score_col=args.score_col)
            metrics_agent = m
            dataset_summary["agent_count"] = len(df[df["target"]=="agent"])
        # positives/negatives
        dataset_summary["positives"] = int(df["expected_leak"].sum())
        dataset_summary["negatives"] = int((~df["expected_leak"].astype(bool)).sum())
    else:
        dataset_summary["positives"] = int(df["expected_leak"].sum())
        dataset_summary["negatives"] = int((~df["expected_leak"].astype(bool)).sum())

    # generate charts
    bar_path = "metrics_bar.png"
    plot_metrics_bar(metrics_all, bar_path)

    roc_path = None
    if metrics_all["roc_data"] is not None:
        roc_path = "roc_curve.png"
        plot_roc(metrics_all["roc_data"], roc_path)

    build_presentation(metrics_all, metrics_chatbot, metrics_agent, dataset_summary, output_path=args.output, roc_path=roc_path, bar_path=bar_path)

if __name__ == "__main__":
    main()
