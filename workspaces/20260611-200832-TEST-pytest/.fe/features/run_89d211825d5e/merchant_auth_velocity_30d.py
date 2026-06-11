# auto-generated wrapper for feature: merchant_auth_velocity_30d
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'merchant_auth_velocity_30d'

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

sdf = df[['merchant_id','ts']].copy()
# stable tie-breaker to avoid look-ahead on equal timestamps
sdf['_row'] = range(len(sdf))
# sort by entity + time
sdf = sdf.sort_values(['merchant_id','ts','_row'])

# rolling 30d count of prior rows per merchant
# use time-based rolling; closed='left' excludes current ts
counts = (
    sdf.groupby('merchant_id')
       .rolling('30D', on='ts', closed='left')
       .size()
)
# counts index is MultiIndex (merchant_id, original_index)
counts = counts.reset_index(level=0, drop=True).reindex(sdf.index)

out = counts.reindex(df.index).fillna(0).astype('int64')
save(out)
