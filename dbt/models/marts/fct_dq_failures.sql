-- The correction work list: one row per failed check, with the record's details
-- (same columns as tableau_data/dq_failure_detail.csv).

select
    f.transaction_id,
    f.rule_id,
    r.rule_name,
    r.dimension,
    t.transfer_date,
    date_trunc('month', t.transfer_date) as month,
    t.price,
    t.postcode,
    t.paon,
    t.saon,
    t.street,
    t.town,
    t.district,
    t.county,
    t.property_type,
    t.ppd_category
from {{ ref('int_dq_failures') }} f
join {{ ref('dq_rules') }} r using (rule_id)
join {{ ref('dim_transactions') }} t using (transaction_id)
