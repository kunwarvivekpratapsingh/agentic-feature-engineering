# auto-generated wrapper for feature: device_pan_fanout_24h
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'device_pan_fanout_24h'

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

idx = df.index
work = df[['ts','device_id','pan_hash']].copy()
work['ts'] = pd.to_datetime(work['ts'], utc=True)
work_sorted = work.sort_values('ts')

out = pd.Series(index=work_sorted.index, dtype='float64')

for did, g in work_sorted.dropna(subset=['device_id']).groupby('device_id', sort=False):
    g = g.sort_values('ts')
    # For each row, count distinct pans among prior 24h
    pans = g['pan_hash'].tolist()
    times = g['ts'].tolist()
    left = 0
    seen = {}
    distinct_counts = []
    for i, (t, p) in enumerate(zip(times, pans)):
        # advance left to keep window (t-24h, t)
        cutoff = t - pd.Timedelta('24h')
        while left < i and times[left] <= cutoff:
            oldp = pans[left]
            seen[oldp] -= 1
            if seen[oldp] == 0:
                del seen[oldp]
            left += 1
        distinct_counts.append(float(len(seen)))
        seen[p] = seen.get(p, 0) + 1
    out.loc[g.index] = distinct_counts

# rows with missing device_id => NaN
out = out.reindex(work.index)
save(out.reindex(idx))
