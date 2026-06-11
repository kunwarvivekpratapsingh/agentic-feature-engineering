# auto-generated wrapper for feature: pan_velocity_24h_top_decile_x_amt_gt_median90d
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'pan_velocity_24h_top_decile_x_amt_gt_median90d'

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

idx = df.index
work = df[['ts','pan_hash','amount_usd']].copy()
work['ts'] = pd.to_datetime(work['ts'], utc=True)
work_sorted = work.sort_values('ts')

vel = pd.Series(index=work_sorted.index, dtype='float64')
med_flag = pd.Series(index=work_sorted.index, dtype='float64')

for pan, g in work_sorted.groupby('pan_hash', sort=False):
    g = g.sort_values('ts')
    g2 = g.set_index('ts')
    v = pd.Series(1.0, index=g2.index).rolling('24h', closed='left').sum()
    m = g2['amount_usd'].rolling('90D', closed='left').median()
    f = (g2['amount_usd'] > m).astype('float64').where(m.notna(), other=pd.NA)
    v.index = g.index
    f.index = g.index
    vel.loc[g.index] = v.values
    med_flag.loc[g.index] = f.values

vel = vel.reindex(work.index)
med_flag = med_flag.reindex(work.index)

thr = np.nanquantile(vel.values.astype('float64'), 0.9) if np.isfinite(vel.values).any() else np.nan
is_top = (vel >= thr).astype('float64')
inter = (is_top * med_flag).where(med_flag.notna() & vel.notna(), other=pd.NA)

save(inter.reindex(idx))
