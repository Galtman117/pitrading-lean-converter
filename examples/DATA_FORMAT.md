# Data Format Examples

## Pi Trading Source Format

Pi Trading delivers historical data as ZIP files containing CSV data.

### File Structure
```
AAPL/
└── AAPL.zip
    └── AAPL.csv
```

### CSV Format
```csv
Date,Time,Open,High,Low,Close,Volume
20021230,0931,0.3286,0.3304,0.3279,0.3304,23459800
20021230,0932,0.3304,0.3307,0.3293,0.3293,8472400
20021230,0933,0.3289,0.3296,0.3282,0.3289,6523200
```

**Columns:**
- `Date`: YYYYMMDD format
- `Time`: HHMM format (24-hour, no colon)
- `Open`: Decimal price
- `High`: Decimal price
- `Low`: Decimal price
- `Close`: Decimal price
- `Volume`: Integer

**Notes:**
- Single file contains ALL historical data (may span 20+ years)
- Prices may be split-adjusted
- Times are in Eastern Time (ET)
- Pre-market and after-hours data may be included

---

## LEAN Target Format

LEAN requires data in a specific format for high-performance backtesting.

### File Structure
```
aapl/                          # Lowercase symbol
├── 20021230_trade.zip         # One ZIP per trading day
├── 20021231_trade.zip
├── 20030102_trade.zip
└── ...
```

### ZIP Contents
Each ZIP contains a single CSV file with NO header:

```
20021230_trade.zip
└── 20021230.csv
```

### CSV Format (NO HEADER)
```
34260000,32860,33040,32790,33040,23459800
34320000,33040,33070,32930,32930,8472400
34380000,32890,32960,32820,32890,6523200
```

**Columns (no header row):**
1. `time`: Milliseconds since midnight (integer)
2. `open`: Price × 10,000 (integer)
3. `high`: Price × 10,000 (integer)
4. `low`: Price × 10,000 (integer)
5. `close`: Price × 10,000 (integer)
6. `volume`: Share volume (integer)

**Time Conversion:**
- 09:31:00 = (9×3600 + 31×60 + 0) × 1000 = 34,260,000 ms
- 09:32:00 = 34,320,000 ms
- 16:00:00 = 57,600,000 ms

**Price Conversion:**
- $0.3286 × 10,000 = 3,286 (stored as integer)
- $150.25 × 10,000 = 1,502,500

**Constraints:**
- Market hours only (9:30 AM - 4:00 PM ET)
- Chronologically sorted
- No duplicate timestamps
- All values must be integers

---

## Conversion Example

### Input (Pi Trading)
```csv
Date,Time,Open,High,Low,Close,Volume
20231115,0930,150.25,150.50,150.20,150.45,1000000
20231115,0931,150.45,150.60,150.40,150.55,500000
20231115,0932,150.55,150.75,150.50,150.70,750000
```

### Output (LEAN)

**File:** `20231115_trade.zip` containing `20231115.csv`

```
34200000,1502500,1505000,1502000,1504500,1000000
34260000,1504500,1506000,1504000,1505500,500000
34320000,1505500,1507500,1505000,1507000,750000
```

### Conversion Logic

| Field | Input | Calculation | Output |
|-------|-------|-------------|--------|
| Time | 0930 | 9×3600×1000 + 30×60×1000 | 34200000 |
| Open | 150.25 | 150.25 × 10000 | 1502500 |
| High | 150.50 | 150.50 × 10000 | 1505000 |
| Low | 150.20 | 150.20 × 10000 | 1502000 |
| Close | 150.45 | 150.45 × 10000 | 1504500 |
| Volume | 1000000 | (unchanged) | 1000000 |

---

## Validation Checks

The validator confirms:

1. ✅ ZIP contains exactly one CSV file
2. ✅ CSV has exactly 6 columns
3. ✅ All values are integers
4. ✅ Time is 0-86,400,000 ms (valid 24-hour range)
5. ✅ Time is 34,200,000-57,600,000 ms (market hours)
6. ✅ Prices are > 1000 (indicating proper scaling)
7. ✅ High ≥ Low, High ≥ Open, High ≥ Close
8. ✅ Low ≤ Open, Low ≤ Close
9. ✅ No negative values
10. ✅ Time is monotonically increasing (sorted)
11. ✅ No duplicate timestamps

---

## Common Issues

### Issue: Prices appear unscaled
**Symptom:** Validator shows "Prices appear unscaled (max=150)"
**Cause:** Prices not multiplied by 10,000
**Fix:** Ensure `PRICE_SCALE_FACTOR = 10000` is applied

### Issue: Data outside market hours
**Symptom:** Warnings about pre-market or after-hours data
**Cause:** Source data includes extended hours
**Fix:** Converter filters to 9:30 AM - 4:00 PM automatically

### Issue: Non-integer values
**Symptom:** "Column should be integer, found float"
**Cause:** Prices not converted to int after scaling
**Fix:** Use `int(round(price * 10000))`

### Issue: Header row present
**Symptom:** First row contains text instead of numbers
**Cause:** CSV written with `header=True`
**Fix:** Use `df.to_csv(path, header=False, index=False)`
