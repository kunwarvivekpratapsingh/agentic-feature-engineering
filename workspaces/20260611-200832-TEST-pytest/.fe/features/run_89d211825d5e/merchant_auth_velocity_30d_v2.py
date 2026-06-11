# auto-generated wrapper for feature: merchant_auth_velocity_30d_v2
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'merchant_auth_velocity_30d_v2'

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

sdf = df[['merchant_id','ts']].copy()
sdf['_row'] = np.arange(len(sdf))
# constant to count events
sdf['_one'] = 1

sdf = sdf.sort_values(['merchant_id','ts','_row'])

cnt = (
    sdf.groupby('merchant_id')
       .rolling('30D', on='ts', closed='left')['_one']
       .sum()
)
# align back to sdf index
cnt = cnt.reset_index(level=0, drop=True)
# cnt is indexed by sdf.index already after reset

out = cnt.reindex(df.index).fillna(0).astype('int64')
save(out)
