# auto-generated wrapper for feature: pan_geo_mismatch_rate_7d_v2
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'pan_geo_mismatch_rate_7d_v2'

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

work = df[['ts','pan_hash','card_country','ip_country']].copy()
work['_idx'] = df.index
work = work.sort_values(['ts','_idx'])

valid = work['ip_country'].notna() & work['card_country'].notna()
work['_valid'] = valid.astype('float64')
work['_mismatch'] = (valid & (work['card_country'].astype(str) != work['ip_country'].astype(str))).astype('float64')

numer = (work.groupby('pan_hash')
         .rolling('7D', on='ts')['_mismatch'].sum()
         .reset_index(level=0, drop=True))
denom = (work.groupby('pan_hash')
         .rolling('7D', on='ts')['_valid'].sum()
         .reset_index(level=0, drop=True))

numer_prev = numer.groupby(work['pan_hash']).shift(1)
denom_prev = denom.groupby(work['pan_hash']).shift(1)

rate = (numer_prev / denom_prev).fillna(0.0).clip(0.0, 1.0)

out = pd.Series(rate.values, index=work['_idx']).reindex(df.index)
out.name = 'pan_geo_mismatch_rate_7d_v2'
save(out)
