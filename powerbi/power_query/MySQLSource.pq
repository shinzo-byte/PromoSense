// Create a text parameter MySQLServer (for example, localhost:3306).
// Save as a query named MySQLSource and disable load for this navigation query.
let
    Source = MySQL.Database(MySQLServer, "promosense", [ReturnSingleDatabase = true, CreateNavigationProperties = false])
in
    Source
