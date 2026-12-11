"""Generate SYNTHETIC raw data with Faker and save it as CSV files.

The data is made messy on purpose, so the ETL pipeline has real cleaning
work to do: duplicate farmer IDs, inconsistent crop names, missing prices,
bad quantities, mixed date formats, duplicate sales and unknown farmers.

Run:  python seed.py
"""
import random
from datetime import date, timedelta

import pandas as pd
from faker import Faker

from config import RAW_DIR, get_logger

log = get_logger(__name__)
fake = Faker("en_IN")
Faker.seed(54)
random.seed(54)

N_FARMERS = 2500
N_BUYERS = 150
SALES_PER_MONTH = 5000
MONTHS = [(2026, 9), (2026, 10), (2026, 11)]
AS_OF = date(2026, 12, 10)  # "today" for payments, fixed so data repeats

VILLAGES = ["Lasalgaon", "Niphad", "Pimpalgaon", "Sinnar", "Yeola",
            "Dindori", "Chandwad", "Satana", "Igatpuri", "Malegaon"]
MANDIS = ["Lasalgaon APMC", "Pimpalgaon APMC", "Nashik APMC",
          "Sinnar APMC", "Yeola APMC", "Niphad APMC"]
BASE_PRICE = {"Onion": 18, "Tomato": 15, "Grapes": 60,
              "Pomegranate": 80, "Wheat": 26, "Soybean": 45}
# Messy spellings the ETL has to fix
CROP_VARIANTS = {
    "Onion": ["Onion", "onion", " ONION ", "Kanda"],
    "Tomato": ["Tomato", "tomato ", "Tamatar"],
    "Grapes": ["Grapes", "grapes", "Grape"],
    "Pomegranate": ["Pomegranate", "pomegranate", "Anar"],
    "Wheat": ["Wheat", "wheat", "Gehu"],
    "Soybean": ["Soybean", "soyabean", "Soya bean"],
}


def make_phone():
    return str(random.choice([7, 8, 9])) + "".join(
        random.choices("0123456789", k=9))


def unique_phones(n):
    phones = set()
    while len(phones) < n:
        phones.add(make_phone())
    return list(phones)


def make_farmers():
    phones = unique_phones(N_FARMERS)
    rows = [{"farmer_id": i + 1,
             "name": fake.name(),
             "phone": phones[i],
             "village": random.choice(VILLAGES)} for i in range(N_FARMERS)]
    df = pd.DataFrame(rows)
    # Dirty: 60 duplicated farmer IDs, some names in lower case with spaces
    dupes = df.sample(60, random_state=1)
    df = pd.concat([df, dupes], ignore_index=True)
    messy = df.sample(100, random_state=2).index
    df.loc[messy, "name"] = "  " + df.loc[messy, "name"].str.lower()
    return df


def make_buyers():
    phones = unique_phones(N_BUYERS)
    buyers = []
    for i in range(N_BUYERS):
        regular = random.random() < 0.4
        buyers.append({
            "buyer_id": i + 1,
            "name": fake.company(),
            "phone": phones[i],
            "buyer_type": random.choice(["Trader", "trader", "Retailer",
                                         "Exporter", "retailer "]),
            # hidden behaviour (not saved in the CSV)
            "months": MONTHS if regular else random.sample(
                MONTHS, random.randint(1, 2)),
            "weight": random.uniform(3, 6) if regular else random.uniform(
                0.5, 2),
            "on_time_prob": random.choice([0.95, 0.85, 0.7, 0.5, 0.3]),
        })
    return buyers


def make_sales(buyers):
    rows = []
    sale_id = 1
    for year, month in MONTHS:
        active = [b for b in buyers if (year, month) in b["months"]]
        weights = [b["weight"] for b in active]
        first = date(year, month, 1)
        days_in_month = ((first + timedelta(days=32)).replace(day=1)
                         - first).days
        for _ in range(SALES_PER_MONTH):
            buyer = random.choices(active, weights)[0]
            crop = random.choice(list(BASE_PRICE))
            sale_day = first + timedelta(days=random.randrange(days_in_month))
            due = sale_day + timedelta(days=7)
            # payment behaviour depends on the buyer
            if random.random() < buyer["on_time_prob"]:
                paid = sale_day + timedelta(days=random.randint(0, 7))
            elif random.random() < 0.8:
                paid = due + timedelta(days=random.randint(1, 30))
            else:
                paid = None
            if paid and paid > AS_OF:
                paid = None  # not paid yet
            rows.append({
                "sale_id": sale_id,
                "farmer_id": random.randint(1, N_FARMERS),
                "buyer_id": buyer["buyer_id"],
                "crop": random.choice(CROP_VARIANTS[crop]),
                "mandi": random.choice(MANDIS),
                "sale_date": sale_day.isoformat(),
                "quantity_kg": random.choice([50, 100, 200, 300, 500, 1000]),
                "price_per_kg": round(
                    BASE_PRICE[crop] * random.uniform(0.8, 1.2), 2),
                "due_date": due.isoformat(),
                "paid_date": paid.isoformat() if paid else "",
            })
            sale_id += 1
    df = pd.DataFrame(rows)
    # Dirty data on purpose
    n = len(df)
    df.loc[df.sample(int(n * 0.03), random_state=3).index,
           "price_per_kg"] = None                               # missing
    df.loc[df.sample(int(n * 0.01), random_state=4).index,
           "quantity_kg"] = -100                                # impossible
    idx = df.sample(int(n * 0.05), random_state=5).index        # dd-mm-yyyy
    df.loc[idx, "sale_date"] = pd.to_datetime(
        df.loc[idx, "sale_date"]).dt.strftime("%d-%m-%Y")
    idx = df.sample(int(n * 0.05), random_state=6).index
    df.loc[idx, "mandi"] = " " + df.loc[idx, "mandi"].str.lower()
    df.loc[df.sample(20, random_state=7).index, "farmer_id"] = 99999  # unknown
    df = pd.concat([df, df.sample(int(n * 0.01), random_state=8)],
                   ignore_index=True)                           # duplicates
    return df


def main():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    farmers = make_farmers()
    buyers = make_buyers()
    sales = make_sales(buyers)
    buyers_df = pd.DataFrame(buyers)[["buyer_id", "name", "phone",
                                      "buyer_type"]]
    farmers.to_csv(RAW_DIR / "farmers.csv", index=False)
    buyers_df.to_csv(RAW_DIR / "buyers.csv", index=False)
    sales.to_csv(RAW_DIR / "sales.csv", index=False)
    msg = (f"Seeded {len(farmers)} farmers, {len(buyers_df)} buyers, "
           f"{len(sales)} sales into {RAW_DIR}")
    log.info(msg)
    print(msg)


if __name__ == "__main__":
    main()
