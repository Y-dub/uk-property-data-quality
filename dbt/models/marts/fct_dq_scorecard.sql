-- One row per rule per month for the whole area, plus one 'All months' row per rule: failure rate,
-- tolerance and status. Months still being registered (the latest N) are marked provisional and are
-- never used to raise an alert.

with monthly as (
    select month, rule_id, rule_name, dimension, tolerance_pct,
           sum(records_checked) as records_checked,
           sum(failures) as failures
    from {{ ref('fct_dq_monthly') }}
    group by all
),

latest as (
    select max(month) as latest_month from monthly
),

by_month as (
    select
        m.*,
        m.month > l.latest_month - to_months({{ var('provisional_months') }}) as is_provisional,
        m.month = l.latest_month - to_months({{ var('provisional_months') }}) as is_latest_complete_month
    from monthly m cross join latest l
),

overall as (
    select null::date as month, rule_id, rule_name, dimension, tolerance_pct,
           sum(records_checked) as records_checked, sum(failures) as failures,
           false as is_provisional, false as is_latest_complete_month
    from by_month
    group by all
)

select
    coalesce(strftime(month, '%Y-%m'), 'All months') as period,
    *,
    round(100.0 * failures / nullif(records_checked, 0), 4) as failure_rate_pct,
    case
        when is_provisional then 'Provisional'
        when 100.0 * failures / nullif(records_checked, 0) > tolerance_pct then 'Breach'
        else 'Within tolerance'
    end as status
from (select * from by_month union all select * from overall)
