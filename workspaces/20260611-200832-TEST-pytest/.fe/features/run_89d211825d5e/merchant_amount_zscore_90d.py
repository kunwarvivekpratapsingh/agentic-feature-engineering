# auto-generated wrapper for feature: merchant_amount_zscore_90d
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'merchant_amount_zscore_90d'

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
amount = df['amount_usd'].astype('float64')

sdf = df[['merchant_id','ts','amount_usd']].copy()
sdf['_pos'] = np.arange(n)
sdf = sdf.sort_values(['merchant_id','ts','_pos'])

# rolling mean/std over 90D excluding current
roll = sdf.groupby('merchant_id').rolling('90D', on='ts', closed='left')['amount_usd']
mu = roll.mean().reset_index(level=0, drop=True)
# ddof=0 to be defined for single obs (std=0)
sigma = roll.std(ddof=0).reset_index(level=0, drop=True)

z = (sdf['amount_usd'].to_numpy() - mu.to_numpy()) / sigma.to_numpy()
# handle nan/inf (no history or zero variance)
z = np.where(np.isfinite(z), z, 0.0)

out = pd.Series(np.nan, index=df.index, dtype='float64')
out.iloc[sdf['_pos'].to_numpy()] = z
save(out)
