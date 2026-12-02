-- One row per sale with readable labels and its number of data-quality issues
-- (same columns as powerbi_data/transactions.csv from prepare_data.py).

with issues as (
    select transaction_id, count(*) as dq_issue_count
    from {{ ref('int_dq_failures') }}
    group by 1
)

select
    s.transaction_id,
    s.transfer_date,
    s.price,
    s.postcode,
    s.paon,
    s.saon,
    s.street,
    s.town,
    s.district,
    s.county,
    case s.property_type_code
        when 'D' then 'Detached' when 'S' then 'Semi-detached' when 'T' then 'Terraced'
        when 'F' then 'Flat/maisonette' when 'O' then 'Other' else 'Unknown'
    end as property_type,
    case s.old_new_code when 'Y' then 'New build' when 'N' then 'Established' else 'Unknown' end as new_build,
    case s.duration_code when 'F' then 'Freehold' when 'L' then 'Leasehold' else 'Unknown' end as tenure,
    case s.ppd_category_code when 'A' then 'Standard' when 'B' then 'Additional' else 'Unknown' end as ppd_category,
    coalesce(i.dq_issue_count, 0) as dq_issue_count
from {{ ref('stg_price_paid') }} s
left join issues i using (transaction_id)
