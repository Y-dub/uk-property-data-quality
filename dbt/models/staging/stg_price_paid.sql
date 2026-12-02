-- One row per sale in the selected counties, from the yearly Price Paid files (no header row).
-- Column order: https://www.gov.uk/guidance/about-the-price-paid-data
-- Text is trimmed and kept as text; blanks are checked by the rules, not removed here.

with raw as (
    select *
    from read_csv(
        '{{ var("raw_glob") }}',
        header = false,
        all_varchar = true,
        quote = '"',
        columns = {
            'transaction_id': 'VARCHAR', 'price': 'VARCHAR', 'transfer_date': 'VARCHAR',
            'postcode': 'VARCHAR', 'property_type': 'VARCHAR', 'old_new': 'VARCHAR', 'duration': 'VARCHAR',
            'paon': 'VARCHAR', 'saon': 'VARCHAR', 'street': 'VARCHAR', 'locality': 'VARCHAR',
            'town': 'VARCHAR', 'district': 'VARCHAR', 'county': 'VARCHAR', 'ppd_category': 'VARCHAR',
            'record_status': 'VARCHAR'
        },
        filename = true
    )
)

select
    trim(trim(transaction_id), '{}')                         as transaction_id,
    try_cast(trim(price) as bigint)                          as price,
    cast(try_cast(trim(transfer_date) as timestamp) as date) as transfer_date,
    coalesce(trim(postcode), '')                             as postcode,
    coalesce(trim(property_type), '')                        as property_type_code,
    coalesce(trim(old_new), '')                              as old_new_code,
    coalesce(trim(duration), '')                             as duration_code,
    coalesce(trim(paon), '')                                 as paon,
    coalesce(trim(saon), '')                                 as saon,
    coalesce(trim(street), '')                               as street,
    coalesce(trim(locality), '')                             as locality,
    coalesce(trim(town), '')                                 as town,
    coalesce(trim(district), '')                             as district,
    coalesce(trim(county), '')                               as county,
    coalesce(trim(ppd_category), '')                         as ppd_category_code,
    coalesce(trim(record_status), '')                        as record_status,
    parse_filename(filename)                                 as source_file
from raw
where regexp_matches(upper(coalesce(county, '')), {{ county_pattern() }})
