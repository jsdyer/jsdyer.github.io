# Internet provider comparison

The browser reads current.json and complaints.mjs from ISP Report Card, the
CCTS Ledger edition index and uncompressed summary JSON, and model.mjs from
Plan Cost. Updates follow those projects. Keep brand mappings in ISP Report
Card's summarize function. Add networks there and check them here without
duplicating its mappings. Preserve the CCTS attribution and licence URL.

After an upstream change, follow the build steps in the parent README. On a
host serving all three projects, open the comparison with
`?a=852&b=812&year=2025&place=British+Columbia`. Check the report links against
the counts and retail labels, then switch year and province. The technical
measurements should stay fixed. A network without a unique workbook label
should show the coverage message. Check that a newly added network appears
in both selectors.

For 24 months, enter $85 regular, $40 for 12 months and $50 setup in A,
then $70 regular in B. A should save $130. Remove the promotion price while
leaving its duration and verify download is disabled. Restore the price,
download the comparison, and import it in Plan Cost. The totals should be
$1,550 and $1,680. The public filter link should contain no prices.
