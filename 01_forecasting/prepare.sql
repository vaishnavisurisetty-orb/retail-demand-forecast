-- Keep positive UK merchandise sales. Reversals and non-merchandise lines
-- are outside the target. Identical eligible lines are retained because
-- the source has no line identifier.
CREATE TEMP VIEW eligible AS
SELECT date(sold_at) AS day, stock_code AS sku, quantity
FROM transactions
WHERE country = 'United Kingdom'
  AND quantity > 0
  AND unit_price > 0
  AND upper(invoice) NOT LIKE 'C%'
  AND length(invoice) = 6 AND invoice NOT GLOB '*[^0-9]*'
  AND day IS NOT NULL
  AND length(stock_code) BETWEEN 5 AND 7
  AND substr(stock_code, 1, 5) NOT GLOB '*[^0-9]*'
  AND substr(stock_code, 6) NOT GLOB '*[^A-Z]*';

CREATE TEMP VIEW daily_sales AS
SELECT sku, day, SUM(quantity) AS units, COUNT(*) AS source_lines
FROM eligible
GROUP BY sku, day;
