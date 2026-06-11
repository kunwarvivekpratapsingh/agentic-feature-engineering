# auto-generated wrapper for feature: ip_country_auth_count_24h_prior
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'ip_country_auth_count_24h_prior'

if DATASET_PATH.endswith((".parquet", ".pq")):
    df = pd.read_parquet(DATASET_PATH)
else:
    df = pd.read_csv(DATASET_PATH)

def save(series):
    s = pd.Series(series, name=FEATURE_NAME).reset_index(drop=True)
    out = pd.DataFrame({"row_index": np.arange(len(s)), FEATURE_NAME: s})
    out.to_parquet(os.path.join(OUTPUT_DIR, FEATURE_NAME + ".parquet"),
                   index=False)
    print(json.dumps({
        "feature": FEATURE_NAME,
        "dtype": str(out[FEATURE_NAME].dtype),
        "n_nan": int(out[FEATURE_NAME].isna().sum()),
        "n": int(len(out)),
    }))

# --- agent code below ---
import pandas as pd

# Ensure time-sorted computation to avoid look-ahead, then map back to original index
work = df[['ts','ip_country']].copy()
work['_orig_idx'] = df.index
work = work.sort_values('ts', kind='mergesort')

# Count events per ip_country in trailing 24h excluding current event
counts = pd.Series(0.0, index=work.index)
for key, g in work.groupby('ip_country', dropna=True, sort=False):
    # g has sorted ts due to global sort, preserve order
    s = pd.Series(1, index=g.index)
    # rolling count in 24h including current
    roll = s.rolling('24h', on=g['ts']).sum()
    # exclude current
    counts.loc[g.index] = (roll - 1).astype('float64').values

# ip_country NaN -> 0
counts = counts.fillna(0.0)

out = pd.Series(counts.values, index=work['_orig_idx'].values, name='ip_country_auth_count_24h_prior')
out = out.reindex(df.index).astype('float32')
save(out)
