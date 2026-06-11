# auto-generated wrapper for feature: pan_decline_rate_7d_cnp_threeds_none_failed
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'pan_decline_rate_7d_cnp_threeds_none_failed'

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
work = df[['ts','pan_hash','entry_mode','threeds_status','auth_decision']].copy()
work['ts'] = pd.to_datetime(work['ts'], utc=True)
work['is_cnp'] = work['entry_mode'].isin(['ecom','moto'])
work['is_3ds_weak'] = work['threeds_status'].isin(['none','failed'])
mask = work['is_cnp'] & work['is_3ds_weak']
work['is_declined'] = (work['auth_decision'] == 'declined').astype(int)

work_sorted = work.sort_values('ts')
out = pd.Series(index=work_sorted.index, dtype='float64')

for pan, g in work_sorted.groupby('pan_hash', sort=False):
    g = g.sort_values('ts')
    g2 = g.set_index('ts')
    denom = g2['is_declined'].rolling('7D', closed='left').count()
    num = g2['is_declined'].rolling('7D', closed='left').sum()
    rate = num / denom
    rate.index = g.index
    out.loc[g.index] = rate.values

out = out.reindex(work.index)
out = out.where(mask, other=pd.NA)

save(out.reindex(idx))
