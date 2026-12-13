{% macro generate_schema_name(custom_schema_name, node) -%}
    {#
      This single-account academic project uses explicit RAW, ANALYTICS, and
      REFERENCE schemas. Avoid dbt's default target_custom-schema concatenation
      so created Snowflake relations match the documented Superset sources.
    #}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
