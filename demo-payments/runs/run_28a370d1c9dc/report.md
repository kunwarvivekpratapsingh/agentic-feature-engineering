# Feature Engineering Report — `run_28a370d1c9dc`

_Generated: 2026-06-11T19:31:20.601586+00:00_  
_Model: `gpt-5.2`_  
_Task: `classification` | CV: `kfold` | Target: `None`_

## Run totals
- Features in ledger: **13**
- Retained / ranked: **11**
- Rejected (critic + redundancy): **2**
- Tokens used: **365,899**
- Cost: **$0.5740**

## Ranked features
| Rank | Name | Family | Composite | MI | |corr| | Stability | Retained |
|---:|:---|:---|---:|---:|---:|---:|:---:|
| 1 | `pan_velocity_24h_top_decile_x_amt_gt_median90d` | interaction | 0.0922 | 0.0087 | 0.1358 | 0.7637 | ✅ |
| 2 | `pan_velocity_6h_count` | rolling | 0.0773 | 0.0000 | 0.3915 | 0.3333 | ✅ |
| 3 | `device_pan_fanout_7d` | rolling | 0.0753 | 0.0039 | 0.0068 | 0.5711 | ✅ |
| 4 | `device_pan_fanout_24h` | rolling | 0.0719 | 0.0060 | 0.0172 | 0.5488 | ✅ |
| 5 | `pan_amount_zscore_30d` | rolling | 0.0645 | 0.0000 | 0.0028 | 0.6009 | ✅ |
| 6 | `pan_amount_zscore_90d` | rolling | 0.0630 | 0.0004 | 0.0005 | 0.5443 | ✅ |
| 7 | `merchant_velocity_7d_cnp_threeds_none_failed` | rolling | 0.0497 | 0.0000 | 0.0077 | 0.5849 | ✅ |
| 8 | `pan_decline_rate_7d_cnp_threeds_none_failed` | rolling | 0.0471 | 0.0000 | 0.0146 | 0.6725 | ✅ |
| 9 | `pan_decline_rate_30d_cnp_weak_cvv_avs` | rolling | 0.0372 | 0.0000 | 0.0274 | 0.6073 | ✅ |
| 10 | `pan_velocity_24h_count` | rolling | 0.0075 | 0.0000 | 0.0418 | 0.5025 | ✅ |
| 11 | `pan_amt_gt_pan_median_90d` | rolling | 0.0914 | 0.0000 | 0.0244 | 0.5545 | — |

### Code & rationale
#### 1. `pan_velocity_24h_top_decile_x_amt_gt_median90d` — interaction
**Description:** Interaction indicator: (pan 24h velocity in top decile) AND (amount_usd > pan prior-90d median). Velocity computed as count of prior 24h auths; top-decile threshold computed globally over non-missing velocity values.  
**Rationale:** Captures combined pattern of unusually frequent recent activity plus unusually large amount relative to cardholder baseline.

```python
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
```

#### 2. `pan_velocity_6h_count` — rolling
**Description:** Cardholder (pan_hash) auth attempt count in the prior 6 hours (past-only window, excludes current).  
**Rationale:** Medium-window attempt velocity helps capture ongoing testing/cashout sessions.

```python
# auto-generated wrapper for feature: pan_velocity_6h_count
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'pan_velocity_6h_count'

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
work = df[['ts','pan_hash']].copy()
work['ts'] = pd.to_datetime(work['ts'], utc=True)
work_sorted = work.sort_values('ts')

out = pd.Series(index=work_sorted.index, dtype='float64')
for pan, g in work_sorted.groupby('pan_hash', sort=False):
    g = g.sort_values('ts')
    g2 = g.set_index('ts')
    cnt = pd.Series(1.0, index=g2.index).rolling('6h', closed='left').sum()
    cnt.index = g.index
    out.loc[g.index] = cnt.values

out = out.reindex(work.index)
save(out.reindex(idx))
```

#### 3. `device_pan_fanout_7d` — rolling
**Description:** Device-to-cardholder fanout: number of distinct pan_hash seen on the same device_id in the prior 7 days (past-only, excludes current). device_id missing yields NaN.  
**Rationale:** Longer-window fanout captures sustained multi-card activity tied to a device.

```python
# auto-generated wrapper for feature: device_pan_fanout_7d
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'device_pan_fanout_7d'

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
work = df[['ts','device_id','pan_hash']].copy()
work['ts'] = pd.to_datetime(work['ts'], utc=True)
work_sorted = work.sort_values('ts')

out = pd.Series(index=work_sorted.index, dtype='float64')

for did, g in work_sorted.dropna(subset=['device_id']).groupby('device_id', sort=False):
    g = g.sort_values('ts')
    pans = g['pan_hash'].tolist()
    times = g['ts'].tolist()
    left = 0
    seen = {}
    distinct_counts = []
    for i, (t, p) in enumerate(zip(times, pans)):
        cutoff = t - pd.Timedelta('7d')
        while left < i and times[left] <= cutoff:
            oldp = pans[left]
            seen[oldp] -= 1
            if seen[oldp] == 0:
                del seen[oldp]
            left += 1
        distinct_counts.append(float(len(seen)))
        seen[p] = seen.get(p, 0) + 1
    out.loc[g.index] = distinct_counts

out = out.reindex(work.index)
save(out.reindex(idx))
```

#### 4. `device_pan_fanout_24h` — rolling
**Description:** Device-to-cardholder fanout: number of distinct pan_hash seen on the same device_id in the prior 24 hours (past-only, excludes current). device_id missing yields NaN.  
**Rationale:** Compromised devices or emulators may attempt many different cards in short periods.

```python
# auto-generated wrapper for feature: device_pan_fanout_24h
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'device_pan_fanout_24h'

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
work = df[['ts','device_id','pan_hash']].copy()
work['ts'] = pd.to_datetime(work['ts'], utc=True)
work_sorted = work.sort_values('ts')

out = pd.Series(index=work_sorted.index, dtype='float64')

for did, g in work_sorted.dropna(subset=['device_id']).groupby('device_id', sort=False):
    g = g.sort_values('ts')
    # For each row, count distinct pans among prior 24h
    pans = g['pan_hash'].tolist()
    times = g['ts'].tolist()
    left = 0
    seen = {}
    distinct_counts = []
    for i, (t, p) in enumerate(zip(times, pans)):
        # advance left to keep window (t-24h, t)
        cutoff = t - pd.Timedelta('24h')
        while left < i and times[left] <= cutoff:
            oldp = pans[left]
            seen[oldp] -= 1
            if seen[oldp] == 0:
                del seen[oldp]
            left += 1
        distinct_counts.append(float(len(seen)))
        seen[p] = seen.get(p, 0) + 1
    out.loc[g.index] = distinct_counts

# rows with missing device_id => NaN
out = out.reindex(work.index)
save(out.reindex(idx))
```

#### 5. `pan_amount_zscore_30d` — rolling
**Description:** Cardholder (pan_hash) transaction amount_usd z-score vs prior 30 days: (amount_usd - mean_30d)/std_30d computed on past-only window (excludes current).  
**Rationale:** Fraud often manifests as sudden spend spikes relative to a cardholder’s recent baseline.

```python
# auto-generated wrapper for feature: pan_amount_zscore_30d
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'pan_amount_zscore_30d'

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

out = pd.Series(index=work_sorted.index, dtype='float64')

for pan, g in work_sorted.groupby('pan_hash', sort=False):
    g = g.sort_values('ts')
    g2 = g.set_index('ts')
    mean = g2['amount_usd'].rolling('30D', closed='left').mean()
    std = g2['amount_usd'].rolling('30D', closed='left').std(ddof=0)
    z = (g2['amount_usd'] - mean) / std.replace(0, np.nan)
    z.index = g.index
    out.loc[g.index] = z.values

out = out.reindex(work.index)
save(out.reindex(idx))
```

#### 6. `pan_amount_zscore_90d` — rolling
**Description:** Cardholder (pan_hash) transaction amount_usd z-score vs prior 90 days: (amount_usd - mean_90d)/std_90d computed on past-only window (excludes current).  
**Rationale:** A longer baseline can better detect unusual high-ticket purchases compared to historical behavior.

```python
# auto-generated wrapper for feature: pan_amount_zscore_90d
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'pan_amount_zscore_90d'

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

out = pd.Series(index=work_sorted.index, dtype='float64')

for pan, g in work_sorted.groupby('pan_hash', sort=False):
    g = g.sort_values('ts')
    g2 = g.set_index('ts')
    mean = g2['amount_usd'].rolling('90D', closed='left').mean()
    std = g2['amount_usd'].rolling('90D', closed='left').std(ddof=0)
    z = (g2['amount_usd'] - mean) / std.replace(0, np.nan)
    z.index = g.index
    out.loc[g.index] = z.values

out = out.reindex(work.index)
save(out.reindex(idx))
```

#### 7. `merchant_velocity_7d_cnp_threeds_none_failed` — rolling
**Description:** For CNP (entry_mode in {ecom,moto}) with threeds_status in {none, failed}, compute merchant_id prior 7-day auth attempt count (velocity), past-only (excludes current row).  
**Rationale:** Attack traffic often clusters at merchants with higher recent CNP attempts lacking strong 3DS authentication.

```python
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
```

#### 8. `pan_decline_rate_7d_cnp_threeds_none_failed` — rolling
**Description:** For CNP (entry_mode in {ecom,moto}) with threeds_status in {none, failed}, compute cardholder (pan_hash) prior 7-day decline rate (#declined/#auths) using past-only window.  
**Rationale:** Weak/absent 3DS in CNP combined with elevated prior declines on the same card can indicate repeated failed attempts and higher fraud risk.

```python
# auto-generated wrapper for feature: pan_decline_rate_7d_cnp_threeds_none_failed
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'pan_decline_rate_7d_cnp_threeds_none_failed'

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
work = df[['ts','pan_hash','entry_mode','threeds_status','auth_decision']].copy()
work['ts'] = pd.to_datetime(work['ts'], utc=True)
work['is_cnp'] = work['entry_mode'].isin(['ecom','moto'])
work['is_3ds_weak'] = work['threeds_status'].isin(['none','failed'])
mask = work['is_cnp'] & work['is_3ds_weak']
work['is_declined'] = (work['auth_decision'] == 'declined').astype(int)

work_sorted = work.sort_values('ts')
out = pd.Series(index=work_sorted.index, dtype='float64')

for pan, g in work_sorted.groupby('pan_hash', sort=False):
    g = g.sort_values('ts')
    g2 = g.set_index('ts')
    denom = g2['is_declined'].rolling('7D', closed='left').count()
    num = g2['is_declined'].rolling('7D', closed='left').sum()
    rate = num / denom
    rate.index = g.index
    out.loc[g.index] = rate.values

out = out.reindex(work.index)
out = out.where(mask, other=pd.NA)

save(out.reindex(idx))
```

#### 9. `pan_decline_rate_30d_cnp_weak_cvv_avs` — rolling
**Description:** For CNP (entry_mode in {ecom,moto}) transactions with weak CVV/AVS (cvv_result or avs_result in {mismatch, notprovided}), compute cardholder (pan_hash) prior 30-day decline rate (#declined / #auths) using past-only window.  
**Rationale:** Card testing/low-quality CNP auths often show weak verification signals and elevated recent declines for the same cardholder.

```python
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
```

#### 10. `pan_velocity_24h_count` — rolling
**Description:** Cardholder (pan_hash) auth attempt count in the prior 24 hours (past-only window, excludes current).  
**Rationale:** Daily window velocity captures sustained abnormal activity on a cardholder.

```python
# auto-generated wrapper for feature: pan_velocity_24h_count
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'pan_velocity_24h_count'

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
work = df[['ts','pan_hash']].copy()
work['ts'] = pd.to_datetime(work['ts'], utc=True)
work_sorted = work.sort_values('ts')

out = pd.Series(index=work_sorted.index, dtype='float64')
for pan, g in work_sorted.groupby('pan_hash', sort=False):
    g = g.sort_values('ts')
    g2 = g.set_index('ts')
    cnt = pd.Series(1.0, index=g2.index).rolling('24h', closed='left').sum()
    cnt.index = g.index
    out.loc[g.index] = cnt.values

out = out.reindex(work.index)
save(out.reindex(idx))
```

#### 11. `pan_amt_gt_pan_median_90d` — rolling
**Description:** Indicator that amount_usd exceeds the cardholder's (pan_hash) prior 90-day median amount_usd (past-only).  
**Rationale:** Testing/cashout interactions often involve both high velocity and amounts higher than the card’s usual purchase size.

```python
# auto-generated wrapper for feature: pan_amt_gt_pan_median_90d
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'pan_amt_gt_pan_median_90d'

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
work = df[['ts','pan_hash','amount_usd']].copy()
work['ts'] = pd.to_datetime(work['ts'], utc=True)
work_sorted = work.sort_values('ts')

out = pd.Series(index=work_sorted.index, dtype='float64')

for pan, g in work_sorted.groupby('pan_hash', sort=False):
    g = g.sort_values('ts')
    g2 = g.set_index('ts')
    med = g2['amount_usd'].rolling('90D', closed='left').median()
    flag = (g2['amount_usd'] > med).astype('float64')
    # if no history, set NaN
    flag = flag.where(med.notna(), other=pd.NA)
    flag.index = g.index
    out.loc[g.index] = flag.values

out = out.reindex(work.index)
save(out.reindex(idx))
```

## Rejected features
- `pan_velocity_1h` (rolling) — Cardholder (pan_hash) auth attempt count in the prior 1 hour (past-only window, excludes current).
- `pan_velocity_1h_count` (rolling) — Cardholder (pan_hash) auth attempt count in the prior 1 hour (past-only window, excludes current).

## Findings & traces
- _understander/summary_ — - **Objective (decision-time fraud):** For each **authorization** (`auth`, grain = *one row per authorization request*), decide **approve vs decline** within ~2 seconds, using only information available at/ before **`auth.ts`**.
- **Candidate target:** `fraudulent_authorization` (binary per `auth_id
- _hypothesiser/summary_ — ## Recorded top-level hypotheses (data-grounded)

1) **High-risk CNP authentication signals**  
**Statement:** Fraudulent authorizations are more likely for e-commerce/MOTO transactions with weak authentication outcomes such as CVV/AVS mismatch or 3DS failed/absent status.  
**Rationale:** In the au
- _decomposer/warning_ — Forbidden columns provided by user (auth.issuer_score and several fraud.* fields) are not flagged as leaky by kg_is_leaky(label_leakage), but will still be treated as forbidden per instructions and avoided in sub-hypotheses.
- _decomposer/summary_ — | parent_hypothesis | sub-hyp | families |
|---|---|---|
| High-risk CNP authentication signals | CNP weak CVV/AVS signals (CNP entry_mode with CVV/AVS mismatch/notprovided → higher fraud; leverage **decline_rate** template on cardholder prior 30d) | decline_rate |
| High-risk CNP authentication sig
- _coder/note_ — Dataset has timestamp column `ts` (UTC). Plan says time_column none, but to implement velocity/rolling features we will use `ts` and strictly use past-only windows (closed='left'). device_id and ip_country have ~40% missing; features will return 0/NaN appropriately.
- _coder/warning_ — Pandas warns Timedelta string '7d' deprecated in this env; used in device_pan_fanout_7d. Feature computed correctly but future-proofing would use '7D'.
- _critic/rejection_ — REJECT pan_velocity_1h_count: Nearly all values are NaN (99.66% missing) and the non-missing series is constant (all 1.0). This is effectively unusable and likely indicates a windowing/implementation issue for this dataset.
- _critic/warning_ — pan_velocity_6h_count: Extremely sparse (98.24% NaN) with very low support (only values 1-2). Likely low utility; verify whether windowing is correct and whether NaNs should be 0 when no prior events exist.
- _critic/warning_ — pan_velocity_24h_count: Very high missingness (92.98% NaN) and only values 1-2 when present. Likely low utility; consider whether NaNs should be 0 for no prior events.
- _critic/warning_ — pan_velocity_24h_top_decile_x_amt_gt_median90d: Very high missingness (92.98% NaN), inherited from pan_velocity_24h_count. Also note potential look-ahead/target leakage risk if the 'top decile' threshold was computed using the full dataset including evaluation periods; ensure threshold is computed w
- _critic/warning_ — pan_decline_rate_7d_cnp_threeds_none_failed: Very high missingness (87.40% NaN). Likely because the segment condition rarely holds or insufficient history; confirm intended NaN semantics vs 0/undefined.
- _critic/warning_ — pan_decline_rate_30d_cnp_weak_cvv_avs: Very high missingness (84.50% NaN). Likely segment is rare; confirm NaN semantics.
- _critic/warning_ — merchant_velocity_7d_cnp_threeds_none_failed: High missingness (67.28% NaN). Consider filling missing with 0 (no prior attempts) if appropriate; otherwise confirm that NaN means 'segment not applicable'.
- _critic/warning_ — pan_amount_zscore_30d: High missingness (55.68% NaN) and extreme values (min -2786, max 6227). This often indicates near-zero historical std; confirm std floor/regularization to avoid blow-ups.
- _critic/warning_ — pan_amount_zscore_90d: Substantial missingness (46.04% NaN) and extreme values (min -2786, max 6227). Check handling of tiny std (add epsilon / clip z-scores).
