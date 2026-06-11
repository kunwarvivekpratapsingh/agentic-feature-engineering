# auto-generated wrapper for feature: device_decline_rate_24h
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'device_decline_rate_24h'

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

work = df[['ts','device_id','auth_decision']].copy()
work['_idx'] = df.index
work = work.sort_values(['ts','_idx'])

work['_dev'] = work['device_id'].fillna('__MISSING__').astype(str)
work['_one'] = 1.0
work['_decl'] = (work['auth_decision'].astype(str) == 'declined').astype('float64')

roll_tot = (work.groupby('_dev')
            .rolling('24h', on='ts')['_one'].sum()
            .reset_index(level=0, drop=True))
roll_dec = (work.groupby('_dev')
            .rolling('24h', on='ts')['_decl'].sum()
            .reset_index(level=0, drop=True))

tot_prev = roll_tot.groupby(work['_dev']).shift(1)
dec_prev = roll_dec.groupby(work['_dev']).shift(1)

rate = (dec_prev / tot_prev).fillna(0.0).clip(0.0, 1.0)
rate = rate.where(work['device_id'].notna(), 0.0)

out = pd.Series(rate.values, index=work['_idx']).reindex(df.index)
out.name = 'device_decline_rate_24h'
save(out)
