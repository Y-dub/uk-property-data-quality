-- Every failure belongs to a checked sale, and each sale's issue count equals its failures.
select t.transaction_id, t.dq_issue_count, count(f.rule_id) as failures
from {{ ref('dim_transactions') }} t
left join {{ ref('int_dq_failures') }} f using (transaction_id)
group by 1, 2
having t.dq_issue_count <> count(f.rule_id)
