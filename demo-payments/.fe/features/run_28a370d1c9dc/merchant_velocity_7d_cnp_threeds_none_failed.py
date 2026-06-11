# auto-generated wrapper for feature: merchant_velocity_7d_cnp_threeds_none_failed
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'merchant_velocity_7d_cnp_threeds_none_failed'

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
work = df[['ts','merchant_id','entry_mode','threeds_status']].copy()
work['ts'] = pd.to_datetime(work['ts'], utc=True)
work['is_cnp'] = work['entry_mode'].isin(['ecom','moto'])
work['is_3ds_weak'] = work['threeds_status'].isin(['none','failed'])
mask = work['is_cnp'] & work['is_3ds_weak']

work_sorted = work.sort_values('ts')
out = pd.Series(index=work_sorted.index, dtype='float64')

for mid, g in work_sorted.groupby('merchant_id', sort=False):
    g = g.sort_values('ts')
    g2 = g.set_index('ts')
    cnt = pd.Series(1.0, index=g2.index).rolling('7D', closed='left').sum()
    cnt.index = g.index
    out.loc[g.index] = cnt.values

out = out.reindex(work.index)
out = out.where(mask, other=pd.NA)

save(out.reindex(idx))
