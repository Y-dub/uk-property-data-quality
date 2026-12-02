-- One row per (sale, rule) that fails. Same seven rules as run_checks() in prepare_data.py.

with sales as (
    select
        *,
        count(*) over (
            partition by postcode, paon, saon, street, transfer_date, price
        ) as same_address_date_price
    from {{ ref('stg_price_paid') }}
),

checks as (
    select transaction_id, 'R1' as rule_id from sales where {{ is_blank('postcode') }}
    union all
    select transaction_id, 'R2' from sales
    where not {{ is_blank('postcode') }}
      and not regexp_full_match(upper(postcode), '{{ var("postcode_pattern") }}')
    union all
    select transaction_id, 'R3' from sales where {{ is_blank('paon') }}
    union all
    select transaction_id, 'R4' from sales where {{ is_blank('street') }}
    union all
    select transaction_id, 'R5' from sales
    where price is null or price < {{ var('price_min') }} or price > {{ var('price_max') }}
    union all
    -- every sale in a group sharing address, date and price is flagged (as pandas duplicated(keep=False))
    select transaction_id, 'R6' from sales
    where same_address_date_price > 1 and not {{ is_blank('postcode') }} and not {{ is_blank('paon') }}
    union all
    select transaction_id, 'R7' from sales where property_type_code = 'O' and ppd_category_code = 'A'
)

select * from checks
