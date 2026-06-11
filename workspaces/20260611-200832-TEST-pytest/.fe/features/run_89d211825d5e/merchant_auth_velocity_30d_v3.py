# auto-generated wrapper for feature: merchant_auth_velocity_30d_v3
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'merchant_auth_velocity_30d_v3'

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

n = len(df)
out = pd.Series(np.nan, index=df.index, dtype='float64')

sdf = df[['merchant_id','ts']].copy()
sdf['_pos'] = np.arange(n)
sdf['_one'] = 1
sdf = sdf.sort_values(['merchant_id','ts','_pos'])

# time-based rolling count in 30D window excluding current ts
roll_cnt = (
    sdf.groupby('merchant_id')
       .rolling('30D', on='ts', closed='left')['_one']
       .sum()
)
# roll_cnt has a MultiIndex (merchant_id, original_index_of_sdf)
roll_cnt = roll_cnt.reset_index(level=0, drop=True)

# assign by positional mapping
out.iloc[sdf['_pos'].to_numpy()] = roll_cnt.to_numpy()

out = out.fillna(0).astype('int64')
save(out)
