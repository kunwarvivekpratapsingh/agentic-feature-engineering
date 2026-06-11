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
