-- Optional column descriptions for the cryptic AuraRetail columns.
-- Run this after Lab 1, or as part of Lab 2, when you want the meanings
-- visible in INFORMATION_SCHEMA. Lab 1 leaves them blank on purpose so
-- the semantic gap in Stage 6 is visible first.
-- Replace {{PROJECT_ID}} and {{BQ_DATASET}} the same way the other
-- sql files in this repo are templated.

ALTER TABLE `{{PROJECT_ID}}.{{BQ_DATASET}}.customers`
  ALTER COLUMN cust_tier_cd SET OPTIONS (
    description = 'Loyalty tier code, inversely coded: 1 = Enterprise VIP (highest), 2 = Gold, 3 = Standard. Cast to STRING for ML features.'
  ),
  ALTER COLUMN chnl_src_id SET OPTIONS (
    description = 'Acquisition channel source id: 10 = Organic Search / Direct, 20 = Paid Digital Media, 30 = Customer Referral Program, 40 = Affiliate / Partner Marketplace.'
  );

ALTER TABLE `{{PROJECT_ID}}.{{BQ_DATASET}}.orders`
  ALTER COLUMN rev_adj_flg SET OPTIONS (
    description = 'Revenue adjustment flag: N = clean recognized sale, include in net revenue when net_amount_usd > 0. Y = returned, refunded, or chargeback-adjusted order, exclude from net revenue and count in return_rate.'
  ),
  ALTER COLUMN net_amount_usd SET OPTIONS (
    description = 'Net order amount in USD after discount. Contains negative legacy POS reversal glitches and large outliers, so net revenue filters rev_adj_flg = N and net_amount_usd > 0.'
  );
