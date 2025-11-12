#!/usr/bin/env python3
"""
ExploratoryDataAnalysis.py

Purpose

A self contained script to analyze skew among the following binary columns:
- is_creative
- is_enthusiast
- is_business
- is_ecomm
- is_policy

What it does
- Loads an Excel or CSV dataset
- Groups by the five columns and counts each unique combination
- Calculates entropy and Gini index to quantify imbalance
- Lists missing combinations from the 32 possible 2^5 combinations
- Saves summary CSVs and plots to an output directory
- Plots top and full distributions
- Computes pairwise Cramer's V and saves a heatmap

Install dependencies
    pip install pandas numpy matplotlib scipy openpyxl
OR
    uv add pandas numpy matplotlib scipy openpyxl seaborn

Usage example
python src/ExploratoryDataAnalysis.py --input data/processed/silaju_train_labeled_300.xlsx --output eda_results

"""
import argparse
import os
import itertools
from collections import OrderedDict

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from scipy.stats import entropy, chi2_contingency


TARGET_COLS = ['is_creative', 'is_enthusiast', 'is_business', 'is_ecomm', 'is_policy']


def load_data(path):
    """Load Excel or CSV file into a pandas DataFrame."""
    ext = os.path.splitext(path)[1].lower()
    if ext in ['.xls', '.xlsx']:
        return pd.read_excel(path)
    elif ext in ['.csv']:
        return pd.read_csv(path)
    else:
        raise ValueError('Unsupported file type: {}'.format(ext))


def ensure_binary(df, cols):
    """Make sure target columns are present and cast to 0/1 integers where possible."""
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise KeyError('Missing required columns: {}'.format(missing))

    df2 = df.copy()
    for c in cols:
        # try to convert booleans and truthy strings to ints
        if df2[c].dtype == bool:
            df2[c] = df2[c].astype(int)
        else:
            # coerce to numeric then to 0/1 where sensible
            coerced = pd.to_numeric(df2[c], errors='coerce')
            # If there are NaNs but original had only 0/1 strings like '0'/'1', this will work
            if not coerced.isna().all():
                df2[c] = coerced.fillna(0).astype(int)
            else:
                # fallback: treat non empty as 1, empty as 0
                df2[c] = df2[c].notna().astype(int)
    return df2


def get_group_counts(df, cols):
    grouped = df.groupby(cols).size().reset_index(name='count')
    # sort so largest combos appear first
    grouped = grouped.sort_values('count', ascending=False).reset_index(drop=True)
    # create a label column like 10101 for plotting and reference
    grouped['combo_label'] = grouped[cols].astype(str).agg(''.join, axis=1)
    return grouped


def shannon_entropy(counts):
    p = counts / counts.sum()
    return float(entropy(p, base=2))


def gini_index(counts):
    p = counts / counts.sum()
    return float(1.0 - (p ** 2).sum())


def missing_combinations(observed, cols):
    all_combos = list(itertools.product([0, 1], repeat=len(cols)))
    observed_set = set([tuple(map(int, row)) for row in observed.values])
    missing = [combo for combo in all_combos if combo not in observed_set]
    return missing


def plot_top_combinations(grouped, output_dir, top_n=20):
    # Bar chart for top N
    top = grouped.head(top_n)
    plt.figure(figsize=(max(8, top_n * 0.6), 6))
    plt.bar(range(len(top)), top['count'])
    plt.xticks(range(len(top)), top['combo_label'], rotation=45, ha='right')
    plt.xlabel('Combination ({} highest counts)'.format(top_n))
    plt.ylabel('Count')
    plt.title('Top {} combinations by count'.format(top_n))
    plt.tight_layout()
    out_path = os.path.join(output_dir, 'top_{}_combinations.png'.format(top_n))
    plt.savefig(out_path)
    plt.close()
    return out_path


def plot_full_distribution(grouped, output_dir):
    # Plot full distribution (all observed combos)
    plt.figure(figsize=(12, 6))
    plt.bar(range(len(grouped)), grouped['count'])
    plt.xlabel('Combination index (sorted)')
    plt.ylabel('Count')
    plt.title('Counts of all observed combinations')
    plt.tight_layout()
    out_path = os.path.join(output_dir, 'all_combinations_distribution.png')
    plt.savefig(out_path)
    plt.close()
    return out_path


def write_missing(missing, cols, output_dir):
    path = os.path.join(output_dir, 'missing_combinations.txt')
    with open(path, 'w') as f:
        f.write('Missing combinations for columns: {}\n'.format(','.join(cols)))
        f.write('Total missing: {} of {} possible\n\n'.format(len(missing), 2 ** len(cols)))
        for m in missing:
            f.write(''.join(map(str, m)) + '\n')
    return path

def cramers_v(confusion_matrix):
    chi2 = chi2_contingency(confusion_matrix)[0]
    n = confusion_matrix.sum().sum()
    phi2 = chi2 / n
    r, k = confusion_matrix.shape
    phi2corr = max(0, phi2 - ((k-1)*(r-1))/(n-1))
    rcorr = r - ((r-1)**2)/(n-1)
    kcorr = k - ((k-1)**2)/(n-1)
    return np.sqrt(phi2corr / min((kcorr-1), (rcorr-1)))


def compute_cramers_v_matrix(df, cols, output_dir):
    mat = pd.DataFrame(index=cols, columns=cols, dtype=float)
    for c1 in cols:
        for c2 in cols:
            if c1 == c2:
                mat.loc[c1, c2] = 1.0
            else:
                confusion = pd.crosstab(df[c1], df[c2])
                mat.loc[c1, c2] = cramers_v(confusion)
    plt.figure(figsize=(6,5))
    sns.heatmap(mat.astype(float), annot=True, cmap='coolwarm', vmin=0, vmax=1)
    plt.title("Pairwise Cramer's V Heatmap")
    out_path = os.path.join(output_dir, 'cramers_v_heatmap.png')
    plt.tight_layout()
    plt.savefig(out_path)
    plt.close()
    return mat, out_path

def summarize(grouped, cols, output_dir):
    counts = grouped['count']
    ent = shannon_entropy(counts)
    gini = gini_index(counts)

    summary = OrderedDict()
    summary['total_rows'] = int(counts.sum())
    summary['observed_combinations'] = int(len(counts))
    summary['possible_combinations'] = 2 ** len(cols)
    summary['missing_combinations'] = summary['possible_combinations'] - summary['observed_combinations']
    summary['entropy_bits'] = ent
    summary['gini_index'] = gini

    # Save summary
    summary_path = os.path.join(output_dir, 'summary.txt')
    with open(summary_path, 'w') as f:
        for k, v in summary.items():
            f.write(f'{k}: {v}\n')
    return summary, summary_path


def main():
    parser = argparse.ArgumentParser(description='Exploratory analysis for binary combination skew')
    parser.add_argument('--input', '-i', required=True, help='Path to input Excel or CSV file')
    parser.add_argument('--output', '-o', default='eda_results', help='Output directory to save results')
    parser.add_argument('--top', '-t', type=int, default=20, help='Top N combinations to plot')
    args = parser.parse_args()

    os.makedirs(args.output, exist_ok=True)

    print('Loading data from', args.input)
    df = load_data(args.input)
    print('Loaded with shape', df.shape)

    df = ensure_binary(df, TARGET_COLS)

    grouped = get_group_counts(df, TARGET_COLS)

    # Save group counts CSV
    group_csv = os.path.join(args.output, 'group_counts.csv')
    grouped.to_csv(group_csv, index=False)
    print('Saved grouped counts to', group_csv)

    # Missing combos
    missing = missing_combinations(grouped[TARGET_COLS], TARGET_COLS)
    missing_path = write_missing(missing, TARGET_COLS, args.output)
    print('Missing combinations written to', missing_path)

    # Summary metrics
    summary, summary_path = summarize(grouped, TARGET_COLS, args.output)
    print('Summary metrics written to', summary_path)
    print('Entropy (bits):', summary['entropy_bits'])
    print('Gini index:', summary['gini_index'])

    # Plots
    top_plot = plot_top_combinations(grouped, args.output, top_n=args.top)
    full_plot = plot_full_distribution(grouped, args.output)
    print('Saved plots to', top_plot, 'and', full_plot)

    # Compute and visualize Cramer's V matrix
    cramers_v_matrix, heatmap_path = compute_cramers_v_matrix(df, TARGET_COLS, args.output)
    print("Saved heatmap to", heatmap_path)
    cramers_v_matrix

    print('Done. Check the output directory for CSVs, plots, matrix and summary files.')


if __name__ == '__main__':
    main()
