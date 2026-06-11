# auto-generated wrapper for feature: pan_decline_rate_30d_cnp_weak_cvv_avs
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'pan_decline_rate_30d_cnp_weak_cvv_avs'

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

# ensure time sort but return aligned to original index
idx = df.index
work = df[['ts','pan_hash','entry_mode','cvv_result','avs_result','auth_decision']].copy()
work['ts'] = pd.to_datetime(work['ts'], utc=True)
work['is_cnp'] = work['entry_mode'].isin(['ecom','moto'])
work['weak_cvv'] = work['cvv_result'].isin(['mismatch','notprovided'])
work['weak_avs'] = work['avs_result'].isin(['mismatch','notprovided'])
work['weak_sig'] = work['is_cnp'] & (work['weak_cvv'] | work['weak_avs'])
work['is_declined'] = (work['auth_decision'] == 'declined').astype(int)

# compute prior 30d decline rate per pan_hash
# Use groupby rolling on time index, excluding current row.
work_sorted = work.sort_values('ts')

rates = pd.Series(index=work_sorted.index, dtype='float64')

for pan, g in work_sorted.groupby('pan_hash', sort=False):
    g = g.sort_values('ts')
    g2 = g.set_index('ts')
    # rolling counts excluding current observation (closed='left')
    denom = g2['is_declined'].rolling('30D', closed='left').count()
    num = g2['is_declined'].rolling('30D', closed='left').sum()
    rate = (num / denom).reindex(g2.index)
    rate.index = g.index  # align back to original row indices within sorted frame
    rates.loc[g.index] = rate.values

out = rates.reindex(work.index)
# Only meaningful for weak CNP; otherwise set NaN
out = out.where(work['weak_sig'], other=pd.NA)

save(out.reindex(idx))
