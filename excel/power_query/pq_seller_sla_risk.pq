// pq_seller_sla_risk.pq
// Power Query M Script: Loads seller-level SLA risk & Pareto concentration
// from PostgreSQL analytics.v_seller_sla_risk and assigns operational tiers.
let
    PgHost = "localhost",
    PgDatabase = "olist_analytics",
    Source = PostgreSQL.Database(PgHost, PgDatabase),
    SellerView = Source{[Schema="analytics",Item="v_seller_sla_risk"]}[Data],

    TypedColumns = Table.TransformColumnTypes(SellerView, {
        {"seller_id", type text},
        {"seller_state", type text},
        {"seller_region", type text},
        {"evaluated_orders", Int64.Type},
        {"total_revenue_brl", Currency.Type},
        {"severe_breach_orders", Int64.Type},
        {"any_late_orders", Int64.Type},
        {"late_dispatch_orders", Int64.Type},
        {"severe_breach_rate_pct", type number},
        {"late_dispatch_rate_pct", type number},
        {"at_risk_revenue_brl", Currency.Type},
        {"avg_handling_days", type number},
        {"avg_delivery_days", type number},
        {"avg_review_score", type number},
        {"five_star_share_pct", type number},
        {"cumulative_at_risk_rev_pct", type number},
        {"risk_rank", Int64.Type}
    }),

    AddedRiskTier = Table.AddColumn(
        TypedColumns,
        "sla_intervention_tier",
        each if [risk_rank] <= 20 then "P1 - Critical Top 20"
             else if [severe_breach_rate_pct] >= 10 then "P2 - High Breach Rate (>=10%)"
             else if [at_risk_revenue_brl] >= 1000 then "P3 - Elevated Revenue Exposure"
             else "Monitor",
        type text
    )
in
    AddedRiskTier
