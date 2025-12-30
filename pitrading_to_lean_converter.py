#!/usr/bin/env python3
"""
Pi Trading to LEAN Data Converter

Converts Pi Trading historical minute-bar data to QuantConnect/LEAN format.

LEAN Format Requirements:
- CSV inside ZIP with NO header
- Format: milliseconds,open,high,low,close,volume
- Prices scaled by 10,000 (stored as integers)
- Time = milliseconds since midnight
- One ZIP file per trading day

Usage:
    python pitrading_to_lean_converter.py

Configuration:
    Edit the CONFIG section below before running.

Author: Community contribution for Pi Trading users
License: MIT
"""

import os
import json
import zipfile
from pathlib import Path
from datetime import datetime, time
import pandas as pd
from collections import defaultdict
import logging
import traceback
import shutil
import argparse

# =============================================================================
# CONFIGURATION - EDIT THESE PATHS FOR YOUR SYSTEM
# =============================================================================

# Source: Pi Trading data directory (contains symbol subdirectories)
PITRADING_ROOT = r"C:\Users\YourUsername\pitrading\Stocks 022825"

# Destination: LEAN data directory
LEAN_DATA_ROOT = r"C:\Users\YourUsername\Lean\Data\equity\usa\minute"

# Output files
LOG_FILE = r"conversion_log.txt"
STATS_FILE = r"conversion_stats.json"
ERROR_DETAIL_FILE = r"conversion_errors.json"
BACKUP_DIR = r"backups"

# =============================================================================
# LEAN CONSTANTS - DO NOT MODIFY
# =============================================================================

PRICE_SCALE_FACTOR = 10000  # Prices stored as integers scaled by 10,000
MARKET_OPEN = time(9, 30)   # 9:30 AM ET
MARKET_CLOSE = time(16, 0)  # 4:00 PM ET

# =============================================================================
# DUPLICATE HANDLING OPTIONS
# =============================================================================

OVERWRITE_EXISTING = False  # True = re-convert, False = skip existing
BACKUP_BEFORE_OVERWRITE = True  # Backup existing data before overwriting

# =============================================================================


class LeanDataConverter:
    """Converts Pi Trading data to LEAN-compatible format."""
    
    def __init__(self, pitrading_root, lean_root, backup_dir=None):
        self.pitrading_root = Path(pitrading_root)
        self.lean_root = Path(lean_root)
        self.backup_dir = Path(backup_dir) if backup_dir else Path(BACKUP_DIR)
        
        # Statistics tracking
        self.stats = {
            'total_symbols_found': 0,
            'symbols_processed': 0,
            'symbols_with_data': 0,
            'symbols_failed': 0,
            'symbols_skipped_existing': 0,
            'total_files_processed': 0,
            'total_files_failed': 0,
            'total_files_skipped': 0,
            'total_files_written': 0,
            'total_rows_converted': 0,
            'total_rows_filtered': 0,
            'symbols_skipped_no_data': 0,
            'files_backed_up': 0,
            'processing_start': datetime.now().isoformat(),
            'processing_end': None,
            'data_date_min': None,
            'data_date_max': None
        }
        
        # Error tracking
        self.errors = defaultdict(list)
        self.successful_symbols = []
        self.failed_symbols = []
        self.skipped_symbols = []
        self.existing_symbols = []
        
    def _update_date_range(self, trade_date):
        """Update min/max date range from processed data."""
        date_str = trade_date.strftime('%Y-%m-%d')
        if self.stats['data_date_min'] is None or date_str < self.stats['data_date_min']:
            self.stats['data_date_min'] = date_str
        if self.stats['data_date_max'] is None or date_str > self.stats['data_date_max']:
            self.stats['data_date_max'] = date_str
        
    def sanitize_symbol(self, symbol):
        """Convert Pi Trading symbol to LEAN format (lowercase, alphanumeric only)."""
        symbol = symbol.upper().replace('-', '').replace('.', '').replace('_', '')
        return symbol.lower()
    
    def datetime_to_lean_time(self, dt):
        """
        Convert datetime to LEAN time format: milliseconds since midnight.
        LEAN uses milliseconds from 00:00:00 of the trading day.
        """
        midnight = datetime.combine(dt.date(), time(0, 0, 0))
        delta = dt - midnight
        milliseconds = int(delta.total_seconds() * 1000)
        return milliseconds
    
    def is_market_hours(self, dt):
        """Check if datetime falls within regular market hours (9:30 AM - 4:00 PM ET)."""
        return MARKET_OPEN <= dt.time() <= MARKET_CLOSE
    
    def parse_pitrading_zip(self, zip_path):
        """
        Extract and parse data from Pi Trading ZIP file.
        Returns DataFrame with datetime index and OHLCV columns.
        """
        try:
            with zipfile.ZipFile(zip_path, 'r') as z:
                files = z.namelist()
                if not files:
                    return None
                
                csv_file = files[0]
                with z.open(csv_file) as f:
                    df = pd.read_csv(f)
                    
                    # Normalize column names
                    df.columns = [col.strip().lower() for col in df.columns]
                    
                    # Parse datetime from various formats
                    if 'date' in df.columns and 'time' in df.columns:
                        df['datetime'] = self._parse_datetime(df)
                    elif 'datetime' in df.columns:
                        df['datetime'] = pd.to_datetime(df['datetime'])
                    else:
                        logging.warning(f"Unknown datetime format in {zip_path}")
                        return None
                    
                    if df['datetime'] is None:
                        return None
                    
                    # Ensure all required columns exist
                    required_cols = ['open', 'high', 'low', 'close', 'volume']
                    if not all(col in df.columns for col in required_cols):
                        logging.warning(f"Missing required columns in {zip_path}")
                        return None
                    
                    # Select and order columns
                    df = df[['datetime'] + required_cols]
                    df.set_index('datetime', inplace=True)
                    
                    # Clean data
                    df = df[~df.index.duplicated(keep='first')]
                    df.sort_index(inplace=True)
                    
                    for col in required_cols:
                        df[col] = pd.to_numeric(df[col], errors='coerce')
                    
                    initial_rows = len(df)
                    df.dropna(inplace=True)
                    
                    # Filter to market hours only
                    df = df[df.index.to_series().apply(self.is_market_hours)]
                    rows_filtered = initial_rows - len(df)
                    self.stats['total_rows_filtered'] += rows_filtered
                    
                    if len(df) == 0:
                        return None
                    
                    return df
                    
        except Exception as e:
            logging.error(f"Error parsing {zip_path}: {str(e)}")
            return None
    
    def _parse_datetime(self, df):
        """Try multiple datetime formats for Pi Trading data."""
        formats = [
            '%Y%m%d %H:%M',
            '%Y-%m-%d %H:%M:%S',
            '%m/%d/%Y %H%M',
            '%Y%m%d %H%M',
        ]
        
        date_col = df['date'].astype(str)
        time_col = df['time'].astype(str)
        combined = date_col + ' ' + time_col
        
        for fmt in formats:
            try:
                return pd.to_datetime(combined, format=fmt)
            except:
                continue
        
        # Last resort: let pandas infer
        try:
            return pd.to_datetime(combined)
        except:
            return None
    
    def write_lean_format(self, df, output_zip_path):
        """
        Write DataFrame to LEAN format ZIP file.
        
        LEAN format (minute bars):
        - CSV inside ZIP with NO header
        - Format: milliseconds,open,high,low,close,volume
        - Prices scaled by 10,000 and stored as integers
        - Volume as integer
        - Milliseconds = milliseconds since midnight (00:00:00)
        """
        try:
            output_zip_path.parent.mkdir(parents=True, exist_ok=True)
            temp_csv = output_zip_path.parent / f"temp_{output_zip_path.stem}.csv"
            
            # Convert data to LEAN format
            lean_data = []
            for dt, row in df.iterrows():
                milliseconds = self.datetime_to_lean_time(dt)
                
                # Scale prices by 10,000 and convert to integers
                open_scaled = int(round(row['open'] * PRICE_SCALE_FACTOR))
                high_scaled = int(round(row['high'] * PRICE_SCALE_FACTOR))
                low_scaled = int(round(row['low'] * PRICE_SCALE_FACTOR))
                close_scaled = int(round(row['close'] * PRICE_SCALE_FACTOR))
                volume = int(row['volume'])
                
                lean_data.append([milliseconds, open_scaled, high_scaled, 
                                  low_scaled, close_scaled, volume])
            
            # Write to temporary CSV (no header, no index)
            lean_df = pd.DataFrame(lean_data, 
                                   columns=['time', 'open', 'high', 'low', 'close', 'volume'])
            lean_df.to_csv(temp_csv, header=False, index=False)
            
            # Create ZIP file with just the CSV inside
            csv_name = output_zip_path.stem.replace('_trade', '') + '.csv'
            with zipfile.ZipFile(output_zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
                zf.write(temp_csv, csv_name)
            
            temp_csv.unlink()
            return True
            
        except Exception as e:
            logging.error(f"Error writing to {output_zip_path}: {str(e)}")
            if temp_csv.exists():
                temp_csv.unlink()
            return False
    
    def backup_existing_data(self, symbol_output_path):
        """Backup existing symbol data before overwriting."""
        try:
            if not symbol_output_path.exists():
                return True
            
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            symbol_name = symbol_output_path.name
            backup_path = self.backup_dir / f"{symbol_name}_{timestamp}"
            
            self.backup_dir.mkdir(parents=True, exist_ok=True)
            shutil.copytree(symbol_output_path, backup_path)
            
            logging.info(f"Backed up existing data to {backup_path}")
            self.stats['files_backed_up'] += 1
            return True
            
        except Exception as e:
            logging.error(f"Error backing up data: {str(e)}")
            return False
    
    def check_existing_files(self, symbol_output_path):
        """Check if symbol already has converted data."""
        if not symbol_output_path.exists():
            return False
        zip_files = list(symbol_output_path.glob("*_trade.zip"))
        return len(zip_files) > 0
    
    def _find_symbol_path(self, symbol):
        """
        Find symbol directory by searching recursively.
        Handles both flat and nested Pi Trading structures.
        """
        # Direct path
        direct_path = self.pitrading_root / symbol
        if direct_path.exists() and list(direct_path.glob("*.zip")):
            return direct_path
        
        # Search recursively
        for path in self.pitrading_root.rglob(symbol):
            if path.is_dir() and list(path.glob("*.zip")):
                return path
        
        return None
    
    def process_symbol(self, symbol, symbol_path=None):
        """
        Process all data for a single symbol.
        
        Args:
            symbol: Symbol name (e.g., 'AAPL')
            symbol_path: Optional Path to symbol directory. If None, searches
                        for symbol in pitrading_root.
        """
        logging.info(f"Processing symbol: {symbol}")
        
        try:
            lean_symbol = self.sanitize_symbol(symbol)
            symbol_output_path = self.lean_root / lean_symbol
            
            # Check for existing data
            if self.check_existing_files(symbol_output_path):
                if not OVERWRITE_EXISTING:
                    logging.info(f"Skipping {symbol} - data already exists")
                    self.existing_symbols.append(symbol)
                    self.stats['symbols_skipped_existing'] += 1
                    return True
                elif BACKUP_BEFORE_OVERWRITE:
                    if not self.backup_existing_data(symbol_output_path):
                        logging.error(f"Backup failed for {symbol}, skipping")
                        return False
            
            # Find symbol directory
            if symbol_path is None:
                # Search for symbol (handles nested structure)
                symbol_path = self._find_symbol_path(symbol)
            
            if symbol_path is None or not symbol_path.exists():
                logging.warning(f"Symbol path does not exist: {symbol}")
                self.skipped_symbols.append(symbol)
                self.stats['symbols_skipped_no_data'] += 1
                return False
            
            zip_files = sorted(symbol_path.glob("*.zip"))
            
            if not zip_files:
                logging.warning(f"No ZIP files found for {symbol}")
                self.skipped_symbols.append(symbol)
                self.stats['symbols_skipped_no_data'] += 1
                return False
            
            logging.info(f"Found {len(zip_files)} ZIP files for {symbol}")
            
            # Group data by trading day
            daily_data = defaultdict(list)
            files_processed = 0
            files_failed = 0
            
            for zip_file in zip_files:
                try:
                    df = self.parse_pitrading_zip(zip_file)
                    
                    if df is not None and len(df) > 0:
                        for trade_date, group_df in df.groupby(df.index.date):
                            daily_data[trade_date].append(group_df)
                        
                        files_processed += 1
                        self.stats['total_rows_converted'] += len(df)
                    else:
                        files_failed += 1
                        
                except Exception as e:
                    files_failed += 1
                    error_msg = f"Error processing {zip_file}: {str(e)}"
                    logging.error(error_msg)
                    self.errors[symbol].append(error_msg)
            
            self.stats['total_files_processed'] += files_processed
            self.stats['total_files_failed'] += files_failed
            
            if not daily_data:
                logging.warning(f"No valid data extracted for {symbol}")
                self.failed_symbols.append(symbol)
                self.stats['symbols_failed'] += 1
                return False
            
            # Write daily files in LEAN format
            files_written = 0
            files_skipped = 0
            
            for trade_date, dfs in sorted(daily_data.items()):
                day_df = pd.concat(dfs)
                day_df = day_df[~day_df.index.duplicated(keep='first')]
                day_df.sort_index(inplace=True)
                
                # Track date range
                self._update_date_range(trade_date)
                
                # LEAN filename format: YYYYMMDD_trade.zip
                date_str = trade_date.strftime('%Y%m%d')
                filename = f"{date_str}_trade.zip"
                output_path = symbol_output_path / filename
                
                if output_path.exists() and not OVERWRITE_EXISTING:
                    files_skipped += 1
                    self.stats['total_files_skipped'] += 1
                    continue
                
                if self.write_lean_format(day_df, output_path):
                    files_written += 1
                    self.stats['total_files_written'] += 1
                else:
                    error_msg = f"Failed to write {filename}"
                    logging.error(error_msg)
                    self.errors[symbol].append(error_msg)
            
            if files_written > 0:
                logging.info(f"Wrote {files_written} daily files for {symbol} "
                           f"(skipped {files_skipped})")
                self.successful_symbols.append(symbol)
                self.stats['symbols_with_data'] += 1
                return True
            elif files_skipped > 0:
                logging.info(f"All {files_skipped} files already exist for {symbol}")
                self.existing_symbols.append(symbol)
                return True
            else:
                logging.error(f"Failed to write any files for {symbol}")
                self.failed_symbols.append(symbol)
                self.stats['symbols_failed'] += 1
                return False
                
        except Exception as e:
            error_msg = f"Unexpected error processing {symbol}: {str(e)}"
            logging.error(error_msg)
            logging.error(traceback.format_exc())
            self.errors[symbol].append(error_msg)
            self.failed_symbols.append(symbol)
            self.stats['symbols_failed'] += 1
            return False
    
    def discover_symbols(self):
        """
        Discover all symbols in Pi Trading data directory.
        
        Handles Pi Trading's nested structure:
        - Direct symbols: root/AAPL/AAPL.zip
        - Categorized: root/NASDAQ 100 Index Components/AAPL/AAPL.zip
        
        Returns list of (symbol_name, symbol_path) tuples.
        """
        symbols = []
        
        def find_symbol_dirs(path, depth=0, max_depth=3):
            """Recursively find directories containing .zip files."""
            if depth > max_depth:
                return
            
            try:
                for item in path.iterdir():
                    if not item.is_dir():
                        continue
                    
                    # Check if this directory contains a ZIP file (symbol data)
                    zip_files = list(item.glob("*.zip"))
                    if zip_files:
                        symbols.append((item.name, item))
                    else:
                        # Recurse into subdirectories (category folders)
                        find_symbol_dirs(item, depth + 1, max_depth)
            except PermissionError:
                logging.warning(f"Permission denied: {path}")
            except Exception as e:
                logging.warning(f"Error scanning {path}: {e}")
        
        try:
            find_symbol_dirs(self.pitrading_root)
            
            # Sort by symbol name
            symbols.sort(key=lambda x: x[0])
            
            logging.info(f"Discovered {len(symbols)} symbols")
            
            # Log categories found
            categories = set()
            for name, path in symbols:
                parent = path.parent
                if parent != self.pitrading_root:
                    categories.add(parent.name)
            
            if categories:
                logging.info(f"Categories found: {', '.join(sorted(categories))}")
            
            return symbols
            
        except Exception as e:
            logging.error(f"Error discovering symbols: {str(e)}")
            return []
    
    def run(self, symbols=None):
        """
        Run the full conversion process.
        
        Args:
            symbols: Optional list of specific symbol names to convert.
                    If None, converts all discovered symbols.
        """
        logging.info("=" * 80)
        logging.info("Pi Trading to LEAN Data Converter")
        logging.info("=" * 80)
        logging.info(f"Source: {self.pitrading_root}")
        logging.info(f"Destination: {self.lean_root}")
        logging.info(f"Overwrite existing: {OVERWRITE_EXISTING}")
        logging.info(f"Backup before overwrite: {BACKUP_BEFORE_OVERWRITE}")
        logging.info("=" * 80)
        
        # Get symbols to process
        if symbols:
            # Command-line specified symbols - convert to (name, None) tuples
            # Path will be found during processing
            all_symbols = [(s, None) for s in symbols]
        else:
            # Discover all symbols (returns (name, path) tuples)
            all_symbols = self.discover_symbols()
        
        self.stats['total_symbols_found'] = len(all_symbols)
        
        if not all_symbols:
            logging.error("No symbols found. Check source path.")
            return
        
        # Process each symbol
        for idx, item in enumerate(all_symbols, 1):
            if isinstance(item, tuple):
                symbol_name, symbol_path = item
            else:
                symbol_name, symbol_path = item, None
            
            logging.info(f"\n[{idx}/{len(all_symbols)}] Processing {symbol_name}")
            self.stats['symbols_processed'] += 1
            
            try:
                self.process_symbol(symbol_name, symbol_path)
            except Exception as e:
                logging.error(f"Fatal error processing {symbol_name}: {str(e)}")
                self.failed_symbols.append(symbol_name)
                self.stats['symbols_failed'] += 1
        
        # Finalize
        self.stats['processing_end'] = datetime.now().isoformat()
        
        start = datetime.fromisoformat(self.stats['processing_start'])
        end = datetime.fromisoformat(self.stats['processing_end'])
        duration = end - start
        self.stats['processing_duration_seconds'] = duration.total_seconds()
        
        self.save_results()
        self.print_summary()
    
    def save_results(self):
        """Save conversion statistics and error details."""
        try:
            with open(STATS_FILE, 'w') as f:
                json.dump(self.stats, f, indent=2)
            logging.info(f"Statistics saved to {STATS_FILE}")
            
            error_report = {
                'successful_symbols': self.successful_symbols,
                'failed_symbols': self.failed_symbols,
                'skipped_symbols': self.skipped_symbols,
                'existing_symbols': self.existing_symbols,
                'error_details': dict(self.errors)
            }
            
            with open(ERROR_DETAIL_FILE, 'w') as f:
                json.dump(error_report, f, indent=2)
            logging.info(f"Error details saved to {ERROR_DETAIL_FILE}")
            
        except Exception as e:
            logging.error(f"Error saving results: {str(e)}")
    
    def print_summary(self):
        """Print conversion summary."""
        logging.info("\n" + "=" * 80)
        logging.info("CONVERSION SUMMARY")
        logging.info("=" * 80)
        
        # Date range detected
        if self.stats['data_date_min'] and self.stats['data_date_max']:
            logging.info(f"Data date range: {self.stats['data_date_min']} to {self.stats['data_date_max']}")
            logging.info("")
        
        logging.info(f"Total symbols found: {self.stats['total_symbols_found']}")
        logging.info(f"Symbols processed: {self.stats['symbols_processed']}")
        logging.info(f"Symbols with data: {self.stats['symbols_with_data']}")
        logging.info(f"Symbols failed: {self.stats['symbols_failed']}")
        logging.info(f"Symbols skipped (no data): {self.stats['symbols_skipped_no_data']}")
        logging.info(f"Symbols skipped (existing): {self.stats['symbols_skipped_existing']}")
        logging.info("")
        logging.info(f"Total files processed: {self.stats['total_files_processed']}")
        logging.info(f"Total daily files written: {self.stats['total_files_written']}")
        logging.info(f"Total files skipped: {self.stats['total_files_skipped']}")
        logging.info(f"Total files failed: {self.stats['total_files_failed']}")
        logging.info("")
        logging.info(f"Total rows converted: {self.stats['total_rows_converted']:,}")
        logging.info(f"Total rows filtered: {self.stats['total_rows_filtered']:,}")
        
        if self.stats.get('processing_duration_seconds'):
            duration = self.stats['processing_duration_seconds']
            hours = int(duration // 3600)
            minutes = int((duration % 3600) // 60)
            seconds = int(duration % 60)
            logging.info(f"Processing time: {hours}h {minutes}m {seconds}s")
        
        logging.info("=" * 80)
        
        if self.failed_symbols:
            logging.info(f"\nFailed symbols ({len(self.failed_symbols)}):")
            for symbol in self.failed_symbols[:20]:
                logging.info(f"  - {symbol}")
            if len(self.failed_symbols) > 20:
                logging.info(f"  ... and {len(self.failed_symbols) - 20} more")


def main():
    """Main entry point with command-line argument support."""
    parser = argparse.ArgumentParser(
        description='Convert Pi Trading data to LEAN format'
    )
    parser.add_argument(
        'symbols', 
        nargs='*', 
        help='Specific symbols to convert (default: all)'
    )
    parser.add_argument(
        '--source', '-s',
        default=PITRADING_ROOT,
        help='Pi Trading source directory'
    )
    parser.add_argument(
        '--dest', '-d',
        default=LEAN_DATA_ROOT,
        help='LEAN destination directory'
    )
    parser.add_argument(
        '--overwrite', '-o',
        action='store_true',
        help='Overwrite existing converted data'
    )
    
    args = parser.parse_args()
    
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(LOG_FILE, mode='w'),
            logging.StreamHandler()
        ]
    )
    
    # Update overwrite setting if specified
    global OVERWRITE_EXISTING
    if args.overwrite:
        OVERWRITE_EXISTING = True
    
    # Run converter
    converter = LeanDataConverter(args.source, args.dest)
    
    if args.symbols:
        converter.run(symbols=args.symbols)
    else:
        converter.run()


if __name__ == "__main__":
    main()
