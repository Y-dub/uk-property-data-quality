-- Month x county x property type x rule, with records checked and failures side by side, so a failure
-- rate stays correct under any filter (same shape as tableau_data/dq_monthly.csv).

with tx as (
    select *, date_trunc('month', transfer_date) as month from {{ ref('dim_transactions') }}
),

base as (
    select month, county, property_type,
           count(*) as records_checked,
           count(*) filter (where dq_issue_count > 0) as records_with_issues
    from tx
    group by all
),

fails as (
    select t.month, t.county, t.property_type, f.rule_id, count(*) as failures
    from {{ ref('int_dq_failures') }} f
    join tx t using (transaction_id)
    group by all
)

select
    b.month,
    b.county,
    b.property_type,
    b.records_checked,
    b.records_with_issues,
    r.rule_id,
    coalesce(f.failures, 0) as failures,
    r.rule_name,
    r.dimension,
    r.tolerance_pct
from base b
cross join {{ ref('dq_rules') }} r
left join fails f using (month, county, property_type, rule_id)
