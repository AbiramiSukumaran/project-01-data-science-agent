#!/usr/bin/env python3
"""Deterministic synthetic dataset generator for AuraRetail (Project 1–5 Series).

Generates realistic omnichannel retail tables using ONLY the Python standard
library (zero external dependencies) so anyone can run it locally or in Cloud
Shell before loading into BigQuery.

Intentional real-world data engineering & semantic challenges baked in:
  1. Missing values (~4% NULL in age_band, ~6% NULL in csat_score) -> tests DSA cleaning.
  2. Outliers (~0.5% extreme order amounts & 0.3% negative return glitches) -> tests EDA.
  3. Imbalanced binary churn target (~21% churned) -> tests stratified splits / AUTO_CLASS_WEIGHTS.
  4. Cryptic legacy columns (`cust_tier_cd` = 1/2/3, `rev_adj_flg` = 'Y'/'N', `chnl_src_id`)
     with NO table descriptions yet -> intentionally demonstrates the "Semantic Gap" solved
     in Project 2 (Google Cloud Knowledge Catalog & Context Sets)!
  5. Separate CSV (`sample_marketing_campaigns.csv`) -> tests DSA CSV upload (`+` / Upload).
"""

from __future__ import annotations

import argparse
import csv
import math
import random
from datetime import date, datetime, timedelta
from pathlib import Path

REGIONS = ["North America", "Europe", "APAC", "LATAM"]
REGION_WEIGHTS = [0.42, 0.28, 0.20, 0.10]
AGE_BANDS = ["18-24", "25-34", "35-44", "45-54", "55+"]
CHANNELS = ["WEB", "MOBILE_APP", "STORE_POS", "PARTNER_MKT"]
CATEGORIES = ["Apparel", "Electronics", "Home_Living", "Beauty", "Footwear", "Accessories"]
TICKET_CATEGORIES = ["Refund_Delay", "Damaged_Item", "Billing_Dispute", "Sizing_Exchange", "Delivery_Lost"]
EVENT_TYPES = ["page_view", "product_view", "add_to_cart", "checkout_start", "wishlist_add", "search"]


def weighted_choice(rng: random.Random, items: list[str], weights: list[float]) -> str:
    return rng.choices(items, weights=weights, k=1)[0]


def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-max(-20.0, min(20.0, x))))


def generate_dataset(output_dir: Path, n_customers: int, seed: int, sample_csv_path: Path) -> None:
    rng = random.Random(seed)
    output_dir.mkdir(parents=True, exist_ok=True)

    anchor_date = date(2026, 10, 31)
    start_date = anchor_date - timedelta(days=365)

    # ------------------------------------------------------------------
    # 1. Marketing Campaigns (Small CSV for DSA local Upload workflow)
    # ------------------------------------------------------------------
    campaigns = [
        ("CMP-001", "Spring_VIP_Winback", "Email", "2026-03-01", "2026-04-15", 15.0, 48000.0, "1"),
        ("CMP-002", "App_Push_Flash20", "Mobile_Push", "2026-04-10", "2026-05-05", 20.0, 62000.0, "2"),
        ("CMP-003", "Summer_Loyalty_Boost", "Omnichannel", "2026-06-01", "2026-07-31", 10.0, 95000.0, "1"),
        ("CMP-004", "BackToSchool_Bundle", "Paid_Social", "2026-08-01", "2026-09-15", 12.5, 74000.0, "3"),
        ("CMP-005", "Q4_Early_Retention", "Email", "2026-09-20", "2026-10-30", 18.0, 81000.0, "2"),
        ("CMP-006", "Dormant_Cart_Rescue", "SMS", "2026-07-15", "2026-10-25", 25.0, 39000.0, "3"),
    ]
    sample_csv_path.parent.mkdir(parents=True, exist_ok=True)
    with sample_csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "campaign_id",
            "campaign_name",
            "channel",
            "start_date",
            "end_date",
            "discount_pct",
            "spend_usd",
            "target_tier_cd",
        ])
        writer.writerows(campaigns)

    # ------------------------------------------------------------------
    # 2. Customers, Orders, Support Tickets, Web Events
    # ------------------------------------------------------------------
    customers_rows = []
    orders_rows = []
    tickets_rows = []
    events_rows = []

    order_seq = 1
    ticket_seq = 1
    event_seq = 1

    for idx in range(1, n_customers + 1):
        customer_id = f"CUST-{idx:06d}"
        region = weighted_choice(rng, REGIONS, REGION_WEIGHTS)
        # Cryptic column `cust_tier_cd`: 1 = Enterprise VIP, 2 = Gold, 3 = Standard
        cust_tier_cd = rng.choices([1, 2, 3], weights=[0.18, 0.34, 0.48], k=1)[0]
        signup_offset = rng.randint(60, 1100)
        signup_date = anchor_date - timedelta(days=signup_offset)
        tenure_days = (anchor_date - signup_date).days

        # Intentional ~4% missing values in age_band
        age_band = "" if rng.random() < 0.04 else rng.choice(AGE_BANDS)
        primary_channel = weighted_choice(rng, CHANNELS, [0.40, 0.35, 0.15, 0.10])
        email_opt_in = 1 if rng.random() < 0.72 else 0
        campaign_id = rng.choice(campaigns)[0] if rng.random() < 0.58 else ""

        # Latent customer engagement factor
        tier_loyalty_bonus = {1: 0.7, 2: 0.25, 3: -0.2}[cust_tier_cd]
        latent_health = rng.gauss(0.0, 1.0) + tier_loyalty_bonus

        # Order frequency driven by latent_health
        n_orders = max(1, int(round(rng.expovariate(1.0 / (5.5 + max(-3.0, latent_health * 2.5))))))
        n_orders = min(n_orders, 28)

        # Support friction (negatively correlated with latent_health)
        ticket_rate = max(0.08, 1.4 - 0.55 * latent_health)
        n_tickets = min(8, int(rng.expovariate(1.0 / ticket_rate)) if rng.random() < 0.55 else 0)

        # Web engagement sessions in last 90 days
        n_events = max(1, min(40, int(round(8 + latent_health * 4.5 + rng.gauss(0, 3)))))

        # Generate Orders
        last_order_date = start_date
        total_spend = 0.0
        n_returns = 0
        for _ in range(n_orders):
            # Healthier customers ordered more recently
            if latent_health < -0.5:
                days_ago = rng.randint(45, 355)
            else:
                days_ago = rng.randint(1, 320)
            o_date = anchor_date - timedelta(days=days_ago)
            if o_date > last_order_date:
                last_order_date = o_date

            category = rng.choice(CATEGORIES)
            base_price = {
                "Apparel": 75.0,
                "Electronics": 240.0,
                "Home_Living": 135.0,
                "Beauty": 52.0,
                "Footwear": 110.0,
                "Accessories": 48.0,
            }[category]
            tier_mult = {1: 1.45, 2: 1.12, 3: 0.90}[cust_tier_cd]
            qty = rng.choices([1, 2, 3, 4], weights=[0.55, 0.27, 0.12, 0.06], k=1)[0]
            gross_amount = round(max(12.0, rng.gauss(base_price * tier_mult, base_price * 0.25)) * qty, 2)

            # Intentional ~0.5% extreme B2B/bulk outliers
            if rng.random() < 0.005:
                gross_amount = round(gross_amount * rng.uniform(8.0, 14.0), 2)

            # Cryptic `rev_adj_flg`: 'Y' means order was returned/adjusted/chargeback!
            is_adjusted = rng.random() < (0.16 if latent_health < 0 else 0.07)
            rev_adj_flg = "Y" if is_adjusted else "N"
            if is_adjusted:
                n_returns += 1

            # Intentional ~0.3% negative data-entry glitch
            if rng.random() < 0.003:
                gross_amount = -abs(gross_amount)

            discount_usd = round(gross_amount * rng.choice([0.0, 0.0, 0.05, 0.10, 0.15]), 2) if gross_amount > 0 else 0.0
            net_amount = round(gross_amount - discount_usd, 2)
            if rev_adj_flg == "N" and net_amount > 0:
                total_spend += net_amount

            orders_rows.append([
                f"ORD-{order_seq:07d}",
                customer_id,
                o_date.isoformat(),
                region,
                category,
                qty,
                gross_amount,
                discount_usd,
                net_amount,
                rev_adj_flg,
                primary_channel,
            ])
            order_seq += 1

        # Generate Support Tickets
        unresolved_tickets = 0
        csat_scores = []
        for _ in range(n_tickets):
            t_date = anchor_date - timedelta(days=rng.randint(2, 240))
            t_cat = rng.choice(TICKET_CATEGORIES)
            resolution_hours = round(max(1.0, rng.gauss(28.0 - latent_health * 8.0, 14.0)), 1)
            escalated = 1 if (resolution_hours > 42 or rng.random() < 0.15) else 0
            if escalated:
                unresolved_tickets += 1
            # Intentional ~6% NULL in csat_score
            if rng.random() < 0.06:
                csat_str = ""
            else:
                raw_csat = int(round(max(1, min(5, 3.8 + latent_health * 0.7 - escalated * 1.4 + rng.gauss(0, 0.6)))))
                csat_scores.append(raw_csat)
                csat_str = str(raw_csat)

            tickets_rows.append([
                f"TKT-{ticket_seq:07d}",
                customer_id,
                t_date.isoformat(),
                t_cat,
                resolution_hours,
                escalated,
                csat_str,
            ])
            ticket_seq += 1

        # Generate Web Engagement Events (Last 90 Days)
        for _ in range(n_events):
            e_dt = datetime(2026, 10, 31, rng.randint(0, 23), rng.randint(0, 59), rng.randint(0, 59)) - timedelta(
                days=rng.randint(0, 89)
            )
            e_type = weighted_choice(rng, EVENT_TYPES, [0.34, 0.28, 0.14, 0.08, 0.06, 0.10])
            session_sec = max(8, int(rng.gauss(210 + latent_health * 45, 95)))
            device_type = rng.choices(["mobile", "desktop", "tablet"], weights=[0.58, 0.34, 0.08], k=1)[0]
            events_rows.append([
                f"EVT-{event_seq:08d}",
                customer_id,
                e_dt.isoformat(),
                e_type,
                session_sec,
                device_type,
            ])
            event_seq += 1

        # Compute realistic churn label (~20–24% positive rate) from true drivers
        recency_days = (anchor_date - last_order_date).days
        avg_csat = (sum(csat_scores) / len(csat_scores)) if csat_scores else 3.5
        return_ratio = n_returns / max(1, n_orders)
        churn_logit = (
            -2.15
            + 0.015 * (recency_days - 60)
            + 0.65 * unresolved_tickets
            + 0.30 * n_tickets
            - 0.55 * (avg_csat - 3.5)
            + 1.60 * return_ratio
            - 0.07 * n_events
            - 0.0004 * total_spend
            - 0.35 * email_opt_in
            + rng.gauss(0.0, 0.45)
        )
        churn_prob = sigmoid(churn_logit)
        churned = 1 if rng.random() < churn_prob else 0

        # Cryptic `chnl_src_id` (10=Organic, 20=Paid, 30=Referral, 40=Partner)
        chnl_src_id = rng.choice([10, 20, 30, 40])

        customers_rows.append([
            customer_id,
            signup_date.isoformat(),
            tenure_days,
            region,
            age_band,
            cust_tier_cd,
            primary_channel,
            chnl_src_id,
            email_opt_in,
            campaign_id,
            churned,
        ])

    def dump_csv(filename: str, header: list[str], rows: list[list]) -> Path:
        path = output_dir / filename
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(header)
            writer.writerows(rows)
        return path

    dump_csv(
        "customers.csv",
        [
            "customer_id",
            "signup_date",
            "tenure_days",
            "region",
            "age_band",
            "cust_tier_cd",
            "primary_channel",
            "chnl_src_id",
            "email_opt_in",
            "last_campaign_id",
            "churned",
        ],
        customers_rows,
    )
    dump_csv(
        "orders.csv",
        [
            "order_id",
            "customer_id",
            "order_date",
            "region",
            "product_category",
            "quantity",
            "gross_amount_usd",
            "discount_usd",
            "net_amount_usd",
            "rev_adj_flg",
            "order_channel",
        ],
        orders_rows,
    )
    dump_csv(
        "support_tickets.csv",
        [
            "ticket_id",
            "customer_id",
            "created_date",
            "issue_category",
            "resolution_hours",
            "is_escalated",
            "csat_score",
        ],
        tickets_rows,
    )
    dump_csv(
        "web_events.csv",
        [
            "event_id",
            "customer_id",
            "event_timestamp",
            "event_type",
            "session_duration_sec",
            "device_type",
        ],
        events_rows,
    )

    churn_rate = sum(r[-1] for r in customers_rows) / len(customers_rows)
    print(f"Generated AuraRetail synthetic dataset in {output_dir}:")
    print(f"  customers.csv       : {len(customers_rows):>8,} rows (churn rate = {churn_rate:.1%})")
    print(f"  orders.csv          : {len(orders_rows):>8,} rows")
    print(f"  support_tickets.csv : {len(tickets_rows):>8,} rows")
    print(f"  web_events.csv      : {len(events_rows):>8,} rows")
    print(f"  campaigns CSV       : {len(campaigns):>8,} rows -> {sample_csv_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate AuraRetail synthetic data for Project 1.")
    parser.add_argument("--customers", type=int, default=5000, help="Number of synthetic customers (default: 5000)")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducibility")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "generated",
        help="Directory for generated BigQuery staging CSVs",
    )
    parser.add_argument(
        "--campaigns-csv",
        type=Path,
        default=Path(__file__).resolve().parent / "sample_marketing_campaigns.csv",
        help="Path for the local marketing campaigns CSV uploaded to DSA",
    )
    args = parser.parse_args()
    generate_dataset(args.output_dir, args.customers, args.seed, args.campaigns_csv)


if __name__ == "__main__":
    main()
