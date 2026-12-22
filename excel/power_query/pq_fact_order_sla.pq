// pq_fact_order_sla.pq
// Power Query M Script: Connects to PostgreSQL analytics.v_order_sla_master
// (or switches cleanly to CSV export) and prepares typed columns for Excel
// Pivot Tables & Slicers.
let
    // Parameterize PostgreSQL host/database (replace with CSV path if offline)
    PgHost = "localhost",
    PgDatabase = "olist_analytics",
    Source = PostgreSQL.Database(PgHost, PgDatabase),
    AnalyticsSchema = Source{[Schema="analytics",Item="v_order_sla_master"]}[Data],

    FilteredEligible = Table.SelectRows(AnalyticsSchema, each ([is_sla_eval_eligible] = true)),

    TypedColumns = Table.TransformColumnTypes(FilteredEligible, {
        {"order_id", type text},
        {"customer_state", type text},
        {"customer_region", type text},
        {"primary_seller_id", type text},
        {"seller_state", type text},
        {"seller_region", type text},
        {"is_interstate", type logical},
        {"is_cross_region", type logical},
        {"primary_category_en", type text},
        {"order_status", type text},
        {"order_purchase_ts", type datetime},
        {"purchase_month", type date},
        {"order_delivered_customer_ts", type datetime},
        {"order_estimated_delivery_ts", type datetime},
        {"item_count", Int64.Type},
        {"order_gmv", Currency.Type},
        {"order_freight", Currency.Type},
        {"order_revenue_brl", Currency.Type},
        {"total_delivery_days", type number},
        {"promised_sla_days", type number},
        {"sla_delay_calendar_days", Int64.Type},
        {"sla_delay_days", type number},
        {"sla_bucket", type text},
        {"is_sla_breach_any", type logical},
        {"is_severe_sla_breach", type logical},
        {"review_score", Int64.Type},
        {"is_five_star", type logical},
        {"is_one_star", type logical}
    }),

    AddedAtRiskRevenue = Table.AddColumn(
        TypedColumns,
        "severe_breach_at_risk_revenue_brl",
        each if [is_severe_sla_breach] = true then [order_revenue_brl] else 0,
        Currency.Type
    ),

    AddedPurchaseYearMonth = Table.AddColumn(
        AddedAtRiskRevenue,
        "year_month_label",
        each Date.ToText([purchase_month], "yyyy-MM"),
        type text
    )
in
    AddedPurchaseYearMonth
