# auto-generated wrapper for feature: pan_amount_zscore_30d
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'pan_amount_zscore_30d'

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

idx = df.index
work = df[['ts','pan_hash','amount_usd']].copy()
work['ts'] = pd.to_datetime(work['ts'], utc=True)
work_sorted = work.sort_values('ts')

out = pd.Series(index=work_sorted.index, dtype='float64')

for pan, g in work_sorted.groupby('pan_hash', sort=False):
    g = g.sort_values('ts')
    g2 = g.set_index('ts')
    mean = g2['amount_usd'].rolling('30D', closed='left').mean()
    std = g2['amount_usd'].rolling('30D', closed='left').std(ddof=0)
    z = (g2['amount_usd'] - mean) / std.replace(0, np.nan)
    z.index = g.index
    out.loc[g.index] = z.values

out = out.reindex(work.index)
save(out.reindex(idx))
