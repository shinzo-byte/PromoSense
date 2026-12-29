// Create a text parameter ReportFolder that ends with a slash or backslash.
// Save as a function named AggregateCsv. Each report uses its own typed query.
(ReportName as text) as table =>
let
    Source = Csv.Document(File.Contents(ReportFolder & ReportName), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true])
in
    Headers
