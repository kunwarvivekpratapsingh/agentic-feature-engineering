# auto-generated wrapper for feature: merchant_amount_abs_zscore_90d
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'merchant_amount_abs_zscore_90d'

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

work = df[['ts','merchant_id','amount_usd']].copy()
work['_idx'] = df.index
work = work.sort_values(['ts','_idx'])

x = work['amount_usd'].astype('float64')

roll_mean = (work.groupby('merchant_id')
             .rolling('90D', on='ts')['amount_usd'].mean()
             .reset_index(level=0, drop=True))
roll_std = (work.groupby('merchant_id')
            .rolling('90D', on='ts')['amount_usd'].std(ddof=0)
            .reset_index(level=0, drop=True))

mean_prev = roll_mean.groupby(work['merchant_id']).shift(1)
std_prev = roll_std.groupby(work['merchant_id']).shift(1)

std_prev = std_prev.fillna(0.0)
mean_prev = mean_prev.fillna(x.expanding().mean().iloc[0] if len(x)>0 else 0.0)

den = std_prev.clip(lower=1e-6)
z = ((x - mean_prev) / den).abs()
# if no history, set 0
z = z.where(roll_mean.groupby(work['merchant_id']).shift(1).notna(), 0.0)

out = pd.Series(z.values, index=work['_idx']).reindex(df.index)
out.name = 'merchant_amount_abs_zscore_90d'
save(out)
