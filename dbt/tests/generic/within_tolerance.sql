{#
  Data-quality tolerance test for one rule. Returns a row if the rule's failure rate in the latest
  complete month is above its tolerance (from the dq_rules seed). Configured as a warning in
  _marts.yml: a breach is a finding to report and correct, not a broken pipeline.
#}
{% test within_tolerance(model, rule_id) %}
select period, rule_id, rule_name, records_checked, failures, failure_rate_pct, tolerance_pct
from {{ model }}
where rule_id = '{{ rule_id }}'
  and is_latest_complete_month
  and status = 'Breach'
{% endtest %}
