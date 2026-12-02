-- Warns if the newest sale is more than 4 months old: the monthly download has probably stopped
-- picking up the current year's file. Pass --vars '{as_of: 2025-12-31}' to check a historical run.
{{ config(severity='warn') }}
select max(transfer_date) as newest_sale
from {{ ref('stg_price_paid') }}
having max(transfer_date) < cast('{{ var("as_of", run_started_at.strftime("%Y-%m-%d")) }}' as date) - interval 4 month
