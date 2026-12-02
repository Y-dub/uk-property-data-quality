-- For every rule, the monthly table's records checked add up to all sales and its failures to all
-- failures of that rule: the Tableau rates use the right denominator under any filter.
with per_rule as (
    select rule_id, sum(records_checked) as checked, sum(failures) as failures
    from {{ ref('fct_dq_monthly') }}
    group by 1
),
truth as (
    select r.rule_id,
           (select count(*) from {{ ref('dim_transactions') }}) as checked,
           (select count(*) from {{ ref('int_dq_failures') }} f where f.rule_id = r.rule_id) as failures
    from {{ ref('dq_rules') }} r
)
select * from per_rule p join truth t using (rule_id)
where p.checked <> t.checked or p.failures <> t.failures
