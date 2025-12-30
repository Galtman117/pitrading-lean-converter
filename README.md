# Pi Trading to QuantConnect/LEAN Data Converter

Convert [Pi Trading](https://pitrading.com/) historical minute-bar data to [QuantConnect/LEAN](https://github.com/QuantConnect/Lean) format.

## LEAN Format Requirements

| Aspect | Pi Trading | LEAN |
|--------|-----------|------|
| Time | `YYYYMMDD HH:MM` | Milliseconds since midnight |
| Prices | Decimal (`150.25`) | Scaled integer (`1502500`) |
| Files | Single ZIP per symbol | One ZIP per trading day |
| Headers | Yes | No |
| Hours | All | Market hours only (9:30-16:00 ET) |

## Quick Start

```bash
git clone https://github.com/YOUR_USERNAME/pitrading-lean-converter.git
cd pitrading-lean-converter
pip install pandas
```

Edit paths in `pitrading_to_lean_converter.py`:

```python
PITRADING_ROOT = r"C:\path\to\pitrading\data"
LEAN_DATA_ROOT = r"C:\path\to\Lean\Data\equity\usa\minute"
```

Run:

```bash
# Convert all symbols
python pitrading_to_lean_converter.py

# Convert specific symbols
python pitrading_to_lean_converter.py AAPL GOOGL MSFT

# Validate output
python validate_lean_format.py
```

## Configuration

```python
OVERWRITE_EXISTING = False      # Skip existing (safe for incremental runs)
BACKUP_BEFORE_OVERWRITE = True  # Backup before overwriting
```

## Output

```
Lean/Data/equity/usa/minute/
├── aapl/
│   ├── 20030102_trade.zip
│   ├── 20030103_trade.zip
│   └── ...
├── googl/
└── ...
```

Each ZIP contains headerless CSV:
```
34200000,1502500,1505000,1502000,1504500,1000000
```

## Validation Checks

- Column count (6: time, OHLC, volume)
- Integer data types
- Time range (milliseconds)
- Market hours compliance
- Price scaling verification
- OHLC logic (High ≥ Low, etc.)
- Chronological ordering

## Using with LEAN

```python
class MyAlgorithm(QCAlgorithm):
    def Initialize(self):
        self.SetStartDate(2010, 1, 1)
        self.AddEquity("AAPL", Resolution.Minute)
```

## License

MIT

---

Community contribution for Pi Trading users. Not affiliated with Pi Trading or QuantConnect.
