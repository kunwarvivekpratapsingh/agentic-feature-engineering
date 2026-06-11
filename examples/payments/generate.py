"""Generate a small but realistic synthetic payments dataset family.

Produces 7 parquet files in examples/payments/data/:
  auth_transactions, fraud_labels, clearing_records, settlement_records,
  chargebacks, merchants, devices

Run once:  python examples/payments/generate.py
"""
from __future__ import annotations

import os
import random
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent / "data"
OUT.mkdir(parents=True, exist_ok=True)

SEED = 7
random.seed(SEED)
np.random.seed(SEED)

# ---- scale knobs (kept small so the demo runs fast) ----
N_AUTHS       = 5_000
N_MERCHANTS   = 150
N_CARDHOLDERS = 1_200
N_DEVICES     = 900
DAYS          = 60
FRAUD_RATE    = 0.012   # 1.2% — realistic CNP rate

START = datetime(2026, 1, 1, tzinfo=timezone.utc)

BRANDS   = ["visa", "mc", "amex", "disc"]
PRODUCTS = ["debit", "credit", "prepaid", "commercial"]
COUNTRIES = ["US", "GB", "DE", "FR", "IN", "BR", "JP", "MX", "CA", "ES"]
ENTRY    = ["chip", "contactless", "swipe", "manual", "ecom", "moto"]
CVV      = ["match", "nomatch", "notprovided"]
AVS      = ["match", "partial", "nomatch", "notprovided"]
THREEDS  = ["frictionless", "challenge", "attempted", "failed", "none"]

# MCCs with rough risk tiers — matches the ontology
MCC_HIGH = [5967, 6051, 7995, 4829, 5816]
MCC_MED  = [5944, 5732, 5912, 5411, 4511]
MCC_LOW  = [5812, 5814, 5499, 5942, 5311, 5651, 5621, 5995, 4900, 5300]
ALL_MCC  = MCC_HIGH + MCC_MED + MCC_LOW

FRAUD_TYPES = ["cnp_stolen", "lost_card", "ato", "identity", "friendly", "cardholder_dispute"]
REPORTERS   = ["cardholder", "network", "aml", "merchant"]


def _uuid() -> str:
    return uuid.uuid4().hex


def _pick(seq, k=None, weights=None):
    if weights is None:
        return random.choice(seq) if k is None else random.choices(seq, k=k)
    return random.choices(seq, weights=weights, k=(k or 1))[0]


# ---------------- merchants ----------------
def gen_merchants() -> pd.DataFrame:
    rows = []
    for _ in range(N_MERCHANTS):
        mcc = random.choice(ALL_MCC)
        risk = ("high" if mcc in MCC_HIGH else
                "med"  if mcc in MCC_MED  else "low")
        rows.append({
            "merchant_id": f"M{_uuid()[:10]}",
            "name": f"merchant_{_uuid()[:6]}",
            "mcc": mcc,
            "country": _pick(COUNTRIES),
            "risk_tier": risk,
            "onboarded_at": START - timedelta(days=random.randint(30, 800)),
        })
    return pd.DataFrame(rows)


# ---------------- devices ----------------
def gen_devices() -> pd.DataFrame:
    rows = []
    for _ in range(N_DEVICES):
        rows.append({
            "device_id": f"D{_uuid()[:12]}",
            "first_seen": START - timedelta(days=random.randint(1, 400)),
            "device_type": _pick(["mobile", "desktop", "tablet"]),
            "is_emulator": random.random() < 0.04,
            "n_distinct_pans": int(np.random.poisson(1.3)) + 1,
        })
    return pd.DataFrame(rows)


# ---------------- auth transactions ----------------
def gen_auths(merchants: pd.DataFrame, devices: pd.DataFrame) -> pd.DataFrame:
    cardholders = [f"PAN_{_uuid()[:14]}" for _ in range(N_CARDHOLDERS)]
    # heavy-tail merchant popularity
    merch_w = np.random.zipf(1.5, len(merchants)).astype(float)
    merch_w = merch_w / merch_w.sum()
    dev_w = np.random.zipf(1.4, len(devices)).astype(float)
    dev_w = dev_w / dev_w.sum()

    rows = []
    for i in range(N_AUTHS):
        ts = START + timedelta(seconds=random.randint(0, DAYS * 86400))
        pan = random.choice(cardholders)
        merchant = merchants.sample(1, weights=merch_w).iloc[0]
        entry = _pick(ENTRY, weights=[18, 14, 6, 3, 50, 9])
        is_cnp = entry in {"ecom", "moto"}
        device = devices.sample(1, weights=dev_w).iloc[0] if is_cnp else None
        amount = float(np.round(np.random.lognormal(mean=3.6, sigma=1.1), 2))
        rows.append({
            "auth_id": _uuid(),
            "ts": ts,
            "pan_hash": pan,
            "card_bin": int(random.randint(400000, 559999)),
            "card_brand": _pick(BRANDS, weights=[60, 30, 7, 3]),
            "card_product": _pick(PRODUCTS, weights=[55, 35, 8, 2]),
            "card_country": _pick(COUNTRIES, weights=[40, 12, 10, 8, 8, 5, 5, 5, 4, 3]),
            "card_funding_type": _pick(["personal", "business"], weights=[85, 15]),
            "merchant_id": merchant["merchant_id"],
            "mcc": int(merchant["mcc"]),
            "merchant_country": merchant["country"],
            "terminal_id": f"T{_uuid()[:8]}",
            "entry_mode": entry,
            "pos_condition_code": int(random.choice([0, 1, 2, 5, 6])),
            "amount": amount,
            "currency": _pick(["USD", "EUR", "GBP", "INR"], weights=[60, 20, 12, 8]),
            "amount_usd": amount,  # simplified
            "cvv_result": _pick(CVV, weights=[70, 5, 25]) if is_cnp else "notprovided",
            "avs_result": _pick(AVS, weights=[65, 10, 8, 17]) if is_cnp else "notprovided",
            "threeds_status": _pick(THREEDS, weights=[20, 15, 10, 5, 50]) if is_cnp else "none",
            "device_id": device["device_id"] if device is not None else None,
            "ip_country": _pick(COUNTRIES) if is_cnp else None,
            "acquirer_id": f"A{random.randint(100, 199)}",
            "network": _pick(BRANDS, weights=[60, 30, 7, 3]),
            "auth_decision": _pick(["approved", "declined", "referred"],
                                   weights=[88, 11, 1]),
            "decline_reason_code": (random.choice([5, 14, 41, 43, 51, 54, 57, 65, 91])
                                    if random.random() < 0.12 else None),
            "response_time_ms": int(np.random.gamma(shape=2.0, scale=80)),
            # issuer_score is a LEAKAGE column — internal model output
            "issuer_score": float(np.clip(np.random.beta(2, 30), 0, 1)),
        })
    df = pd.DataFrame(rows).sort_values("ts").reset_index(drop=True)
    return df


# ---------------- fraud labels ----------------
def gen_fraud_labels(auths: pd.DataFrame) -> pd.DataFrame:
    # Inject extra fraud signal so the demo has something to find:
    #   - high-risk MCCs are 6x more likely
    #   - ecom + nomatch cvv is 4x more likely
    #   - high issuer_score is 3x more likely
    base = FRAUD_RATE
    p = np.full(len(auths), base)
    p += (auths["mcc"].isin(MCC_HIGH).astype(float) * base * 5)
    p += ((auths["entry_mode"] == "ecom") & (auths["cvv_result"] == "nomatch")).astype(float) * base * 3
    p += (auths["issuer_score"] > 0.3).astype(float) * base * 2
    p = np.clip(p, 0, 0.9)
    is_fraud = np.random.random(len(auths)) < p
    fraud_auths = auths[is_fraud].copy()

    rows = []
    for _, a in fraud_auths.iterrows():
        # Labels arrive 3-45 days late
        lag = timedelta(days=random.randint(3, 45),
                        hours=random.randint(0, 23))
        rows.append({
            "label_id": _uuid(),
            "auth_id": a["auth_id"],
            "confirmed_at": a["ts"] + lag,
            "fraud_type": _pick(FRAUD_TYPES, weights=[40, 10, 20, 10, 15, 5]),
            "reported_by": _pick(REPORTERS, weights=[60, 20, 15, 5]),
            "loss_amount_usd": float(a["amount_usd"]) if random.random() < 0.85 else None,
            "recovery_status": _pick(["none", "partial", "full"], weights=[70, 20, 10]),
        })
    return pd.DataFrame(rows)


# ---------------- clearing records ----------------
def gen_clearing(auths: pd.DataFrame) -> pd.DataFrame:
    # ~92% of approved auths clear within 0-2 days
    approved = auths[auths["auth_decision"] == "approved"]
    mask = np.random.random(len(approved)) < 0.92
    cleared = approved[mask]
    rows = []
    batch_counter = 0
    for _, a in cleared.iterrows():
        if random.random() < 0.4:  # new batch
            batch_counter += 1
        lag = timedelta(hours=random.randint(2, 48))
        # presentment amount may differ slightly (tip, partial capture)
        pres_amount = float(a["amount"]) * (1.0 + (random.random() - 0.5) * 0.05)
        rows.append({
            "clearing_id": _uuid(),
            "auth_id": a["auth_id"],
            "presentment_ts": a["ts"] + lag,
            "presentment_amount": round(pres_amount, 2),
            "fx_rate": 1.0 if a["currency"] == "USD" else round(0.85 + random.random() * 0.5, 4),
            "batch_id": f"B{batch_counter:06d}",
            "arn": _uuid()[:23].upper(),
            "processing_code": f"00{random.randint(1000, 9999)}",
        })
    return pd.DataFrame(rows)


# ---------------- settlement records ----------------
def gen_settlement(clearing: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, c in clearing.iterrows():
        lag = timedelta(days=random.randint(1, 3))
        sd = (c["presentment_ts"] + lag).date()
        interchange = round(c["presentment_amount"] * 0.018, 2)
        scheme = round(c["presentment_amount"] * 0.0015, 2)
        net = round(c["presentment_amount"] - interchange - scheme, 2)
        rows.append({
            "settlement_id": _uuid(),
            "batch_id": c["batch_id"],
            "clearing_id": c["clearing_id"],
            "settlement_date": sd,
            "gross_amount": c["presentment_amount"],
            "interchange_fee": interchange,
            "scheme_fee": scheme,
            "net_to_merchant": net,
            "funding_status": _pick(["funded", "pending", "reversed"], weights=[93, 5, 2]),
        })
    return pd.DataFrame(rows)


# ---------------- chargebacks ----------------
def gen_chargebacks(auths: pd.DataFrame, fraud: pd.DataFrame) -> pd.DataFrame:
    # ~70% of confirmed fraud results in a chargeback; plus some non-fraud disputes
    fraud_ids = set(fraud["auth_id"])
    rows = []
    for _, a in auths.iterrows():
        is_f = a["auth_id"] in fraud_ids
        prob = 0.70 if is_f else 0.002
        if random.random() < prob:
            lag = timedelta(days=random.randint(5, 120))
            rows.append({
                "chargeback_id": _uuid(),
                "auth_id": a["auth_id"],
                "reason_code": _pick(["4837", "4855", "10.4", "11.3", "13.1"]),
                "initiated_at": a["ts"] + lag,
                "disputed_amount": float(a["amount_usd"]),
                "represented": random.random() < 0.45,
                "final_liability": _pick(["issuer", "merchant", "split"],
                                         weights=[35, 55, 10]),
            })
    return pd.DataFrame(rows)


# ---------------- main ----------------
def main() -> None:
    print("Generating merchants…")
    merchants = gen_merchants()
    print(f"  → {len(merchants)} merchants")

    print("Generating devices…")
    devices = gen_devices()
    print(f"  → {len(devices)} devices")

    print(f"Generating {N_AUTHS} auth transactions…")
    auths = gen_auths(merchants, devices)
    print(f"  → {len(auths)} auths (approve rate "
          f"{(auths['auth_decision']=='approved').mean():.1%})")

    print("Generating fraud labels…")
    fraud = gen_fraud_labels(auths)
    print(f"  → {len(fraud)} fraud labels ({len(fraud)/len(auths):.2%})")

    print("Generating clearing…")
    clearing = gen_clearing(auths)
    print(f"  → {len(clearing)} clearing records")

    print("Generating settlement…")
    settlement = gen_settlement(clearing)
    print(f"  → {len(settlement)} settlement records")

    print("Generating chargebacks…")
    chargebacks = gen_chargebacks(auths, fraud)
    print(f"  → {len(chargebacks)} chargebacks")

    for name, df in [
        ("auth_transactions", auths),
        ("fraud_labels", fraud),
        ("clearing_records", clearing),
        ("settlement_records", settlement),
        ("chargebacks", chargebacks),
        ("merchants", merchants),
        ("devices", devices),
    ]:
        path = OUT / f"{name}.parquet"
        df.to_parquet(path, index=False)
        print(f"  wrote {path}  ({len(df):>6} rows, {path.stat().st_size//1024} KB)")


if __name__ == "__main__":
    main()
