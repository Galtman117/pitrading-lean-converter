#!/usr/bin/env python3
"""
LEAN Data Format Validator

Validates converted data against LEAN's expected format requirements.
Run this after conversion to ensure data integrity.

Usage:
    python validate_lean_format.py
    python validate_lean_format.py --symbols AAPL GOOGL MSFT
    python validate_lean_format.py --all --samples 10

Author: Community contribution for Pi Trading users
License: MIT
"""

import zipfile
import pandas as pd
from pathlib import Path
import random
import argparse
import sys

# =============================================================================
# CONFIGURATION
# =============================================================================

LEAN_DATA_ROOT = r"C:\Users\YourUsername\Lean\Data\equity\usa\minute"
SYMBOLS_TO_CHECK = 5   # Number of random symbols to validate
FILES_PER_SYMBOL = 3   # Number of random files per symbol to check

# LEAN constants
PRICE_SCALE_FACTOR = 10000
MARKET_OPEN_MS = 34200000   # 9:30 AM in milliseconds
MARKET_CLOSE_MS = 57600000  # 4:00 PM in milliseconds
MAX_TIME_MS = 86400000      # 24 hours in milliseconds

# =============================================================================


class ValidationResult:
    """Container for validation results."""
    
    def __init__(self, file_path):
        self.file_path = file_path
        self.errors = []
        self.warnings = []
        self.info = {}
        self.valid = True
    
    def add_error(self, msg):
        self.errors.append(msg)
        self.valid = False
    
    def add_warning(self, msg):
        self.warnings.append(msg)
    
    def add_info(self, key, value):
        self.info[key] = value


def validate_lean_file(zip_path):
    """
    Validate a single LEAN ZIP file against format requirements.
    
    Returns:
        ValidationResult object with errors, warnings, and info
    """
    result = ValidationResult(zip_path)
    
    try:
        with zipfile.ZipFile(zip_path, 'r') as z:
            files = z.namelist()
            
            # Check ZIP contains exactly one file
            if len(files) != 1:
                result.add_error(f"ZIP should contain exactly 1 CSV, found {len(files)}")
                return result
            
            csv_file = files[0]
            
            with z.open(csv_file) as f:
                df = pd.read_csv(
                    f, 
                    header=None, 
                    names=['time', 'open', 'high', 'low', 'close', 'volume']
                )
                
                result.add_info('rows', len(df))
                
                # Check column count
                if len(df.columns) != 6:
                    result.add_error(f"Expected 6 columns, found {len(df.columns)}")
                    return result
                
                # Check data types (should all be integers)
                for col in df.columns:
                    if not pd.api.types.is_integer_dtype(df[col]):
                        # Try to see if they're floats that could be integers
                        if pd.api.types.is_float_dtype(df[col]):
                            if (df[col] == df[col].astype(int)).all():
                                result.add_warning(f"Column '{col}' is float but contains integer values")
                            else:
                                result.add_error(f"Column '{col}' should be integer, found {df[col].dtype}")
                        else:
                            result.add_error(f"Column '{col}' should be integer, found {df[col].dtype}")
                
                # Check time format (milliseconds since midnight)
                time_min = df['time'].min()
                time_max = df['time'].max()
                result.add_info('time_range', f"{time_min} to {time_max} ms")
                
                if time_min < 0 or time_max > MAX_TIME_MS:
                    result.add_error(f"Time values out of range: {time_min} to {time_max}")
                
                # Check market hours
                if time_min < MARKET_OPEN_MS:
                    result.add_warning(f"Data before market open: {time_min} ms (9:30 AM = {MARKET_OPEN_MS})")
                
                if time_max > MARKET_CLOSE_MS:
                    result.add_warning(f"Data after market close: {time_max} ms (4:00 PM = {MARKET_CLOSE_MS})")
                
                # Check price scaling
                for price_col in ['open', 'high', 'low', 'close']:
                    col_max = df[price_col].max()
                    col_min = df[price_col].min()
                    
                    if col_max < 1000:
                        result.add_error(f"Prices in '{price_col}' appear unscaled (max={col_max})")
                    
                    if col_min <= 0:
                        result.add_error(f"Non-positive prices in '{price_col}' (min={col_min})")
                
                # Sample price for info
                sample_price = df['close'].iloc[0] / PRICE_SCALE_FACTOR
                result.add_info('sample_price', f"${sample_price:.2f}")
                
                # Check OHLC logic
                if not (df['high'] >= df['low']).all():
                    bad_count = (~(df['high'] >= df['low'])).sum()
                    result.add_error(f"High < Low detected ({bad_count} rows)")
                
                if not (df['high'] >= df['open']).all():
                    bad_count = (~(df['high'] >= df['open'])).sum()
                    result.add_error(f"High < Open detected ({bad_count} rows)")
                
                if not (df['high'] >= df['close']).all():
                    bad_count = (~(df['high'] >= df['close'])).sum()
                    result.add_error(f"High < Close detected ({bad_count} rows)")
                
                if not (df['low'] <= df['open']).all():
                    bad_count = (~(df['low'] <= df['open'])).sum()
                    result.add_error(f"Low > Open detected ({bad_count} rows)")
                
                if not (df['low'] <= df['close']).all():
                    bad_count = (~(df['low'] <= df['close'])).sum()
                    result.add_error(f"Low > Close detected ({bad_count} rows)")
                
                # Check for negative values
                if (df < 0).any().any():
                    result.add_error("Negative values detected")
                
                # Check chronological ordering
                if not df['time'].is_monotonic_increasing:
                    result.add_error("Time not sorted in ascending order")
                
                # Check for duplicate timestamps
                if df['time'].duplicated().any():
                    dup_count = df['time'].duplicated().sum()
                    result.add_warning(f"Duplicate timestamps found ({dup_count})")
                
                # Volume info
                result.add_info('volume_range', f"{df['volume'].min():,} to {df['volume'].max():,}")
                
    except zipfile.BadZipFile:
        result.add_error("Invalid ZIP file")
    except Exception as e:
        result.add_error(f"Error reading file: {str(e)}")
    
    return result


def validate_symbol(symbol_path, files_to_check=FILES_PER_SYMBOL, verbose=True):
    """
    Validate random sample of files from a symbol directory.
    
    Returns:
        Tuple of (all_valid, results_list)
    """
    if verbose:
        print(f"\n{'='*60}")
        print(f"Validating symbol: {symbol_path.name}")
        print(f"{'='*60}")
    
    zip_files = list(symbol_path.glob("*_trade.zip"))
    
    if not zip_files:
        if verbose:
            print(f"  ❌ No ZIP files found")
        return False, []
    
    if verbose:
        print(f"  Found {len(zip_files)} ZIP files")
    
    # Select sample
    sample_size = min(files_to_check, len(zip_files))
    sample_files = random.sample(zip_files, sample_size)
    
    all_valid = True
    results = []
    
    for zip_file in sorted(sample_files):
        if verbose:
            print(f"\n  Checking: {zip_file.name}")
        
        result = validate_lean_file(zip_file)
        results.append(result)
        
        if not result.valid:
            all_valid = False
        
        if verbose:
            if result.errors:
                print(f"  ❌ ERRORS:")
                for error in result.errors:
                    print(f"      - {error}")
            else:
                print(f"  ✅ Format valid")
            
            if result.warnings:
                print(f"  ⚠️  WARNINGS:")
                for warning in result.warnings:
                    print(f"      - {warning}")
            
            # Print info
            if result.info:
                print(f"  ℹ️  Info:")
                for key, value in result.info.items():
                    print(f"      {key}: {value}")
    
    return all_valid, results


def run_validation(data_root, symbols=None, num_symbols=SYMBOLS_TO_CHECK, 
                   files_per_symbol=FILES_PER_SYMBOL, verbose=True):
    """
    Run validation on converted LEAN data.
    
    Args:
        data_root: Path to LEAN minute data directory
        symbols: Optional list of specific symbols to check
        num_symbols: Number of random symbols to check (if symbols not specified)
        files_per_symbol: Number of files to check per symbol
        verbose: Print detailed output
    
    Returns:
        Tuple of (all_valid, summary_dict)
    """
    print("=" * 70)
    print("LEAN DATA FORMAT VALIDATOR")
    print("=" * 70)
    print(f"Data root: {data_root}")
    
    lean_root = Path(data_root)
    
    if not lean_root.exists():
        print(f"❌ LEAN data root not found: {lean_root}")
        return False, {}
    
    # Get symbol directories
    all_symbols = [d for d in lean_root.iterdir() if d.is_dir()]
    
    if not all_symbols:
        print("❌ No symbol directories found")
        return False, {}
    
    print(f"Found {len(all_symbols)} total symbols")
    
    # Select symbols to validate
    if symbols:
        # Validate specific symbols
        symbols_to_check = []
        for sym in symbols:
            sym_path = lean_root / sym.lower()
            if sym_path.exists():
                symbols_to_check.append(sym_path)
            else:
                print(f"⚠️  Symbol not found: {sym}")
    else:
        # Random sample
        sample_size = min(num_symbols, len(all_symbols))
        symbols_to_check = random.sample(all_symbols, sample_size)
    
    print(f"Checking {len(symbols_to_check)} symbols...")
    print("=" * 70)
    
    # Validate each symbol
    all_valid = True
    summary = {
        'symbols_checked': 0,
        'symbols_valid': 0,
        'symbols_invalid': 0,
        'files_checked': 0,
        'files_valid': 0,
        'files_invalid': 0,
        'total_errors': 0,
        'total_warnings': 0
    }
    
    for symbol_path in symbols_to_check:
        symbol_valid, results = validate_symbol(
            symbol_path, 
            files_to_check=files_per_symbol,
            verbose=verbose
        )
        
        summary['symbols_checked'] += 1
        summary['files_checked'] += len(results)
        
        if symbol_valid:
            summary['symbols_valid'] += 1
        else:
            summary['symbols_invalid'] += 1
            all_valid = False
        
        for result in results:
            if result.valid:
                summary['files_valid'] += 1
            else:
                summary['files_invalid'] += 1
            summary['total_errors'] += len(result.errors)
            summary['total_warnings'] += len(result.warnings)
    
    # Print summary
    print("\n" + "=" * 70)
    print("VALIDATION SUMMARY")
    print("=" * 70)
    print(f"Symbols checked: {summary['symbols_checked']}")
    print(f"  Valid: {summary['symbols_valid']}")
    print(f"  Invalid: {summary['symbols_invalid']}")
    print(f"Files checked: {summary['files_checked']}")
    print(f"  Valid: {summary['files_valid']}")
    print(f"  Invalid: {summary['files_invalid']}")
    print(f"Total errors: {summary['total_errors']}")
    print(f"Total warnings: {summary['total_warnings']}")
    print("=" * 70)
    
    if all_valid:
        print("✅ ALL VALIDATION CHECKS PASSED")
        print("Your data appears to be in correct LEAN format!")
    else:
        print("❌ VALIDATION FAILED")
        print("Some files have format issues - check errors above")
    
    print("=" * 70)
    
    return all_valid, summary


def main():
    """Command-line interface for the validator."""
    parser = argparse.ArgumentParser(
        description='Validate LEAN-format minute bar data'
    )
    parser.add_argument(
        '--root', '-r',
        default=LEAN_DATA_ROOT,
        help='LEAN data root directory'
    )
    parser.add_argument(
        '--symbols', '-s',
        nargs='+',
        help='Specific symbols to validate'
    )
    parser.add_argument(
        '--num-symbols', '-n',
        type=int,
        default=SYMBOLS_TO_CHECK,
        help='Number of random symbols to check'
    )
    parser.add_argument(
        '--files', '-f',
        type=int,
        default=FILES_PER_SYMBOL,
        help='Number of files to check per symbol'
    )
    parser.add_argument(
        '--all', '-a',
        action='store_true',
        help='Check all symbols (overrides --num-symbols)'
    )
    parser.add_argument(
        '--quiet', '-q',
        action='store_true',
        help='Minimal output'
    )
    
    args = parser.parse_args()
    
    num_symbols = args.num_symbols
    if args.all:
        num_symbols = 999999  # Effectively all
    
    valid, summary = run_validation(
        data_root=args.root,
        symbols=args.symbols,
        num_symbols=num_symbols,
        files_per_symbol=args.files,
        verbose=not args.quiet
    )
    
    sys.exit(0 if valid else 1)


if __name__ == "__main__":
    main()
