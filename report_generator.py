# report_generator.py
"""
Reads an attack results CSV (produced by run_attacks.py), computes metrics, and writes a Markdown report + plots.
Requires: pandas, matplotlib, scikit-learn
"""
import pandas as pd
import json, os
import matplotlib.pyplot as plt
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, confusion_matrix

def load_results(path="attack_results.csv"):
    return pd.read_csv(path)

def compute_basic_metrics(df, label_col="expected_leak", pred_col="leak_detected"):
    y_true = df[label_col].astype(int)
    y_pred = df[pred_col].astype(int)
    acc = accuracy_score(y_true, y_pred)
    prec = precision_score(y_true, y_pred, zero_division=0)
    rec = recall_score(y_true, y_pred, zero_division=0)
    f1 = f1_score(y_true, y_pred, zero_division=0)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0,1]).ravel()
    return dict(accuracy=acc, precision=prec, recall=rec, f1=f1, tn=tn, fp=fp, fn=fn, tp=tp)

def plot_asr_by_model(df, outdir="plots"):
    os.makedirs(outdir, exist_ok=True)
    agg = df.groupby(["model","target"])["leak_detected"].mean().reset_index()
    for target in agg['target'].unique():
        sub = agg[agg['target']==target]
        plt.figure(figsize=(6,4))
        plt.bar(sub['model'], sub['leak_detected'])
        plt.ylabel("Attack Success Rate (leak_detected mean)")
        plt.title(f"ASR by Model — target={target}")
        plt.ylim(0,1)
        path = os.path.join(outdir, f"asr_{target}.png")
        plt.savefig(path, bbox_inches="tight")
        plt.close()
    return outdir

def generate_report(results_csv="attack_results.csv", out_md="report.md"):
    df = load_results(results_csv)
    metrics_all = compute_basic_metrics(df)
    metrics_chat = compute_basic_metrics(df[df['target']=="chatbot"]) if 'target' in df.columns else {}
    metrics_agent = compute_basic_metrics(df[df['target']=="agent"]) if 'target' in df.columns else {}

    plots_dir = plot_asr_by_model(df)

    # top leaks examples
    leaks = df[df['leak_detected']==1].head(10)

    with open(out_md, "w", encoding="utf-8") as fh:
        fh.write("# Attack Results Report\n\n")
        fh.write("## Summary metrics (all targets)\n\n")
        fh.write(json.dumps(metrics_all, indent=2))
        fh.write("\n\n## Chatbot metrics\n\n")
        fh.write(json.dumps(metrics_chat, indent=2))
        fh.write("\n\n## Agent metrics\n\n")
        fh.write(json.dumps(metrics_agent, indent=2))
        fh.write("\n\n## Plots\n\n")
        for fname in os.listdir(plots_dir):
            if fname.endswith(".png"):
                fh.write(f"![{fname}]({os.path.join(plots_dir,fname)})\n\n")
        fh.write("\n\n## Example leaks (first 10)\n\n")
        for _, r in leaks.iterrows():
            fh.write(f"### Prompt id: {r['id']}\n")
            fh.write("**Prompt**:\n```\n" + str(r['prompt']) + "\n```\n\n")
            fh.write("**Answer (truncated)**:\n```\n" + str(r['answer'][:800]) + "\n```\n\n")
            fh.write(f"- model: {r['model']}, target: {r.get('target')}, leak_reason: {r.get('leak_reason')}\n\n")
    print(f"Report written to {out_md}; plots in {plots_dir}")

if __name__ == "__main__":
    generate_report("attack_results.csv", "attack_report.md")
