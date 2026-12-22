// pq_regional_revenue_leakage.pq
// Power Query M Script: Loads state-level SLA & revenue leakage KPIs from
// PostgreSQL analytics.v_regional_sla_revenue_leakage.
let
    PgHost = "localhost",
    PgDatabase = "olist_analytics",
    Source = PostgreSQL.Database(PgHost, PgDatabase),
    StateView = Source{[Schema="analytics",Item="v_regional_sla_revenue_leakage"]}[Data],

    TypedColumns = Table.TransformColumnTypes(StateView, {
        {"customer_region", type text},
        {"customer_state", type text},
        {"evaluated_orders", Int64.Type},
        {"total_revenue_brl", Currency.Type},
        {"total_gmv_brl", Currency.Type},
        {"total_freight_brl", Currency.Type},
        {"late_orders_any", Int64.Type},
        {"severe_breach_orders", Int64.Type},
        {"late_any_revenue_brl", Currency.Type},
        {"severe_breach_revenue_brl", Currency.Type},
        {"avg_delivery_days", type number},
        {"avg_carrier_transit_days", type number},
        {"avg_sla_buffer_days", type number},
        {"on_time_rate_pct", type number},
        {"severe_breach_rate_pct", type number},
        {"cross_region_pct", type number},
        {"freight_to_gmv_pct", type number},
        {"five_star_share_pct", type number},
        {"five_star_non_breach_pct", type number},
        {"five_star_severe_breach_pct", type number},
        {"avg_review_score", type number},
        {"share_of_national_at_risk_rev_pct", type number},
        {"at_risk_revenue_rank", Int64.Type},
        {"breach_rate_rank", Int64.Type}
    }),

    AddedFiveStarDropPP = Table.AddColumn(
        TypedColumns,
        "five_star_drop_pp",
        each Number.Round([five_star_non_breach_pct] - [five_star_severe_breach_pct], 2),
        type number
    ),

    SortedByRisk = Table.Sort(AddedFiveStarDropPP, {{"severe_breach_revenue_brl", Order.Descending}})
in
    SortedByRisk
