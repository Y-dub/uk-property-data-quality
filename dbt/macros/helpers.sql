{# Blank = null or only whitespace. The raw files use "" for missing values. #}
{% macro is_blank(column) -%}
    coalesce(trim({{ column }}), '') = ''
{%- endmacro %}

{% macro county_pattern() -%}
    '{{ var("counties") | join("|") | upper }}'
{%- endmacro %}
