// Name this query WeeklySales. MySQLSource is the navigation query.
let
    View = MySQLSource{[Schema = "promosense", Item = "v_weekly_sales"]}[Data],
    Types = Table.TransformColumnTypes(View, {
        {"week_no", Int64.Type}, {"line_count", Int64.Type}, {"baskets", Int64.Type},
        {"recorded_sales", Currency.Type}, {"discounted_sales", Currency.Type},
        {"estimated_customer_paid", Currency.Type}
    })
in
    Types
