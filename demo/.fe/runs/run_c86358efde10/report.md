# Feature Engineering Report — `run_c86358efde10`

_Generated: 2026-06-11T18:27:16.802431+00:00_  
_Model: `gpt-5.2`_  
_Task: `classification` | CV: `kfold` | Target: `Survived`_

## Run totals
- Features in ledger: **15**
- Retained / ranked: **15**
- Rejected (critic + redundancy): **0**
- Tokens used: **103,739**
- Cost: **$0.1875**

## Profile summary
> ## Dataset profile (tabular_titanic.csv)
> 
> - **Shape:** 60 rows × 9 columns  
> - **Target:** `Survived` (binary int: {0,1}); **task:** classification; **CV:** kfold; **time column:** none detected
> - **Columns & types**
>   - Numeric: `PassengerId` (int), `Pclass` (int), `Age` (float), `SibSp` (int), `Parch` (int), `Fare` (float), `Survived` (int)
>   - Categorical (string): `Sex` (2 levels), `Embarked` (3 levels)
> - **Missingness**
>   - `Age`: 15 missing (25.0%)
>   - All other columns: 0 missing
> 
> ## Deeper analyses (computed)
> 
> - **Target distribution:** 0 → 33 (55%), 1 → 27 (45%)
> - **Associations / simple signals**
>   - Survival rate by **Sex**: female **0.759** vs male **0.161**
>   - Survival rate by **Pclass**: 1 → 0.538, 2 → 0.727, 3 → 0.333
>   - **Numeric correlations with target (Pearson, on numeric cols):** strongest (by magnitude) include `SibSp` (-0.287) and `Pclass` (-0.219); others are small in this 60-row sample
> - **Missingness pattern check**
>   - `Age` missing rate by target: Survived=1 → 0.296 vs Survived=0 → 0.212
> - **Cardinality / potential IDs**
>   - `PassengerId` is unique (60/60) → ID-like
>   - No high-cardinality categoricals (`Sex`=2, `Embarked`=3)
> - **Datetime candidates:** none detected from object columns
> - **Leakage scan:** no perfect correlations with `Survived` beyond the target itself; no post-event timestamps present
> 
> ## Key summary (bullets)
> 
> - 60×9 Titanic-like tabular dataset; binary target is fairly balanced (45% positive).
> - Only notable missingness is `Age` (25%); missingness differs by class, so it may be informative and must be handled consistently within folds.
> - `Sex` shows very strong separation in this sample (female survival ~76% vs male ~16%).
> - `Pclass` also differentiates outcomes (class 2 highest survival here; class 3 lowest).
> - `PassengerId` is a unique identifier and may be harmful/noisy in small-sample k-fold settings.
> - Categorical columns are low-cardinality; no obvious datetime fields and no direct leakage columns detected.

## Plan
> ## Feature Plan
> 
> ### Aggregation
> 1. **family_size** — Total number of family members onboard computed as `sibsp + parch + 1`.  
>    **Rationale:** Family/group size often influences access to lifeboats and decision-making, impacting `survived`.
> 
> 2. **is_alone** — Binary flag for traveling alone (`family_size == 1`).  
>    **Rationale:** Solo travelers tend to have different survival odds than those in groups; often a strong Titanic baseline feature.
> 
> 3. **fare_per_person** — Per-capita fare computed as `fare / family_size` (guard against divide-by-zero).  
>    **Rationale:** Normalizes spending/wealth proxy by group size; wealth and cabin access correlate with survival.
> 
> ---
> 
> ### Lag
> 4. **(none)** — No lag features proposed because no `time_column` is present.  
>    **Rationale:** Lags are undefined without an ordering variable and can add noise or artifacts.
> 
> ---
> 
> ### Rolling
> 5. **(none)** — No rolling-window features proposed because no `time_column` is present.  
>    **Rationale:** Rolling statistics require a meaningful sequence and would be arbitrary here.
> 
> ---
> 
> ### Encoding
> 6. **sex_is_female** — Binary encoding of `sex` (female=1, male=0).  
>    **Rationale:** Profiler shows very strong separation by sex (female survival much higher), so a clean encoding is high-signal.
> 
> 7. **embarked_onehot** — One-hot encode `embarked` into `embarked_c`, `embarked_q`, `embarked_s`.  
>    **Rationale:** Embarkation port can proxy socio-economic status / route, which can affect `survived`.
> 
> 8. **pclass_onehot** — One-hot encode `pclass` into `pclass_1`, `pclass_2`, `pclass_3` (optionally keep numeric too).  
>    **Rationale:** Survival differs by passenger class; one-hot allows non-monotonic effects (notably class 2 highest in this sample).
> 
> ---
> 
> ### Interaction
> 9. **sex_x_pclass** — Interaction features between `sex_is_female` and `pclass` (e.g., female_in_pclass_1/2/3).  
>    **Rationale:** The effect of class on survival is typically very different for men vs women, capturing intersectional risk.
> 
> 10. **is_alone_x_sex** — Interaction between `is_alone` and `sex_is_female`.  
>     **Rationale:** Being alone may harm survival more for one sex than the other; captures conditional behavioral differences.
> 
> 11. **fare_x_pclass** — Interaction such as `fare * pclass` (or `log_fare * pclass`).  
>     **Rationale:** Fare meaning differs by class; within-class spending can further separate survival odds.
> 
> ---
> 
> ### Datetime
> 12. **(none)** — No datetime-part features proposed (no datetime columns).  
>     **Rationale:** Not applicable.
> 
> ---
> 
> ### Other
> 13. **age_missing** — Indicator that `age` is missing (`age_isnull`).  
>     **Rationale:** Profiler warns age missingness differs by target; this indicator can capture signal while keeping imputation honest within folds.
> 
> 14. **age_imputed** — Impute `age` using a training-fold statistic (median overall, or median by `sex` and/or `pclass`).  
>     **Rationale:** Reduces information loss from 25% missingness; fold-wise imputation avoids target leakage in k-fold.
> 
> 15. **age_band** — Bucketed age categories (e.g., child/teen/adult/senior) derived from `age_imputed`.  
>     **Rationale:** Survival effects vs age are non-linear; bands capture “children first” type thresholds better than raw age.
> 
> 16. **log_fare** — `log1p(fare)` transformation.  
>     **Rationale:** Fare is typically heavy-tailed; log transform stabilizes and often improves separability for survival.
> 
> 17. **ticket_companions_proxy** — Simple count proxy like `sibsp + parch` (excluding self), separate from `family_size`.  
>     **Rationale:** Distinguishes “has dependents/companions” intensity which can affect evacuation behavior.
> 
> 18. **drop_or_ignore_passenger_id** — Explicitly exclude `passengerid` from modeling (or only use as row index).  
>     **Rationale:** Profiler flags it as unique/ID-like; using it risks memorization and unstable k-fold performance on a 60-row sample.

## Ranked features
| Rank | Name | Family | Composite | MI | |corr| | Stability | Retained |
|---:|:---|:---|---:|---:|---:|---:|:---:|
| 1 | `sex_is_female` | encoding | 0.3926 | 0.1712 | 0.6000 | 0.7746 | ✅ |
| 2 | `is_alone_x_female` | interaction | 0.2580 | 0.0749 | 0.4372 | 0.5768 | ✅ |
| 3 | `pclass_3` | encoding | 0.2202 | 0.0560 | 0.2872 | 0.6510 | ✅ |
| 4 | `pclass_2` | encoding | 0.2104 | 0.1119 | 0.2641 | 0.5711 | ✅ |
| 5 | `female_in_pclass_1` | interaction | 0.2064 | 0.0595 | 0.3333 | 0.5653 | ✅ |
| 6 | `female_in_pclass_2` | interaction | 0.2035 | 0.0885 | 0.2974 | 0.4792 | ✅ |
| 7 | `female_in_pclass_3` | interaction | 0.1861 | 0.0000 | 0.2491 | 0.6780 | ✅ |
| 8 | `log_fare_x_pclass` | interaction | 0.1734 | 0.0434 | 0.2733 | 0.5082 | ✅ |
| 9 | `embarked_s` | encoding | 0.1727 | 0.0000 | 0.1826 | 0.7358 | ✅ |
| 10 | `is_alone` | aggregation | 0.1692 | 0.0354 | 0.1005 | 0.7577 | ✅ |
| 11 | `embarked_c` | encoding | 0.1599 | 0.0000 | 0.0967 | 0.7775 | ✅ |
| 12 | `family_size` | aggregation | 0.1457 | 0.0044 | 0.1762 | 0.6001 | ✅ |
| 13 | `fare_per_person` | aggregation | 0.1421 | 0.0747 | 0.1274 | 0.5239 | ✅ |
| 14 | `embarked_q` | encoding | 0.1281 | 0.0000 | 0.1380 | 0.5518 | ✅ |
| 15 | `pclass_1` | encoding | 0.1105 | 0.0000 | 0.0935 | 0.5524 | ✅ |

### Code & rationale
#### 1. `sex_is_female` — encoding
**Description:** Binary encoding of Sex: female=1, male=0 (unknown/missing -> NaN).  
**Rationale:** Sex is a highly predictive feature in Titanic survival; binary encoding is model-friendly.

```python
# auto-generated wrapper for feature: sex_is_female
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'sex_is_female'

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

sex = df.get('Sex')
sex_norm = sex.astype(str).str.strip().str.lower()
series = pd.Series(np.where(sex_norm == 'female', 1,
                            np.where(sex_norm == 'male', 0, np.nan)),
                   index=df.index, name='sex_is_female')
# keep as float to allow NaN if any unexpected values appear
save(series.astype('float64'))
```

#### 2. `is_alone_x_female` — interaction
**Description:** Interaction between is_alone and sex_is_female (1 if alone and female, else 0).  
**Rationale:** Being alone may have different survival impact by sex; captures conditional behavior.

```python
# auto-generated wrapper for feature: is_alone_x_female
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'is_alone_x_female'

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

sibsp = pd.to_numeric(df.get('SibSp'), errors='coerce').fillna(0)
parch = pd.to_numeric(df.get('Parch'), errors='coerce').fillna(0)
family_size = sibsp + parch + 1
is_alone = (family_size == 1)
sex = df.get('Sex').astype(str).str.strip().str.lower()
female = (sex == 'female')
series = (is_alone & female).astype('int8')
series = pd.Series(series.values, index=df.index, name='is_alone_x_female')
save(series)
```

#### 3. `pclass_3` — encoding
**Description:** One-hot indicator for Pclass == 3.  
**Rationale:** Passenger class is strongly associated with survival; one-hot allows non-monotonic effects.

```python
# auto-generated wrapper for feature: pclass_3
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'pclass_3'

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

pclass = pd.to_numeric(df.get('Pclass'), errors='coerce')
series = (pclass == 3).astype('int8')
series = pd.Series(series.values, index=df.index, name='pclass_3')
save(series)
```

#### 4. `pclass_2` — encoding
**Description:** One-hot indicator for Pclass == 2.  
**Rationale:** Passenger class is strongly associated with survival; one-hot allows non-monotonic effects.

```python
# auto-generated wrapper for feature: pclass_2
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'pclass_2'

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

pclass = pd.to_numeric(df.get('Pclass'), errors='coerce')
series = (pclass == 2).astype('int8')
series = pd.Series(series.values, index=df.index, name='pclass_2')
save(series)
```

#### 5. `female_in_pclass_1` — interaction
**Description:** Interaction: Sex is female AND Pclass == 1.  
**Rationale:** Captures intersectional survival differences by sex within class.

```python
# auto-generated wrapper for feature: female_in_pclass_1
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'female_in_pclass_1'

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

sex = df.get('Sex').astype(str).str.strip().str.lower()
female = (sex == 'female')
pclass = pd.to_numeric(df.get('Pclass'), errors='coerce')
series = (female & (pclass == 1)).astype('int8')
series = pd.Series(series.values, index=df.index, name='female_in_pclass_1')
save(series)
```

#### 6. `female_in_pclass_2` — interaction
**Description:** Interaction: Sex is female AND Pclass == 2.  
**Rationale:** Captures intersectional survival differences by sex within class.

```python
# auto-generated wrapper for feature: female_in_pclass_2
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'female_in_pclass_2'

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

sex = df.get('Sex').astype(str).str.strip().str.lower()
female = (sex == 'female')
pclass = pd.to_numeric(df.get('Pclass'), errors='coerce')
series = (female & (pclass == 2)).astype('int8')
series = pd.Series(series.values, index=df.index, name='female_in_pclass_2')
save(series)
```

#### 7. `female_in_pclass_3` — interaction
**Description:** Interaction: Sex is female AND Pclass == 3.  
**Rationale:** Captures intersectional survival differences by sex within class.

```python
# auto-generated wrapper for feature: female_in_pclass_3
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'female_in_pclass_3'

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

sex = df.get('Sex').astype(str).str.strip().str.lower()
female = (sex == 'female')
pclass = pd.to_numeric(df.get('Pclass'), errors='coerce')
series = (female & (pclass == 3)).astype('int8')
series = pd.Series(series.values, index=df.index, name='female_in_pclass_3')
save(series)
```

#### 8. `log_fare_x_pclass` — interaction
**Description:** Interaction: log1p(Fare) multiplied by Pclass (numeric).  
**Rationale:** Fare meaning differs by class; interaction can separate within-class wealth effects.

```python
# auto-generated wrapper for feature: log_fare_x_pclass
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'log_fare_x_pclass'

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

fare = pd.to_numeric(df.get('Fare'), errors='coerce')
log_fare = np.log1p(fare)
pclass = pd.to_numeric(df.get('Pclass'), errors='coerce')
series = log_fare * pclass
series = pd.Series(series.values, index=df.index, name='log_fare_x_pclass')
save(series)
```

#### 9. `embarked_s` — encoding
**Description:** One-hot indicator for Embarked == 'S'.  
**Rationale:** Embarkation port can proxy route and socio-economic differences affecting survival.

```python
# auto-generated wrapper for feature: embarked_s
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'embarked_s'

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

emb = df.get('Embarked').astype(str).str.strip().str.upper()
series = (emb == 'S').astype('int8')
series = pd.Series(series.values, index=df.index, name='embarked_s')
save(series)
```

#### 10. `is_alone` — aggregation
**Description:** Binary flag for traveling alone (family_size == 1).  
**Rationale:** Solo travelers often have different survival odds than those in groups.

```python
# auto-generated wrapper for feature: is_alone
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'is_alone'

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

sibsp = pd.to_numeric(df.get('SibSp'), errors='coerce').fillna(0)
parch = pd.to_numeric(df.get('Parch'), errors='coerce').fillna(0)
family_size = sibsp + parch + 1
series = (family_size == 1).astype('int8')
series = pd.Series(series.values, index=df.index, name='is_alone')
save(series)
```

#### 11. `embarked_c` — encoding
**Description:** One-hot indicator for Embarked == 'C'.  
**Rationale:** Embarkation port can proxy route and socio-economic differences affecting survival.

```python
# auto-generated wrapper for feature: embarked_c
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'embarked_c'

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

emb = df.get('Embarked').astype(str).str.strip().str.upper()
series = (emb == 'C').astype('int8')
series = pd.Series(series.values, index=df.index, name='embarked_c')
save(series)
```

#### 12. `family_size` — aggregation
**Description:** Total family/group size onboard computed as SibSp + Parch + 1.  
**Rationale:** Family/group size influences survival odds via group decision-making and boarding priority.

```python
# auto-generated wrapper for feature: family_size
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'family_size'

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

sibsp = pd.to_numeric(df.get('SibSp'), errors='coerce').fillna(0)
parch = pd.to_numeric(df.get('Parch'), errors='coerce').fillna(0)
series = (sibsp + parch + 1).astype('int64')
series = pd.Series(series.values, index=df.index, name='family_size')
save(series)
```

#### 13. `fare_per_person` — aggregation
**Description:** Per-capita fare computed as Fare / family_size (with safe division).  
**Rationale:** Normalizes fare (wealth proxy) by group size; can better reflect per-person resources.

```python
# auto-generated wrapper for feature: fare_per_person
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'fare_per_person'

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

fare = pd.to_numeric(df.get('Fare'), errors='coerce')
sibsp = pd.to_numeric(df.get('SibSp'), errors='coerce').fillna(0)
parch = pd.to_numeric(df.get('Parch'), errors='coerce').fillna(0)
family_size = (sibsp + parch + 1).astype(float)
# safety: family_size should be >=1, but guard anyway
family_size = family_size.mask(family_size <= 0, np.nan)
series = fare / family_size
series = pd.Series(series.values, index=df.index, name='fare_per_person')
save(series)
```

#### 14. `embarked_q` — encoding
**Description:** One-hot indicator for Embarked == 'Q'.  
**Rationale:** Embarkation port can proxy route and socio-economic differences affecting survival.

```python
# auto-generated wrapper for feature: embarked_q
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'embarked_q'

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

emb = df.get('Embarked').astype(str).str.strip().str.upper()
series = (emb == 'Q').astype('int8')
series = pd.Series(series.values, index=df.index, name='embarked_q')
save(series)
```

#### 15. `pclass_1` — encoding
**Description:** One-hot indicator for Pclass == 1.  
**Rationale:** Passenger class is strongly associated with survival; one-hot allows non-monotonic effects.

```python
# auto-generated wrapper for feature: pclass_1
import os, json, sys
import pandas as pd
import numpy as np

DATASET_PATH = os.environ["DATASET_PATH"]
OUTPUT_DIR = os.environ["OUTPUT_DIR"]
FEATURE_NAME = 'pclass_1'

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

pclass = pd.to_numeric(df.get('Pclass'), errors='coerce')
series = (pclass == 1).astype('int8')
series = pd.Series(series.values, index=df.index, name='pclass_1')
save(series)
```

## Findings & traces
- _profiler/insight_ — Binary target Survived is moderately balanced in this sample: 27 survived (45%) vs 33 not (55%).
- _profiler/insight_ — Strong separation by Sex in this sample: survival rate female 0.759 vs male 0.161 (crosstab: female 22/29 survived, male 5/31 survived).
- _profiler/warning_ — Age has substantial missingness (15/60 = 25%). Missingness differs by target (Survived=1: 29.6% missing vs Survived=0: 21.2%), so missingness itself may carry signal and needs consistent handling in CV.
- _profiler/warning_ — PassengerId is unique for every row (60/60) and is ID-like; it can act as noise or enable memorization in small-sample CV. Consider excluding or treating carefully downstream.
- _profiler/summary_ — ## Dataset profile (tabular_titanic.csv)

- **Shape:** 60 rows × 9 columns  
- **Target:** `Survived` (binary int: {0,1}); **task:** classification; **CV:** kfold; **time column:** none detected
- **Columns & types**
  - Numeric: `PassengerId` (int), `Pclass` (int), `Age` (float), `SibSp` (int), `Pa
- _planner/insight_ — Aggregation family: create family/group-size style aggregates (e.g., family_size, is_alone) and fare-per-person proxies to capture survival patterns tied to travelling group composition and ticket spending.
- _planner/insight_ — Lag family: no time column; lags are not applicable and will be skipped to avoid meaningless leakage-like artifacts.
- _planner/insight_ — Rolling family: no time column; rolling-window features are not applicable and will be skipped.
- _planner/insight_ — Encoding family: plan includes robust binary/one-hot encodings for Sex and Embarked, plus age_missing indicator to leverage informative missingness safely within k-fold CV.
- _planner/insight_ — Interaction family: plan emphasizes high-signal interactions with Sex and Pclass (noted strong separation) and with age bands/fare to model non-linear class/sex effects.
- _planner/insight_ — Datetime family: no datetime columns detected; no datetime-derived features proposed.
- _planner/warning_ — Other family: PassengerId is unique and ID-like; avoid using it as a predictive feature (or only use coarse transforms if needed) to reduce memorization risk in small-sample k-fold.
- _planner/summary_ — ## Feature Plan

### Aggregation
1. **family_size** — Total number of family members onboard computed as `sibsp + parch + 1`.  
   **Rationale:** Family/group size often influences access to lifeboats and decision-making, impacting `survived`.

2. **is_alone** — Binary flag for traveling alone (`fam
