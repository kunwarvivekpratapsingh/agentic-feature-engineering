# auto-generated wrapper for feature: merchant_distinct_pans_7d
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'merchant_distinct_pans_7d'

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
import numpy as np
import pandas as pd

work = df[['ts','merchant_id','pan_hash']].copy()
work['_idx'] = df.index
work = work.sort_values(['ts','_idx'])

out_vals = pd.Series(0.0, index=work.index)

for mid, g in work.groupby('merchant_id', sort=False):
    g = g.sort_values(['ts','_idx'])
    ts_arr = g['ts'].to_numpy()
    pans = g['pan_hash'].astype(str).to_numpy()

    left = 0
    counts = {}
    distinct = 0
    res = np.zeros(len(g), dtype='float64')

    for i in range(len(g)):
        cutoff = ts_arr[i] - np.timedelta64(7, 'D')
        while left < i and ts_arr[left] < cutoff:
            p = pans[left]
            c = counts.get(p, 0) - 1
            if c <= 0:
                counts.pop(p, None)
                distinct -= 1
            else:
                counts[p] = c
            left += 1
        res[i] = distinct
        pcur = pans[i]
        if counts.get(pcur, 0) == 0:
            distinct += 1
        counts[pcur] = counts.get(pcur, 0) + 1

    out_vals.loc[g.index] = res

out = pd.Series(out_vals.values, index=work['_idx']).reindex(df.index)
out.name = 'merchant_distinct_pans_7d'
save(out)
