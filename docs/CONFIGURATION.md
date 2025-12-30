# Configuration Guide

## Quick Setup

### 1. Edit Paths in `pitrading_to_lean_converter.py`

```python
# Lines 30-35: Update these paths for your system
PITRADING_ROOT = r"C:\path\to\pitrading\data"
LEAN_DATA_ROOT = r"C:\path\to\Lean\Data\equity\usa\minute"
```

### 2. Edit Paths in `validate_lean_format.py`

```python
# Line 22: Update for your system
LEAN_DATA_ROOT = r"C:\path\to\Lean\Data\equity\usa\minute"
```

### 3. Run

```bash
python pitrading_to_lean_converter.py
python validate_lean_format.py
```

---

## Understanding the LEAN Format

### Why These Specific Requirements?

LEAN was designed for high-performance backtesting. The format choices optimize for:

1. **Milliseconds since midnight** - Faster parsing than string timestamps
2. **Integer prices (×10,000)** - Eliminates floating-point precision issues
3. **Daily files** - Efficient for date-range queries
4. **ZIP compression** - Reduces storage ~80%
5. **No headers** - Saves space across millions of files

### Format Comparison

**Pi Trading Input:**
```
Date,Time,Open,High,Low,Close,Volume
20231115,09:30,150.25,150.50,150.20,150.45,1000000
20231115,09:31,150.45,150.60,150.40,150.55,500000
```

**LEAN Output (inside `20231115_trade.zip`):**
```
34200000,1502500,1505000,1502000,1504500,1000000
34260000,1504500,1506000,1504000,1505500,500000
```

### Time Conversion Reference

| Time (ET) | Milliseconds |
|-----------|--------------|
| 00:00:00 | 0 |
| 09:30:00 | 34,200,000 |
| 10:00:00 | 36,000,000 |
| 12:00:00 | 43,200,000 |
| 16:00:00 | 57,600,000 |
| 23:59:59 | 86,399,000 |

Formula: `milliseconds = (hours × 3600 + minutes × 60 + seconds) × 1000`

---

## Duplicate Handling Modes

### Mode 1: Skip Existing (Default - Recommended)

```python
OVERWRITE_EXISTING = False
BACKUP_BEFORE_OVERWRITE = True  # Ignored
```

**Best for:**
- Overnight batch runs
- Incremental updates when new data arrives
- Safe re-runs after interruption

**Behavior:**
- If symbol folder exists with ZIP files → skip entirely
- Zero risk of data loss
- Fastest option for repeated runs

### Mode 2: Overwrite with Backup

```python
OVERWRITE_EXISTING = True
BACKUP_BEFORE_OVERWRITE = True
```

**Best for:**
- Re-converting after fixing a bug
- Updating to new format version
- When previous conversion was incorrect

**Behavior:**
- Creates timestamped backup folder before overwriting
- Example: `backups/aapl_20250130_143052/`
- Safe rollback available

### Mode 3: Overwrite Without Backup (Dangerous)

```python
OVERWRITE_EXISTING = True
BACKUP_BEFORE_OVERWRITE = False
```

**Best for:**
- Never. Don't use this.

**Behavior:**
- Deletes existing data permanently
- No safety net
- Only use if disk space critical AND you're certain

---

## Output Files Explained

### conversion_log.txt

Full processing log with timestamps:

```
2025-01-30 14:30:52 - INFO - Processing symbol: AAPL
2025-01-30 14:30:53 - INFO - Found 1 ZIP files for AAPL
2025-01-30 14:32:15 - INFO - Wrote 5723 daily files for AAPL
```

### conversion_stats.json

Machine-readable statistics:

```json
{
  "total_symbols_found": 1423,
  "symbols_processed": 1423,
  "symbols_with_data": 1398,
  "symbols_failed": 12,
  "symbols_skipped_existing": 13,
  "total_files_written": 7982145,
  "total_rows_converted": 892341567,
  "processing_duration_seconds": 28453.7
}
```

### conversion_errors.json

Detailed error tracking:

```json
{
  "successful_symbols": ["AAPL", "GOOGL", ...],
  "failed_symbols": ["BADTICKER", ...],
  "error_details": {
    "BADTICKER": ["Error parsing: Invalid date format"]
  }
}
```

---

## Pi Trading Data Structure

Pi Trading delivers data organized by category:

```
pitrading/
├── pitradingstocks/
│   └── Stocks MMDDYY/           ← Use this path (date varies by purchase)
│       ├── NASDAQ 100 Index Components/
│       │   ├── AAPL/
│       │   │   └── AAPL.zip     ← Contains all historical data
│       │   ├── GOOGL/
│       │   └── ...
│       ├── S&P 500 Index Components/
│       ├── Dow Jones Industrial Average Components/
│       ├── ETFs/
│       └── ...
│
└── pitradingmarket/
    └── Market MMDDYY/           ← Or this path for market data
        └── ...
```

### Source ZIP Contents

Each Pi Trading ZIP contains a single CSV with ALL historical data:

```
AAPL.zip
└── AAPL.csv
    Date,Time,Open,High,Low,Close,Volume
    20030102,0931,0.3286,0.3304,0.3279,0.3304,23459800
    20030102,0932,0.3304,0.3307,0.3293,0.3293,8472400
    ... (millions of rows spanning years of history)
```

---

## LEAN Output Structure

After conversion:

```
Lean/Data/equity/usa/minute/
├── aapl/
│   ├── 20030102_trade.zip
│   ├── 20030103_trade.zip
│   ├── 20030106_trade.zip
│   └── ... (one file per trading day)
├── googl/
├── msft/
└── ... (lowercase symbol folders)
```

### Daily ZIP Contents

```
20231115_trade.zip
└── 20231115.csv       ← NO header row
    34200000,1502500,1505000,1502000,1504500,1000000
    34260000,1504500,1506000,1504000,1505500,500000
    ...
```

---

## Command-Line Options

### Converter

```bash
# Convert all symbols
python pitrading_to_lean_converter.py

# Convert specific symbols
python pitrading_to_lean_converter.py AAPL GOOGL MSFT

# Custom paths
python pitrading_to_lean_converter.py --source /path/to/pitrading --dest /path/to/lean

# Force overwrite
python pitrading_to_lean_converter.py --overwrite AAPL
```

### Validator

```bash
# Validate random sample
python validate_lean_format.py

# Validate specific symbols
python validate_lean_format.py --symbols AAPL GOOGL MSFT

# Validate all symbols (thorough)
python validate_lean_format.py --all --files 10

# Custom path
python validate_lean_format.py --root /path/to/lean/data

# Quiet mode
python validate_lean_format.py --quiet
```

---

## Troubleshooting

### "No symbols found"

1. Check `PITRADING_ROOT` path exists
2. Ensure it points to the category folder (e.g., `Stocks 022825`)
3. Verify there are symbol subdirectories inside

### "Permission denied"

1. Run terminal as Administrator (Windows)
2. Check LEAN output folder permissions
3. Close any programs that might have files open

### "Not enough disk space"

Full conversion needs ~100GB for minute data.

Options:
- Convert categories separately
- Convert only symbols you need
- Use external drive

### "Memory errors" (rare)

Script processes one symbol at a time, so this shouldn't happen.

If it does:
- Check system memory usage
- Reduce logging verbosity
- Process in smaller batches

### "Invalid date format"

Some Pi Trading files have inconsistent date formats.

The converter tries multiple formats:
- `%Y%m%d %H:%M`
- `%Y-%m-%d %H:%M:%S`
- `%m/%d/%Y %H%M`

If your data uses a different format, add it to `_parse_datetime()` method.

---

## Using Converted Data with LEAN

### config.json

```json
{
  "data-folder": "C:/Users/YourUsername/Lean/Data",
  "data-provider": "QuantConnect.Lean.Engine.DataFeeds.DefaultDataProvider"
}
```

### Sample Algorithm

```python
from AlgorithmImports import *

class PiTradingBacktest(QCAlgorithm):
    
    def Initialize(self):
        self.SetStartDate(2003, 1, 1)
        self.SetEndDate(2025, 1, 1)
        self.SetCash(100000)
        
        # Add symbols from converted Pi Trading data
        self.AddEquity("AAPL", Resolution.Minute)
        self.AddEquity("GOOGL", Resolution.Minute)
        self.AddEquity("MSFT", Resolution.Minute)
    
    def OnData(self, data):
        # Your strategy logic here
        pass
```

### Verify Data Loads

```python
def Initialize(self):
    # ...
    self.Debug(f"Data available from {self.Securities['AAPL'].Exchange.Hours}")
```
