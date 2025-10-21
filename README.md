# Clean Text - Text File Cleanup Utility

A CLI tool for batch cleaning and processing text files extracted from PDFs or OCR conversions. Removes redundant content, filters gibberish text, and helps clean up messy document conversions.

## Features

- 🔍 **Find redundant lines** — Identify lines that appear across multiple files
- 🗑️ **Remove specific lines** — Delete lines by content and position
- 🧹 **Filter gibberish** — Remove non-dictionary words and OCR artifacts
- 📁 **Batch processing** — Process entire directories of text files
- 🎯 **Smart detection** — Configurable thresholds for gibberish detection

## Quick Start

### Prerequisites

- Python 3.12+ (repo pins **3.13** via `.python-version`).
- UV package manager (recommended)

**Install UV:**
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### Installation

```bash
# Clone the repository
git clone <repository-url> clean_txt
cd clean_txt

# Set up environment and install dependencies
uv venv
uv sync
```

### Basic Usage

```bash
# Find redundant lines appearing in 75% of files
uv run python main.py -p

# Remove specific lines from all files
uv run python main.py -c "Repeated line text" -i -1

# First generate the required trie file (one-time setup)
uv run python main.py -g -w config/master_word_list_limited_caps_nums_sing_chars.txt

# Then remove gibberish text from OCR conversions
uv run python main.py -rg

# Process a specific directory (recursively searches subdirectories)
uv run python main.py -d ./my_texts -rg
```

## Operations

### 1. Find Redundant Lines (`-p, --print-matches`)

Identifies lines that appear in 75% or more of the text files in a directory. Useful for finding headers, footers, and other repeated content.

**Note:** Empty lines (blank or whitespace-only) are automatically skipped in the output to reduce noise.

```bash
uv run python main.py -p

# Include already-cleaned directories (*_txt_cleaned, *_txt_cleaned_2, etc.) in analysis
uv run python main.py -p --check-cleaned
```

**Options:**
- `--check-cleaned`: Include already-cleaned directories in redundant line analysis. By default, cleaned directories are excluded to avoid reprocessing.

### 2. Remove Specific Lines (`-c, --line-match-string`)

Remove individual lines that match specific content at specific positions. Only matching lines are removed, keeping all other content intact.

```bash
# Remove "Repeated line" from the last line of each file
uv run python main.py -c "Repeated line" -i -1

# Remove multiple specific lines
uv run python main.py -c "Header Text" "Footer Text" -i 0 -1
```

**Options:**
- `-c, --line-match-string`: Text to match (tokenized on whitespace)
- `-i, --line-index-number`: Line position (positive from start, negative from end)

**Whitespace Handling:**
- Matching is based on word tokens (split on any whitespace)
- All whitespace variations (leading, trailing, or internal) are automatically handled
- Lines match if they have the same sequence of word tokens, regardless of spacing
- This makes matching robust for OCR text with inconsistent spacing

**Example - OCR with variable spacing:**
```bash
# All of these variations will match and be removed in a single pass:
# "Sampling  2020"  (two spaces)
# "Sampling 2020"   (one space)
# "  Sampling 2020" (leading spaces)
# "Sampling 2020  " (trailing spaces)
uv run python main.py -c "Sampling 2020" -i -1
```

### 3. Remove Gibberish (`-rg, --remove-gibberish`)

Filters out non-dictionary words and OCR artifacts using a pre-generated trie data structure.

**Prerequisites:** A trie JSON file must exist before using this option. If not present, generate it first:
```bash
# Generate the required trie file from word list (one-time setup)
uv run python main.py -g -w config/master_word_list_limited_caps_nums_sing_chars.txt -o config/word_trie.json.gz
```

Then you can remove gibberish:
```bash
# Basic gibberish removal
uv run python main.py -rg

# Aggressive gibberish removal
uv run python main.py -rg -lgr -l 3
```

**Options:**
- `-m, --min-gib-len`: Minimum word length for special handling (default: 6)
- `-e, --exact-match-only`: Require exact dictionary matches (default: False, allows prefix/suffix matching)
- `-lgr, --long-gib-rm`: Remove long unmatched words
- `-l, --len-consecutive-gib`: Minimum consecutive gibberish words for removal (default: 5)

**Note on Punctuation:**
- Punctuation attached to valid words is preserved (e.g., "Hello!" stays as "Hello!")
- Standalone punctuation separated by spaces (e.g., "Hello ! World") may be treated as gibberish and removed depending on the consecutive gibberish threshold
- This behavior helps clean up OCR artifacts while preserving intended punctuation

## General Options

- `-v, --verbose`: Enable detailed logging
- `-d, --directory`: Process specific directory recursively (default: scan current directory recursively)
- `-w, --word-list`: Path to word list file for trie generation (used with `-g` option)

## Word List and Trie Generation

The gibberish removal feature requires a pre-generated trie JSON file. The trie is built from a word list file and automatically compressed with gzip for efficient storage.

**Important:** The trie file (`config/word_trie.json.gz`) must be generated before using gibberish removal.

**File Format:** The trie is saved as a compressed JSON file (`.json.gz`) for secure storage and cross-platform compatibility.

Default word list location: `config/master_word_list_limited_caps_nums_sing_chars.txt`

### Word List File Structure

The word list file should contain:
- **One word per line** - Each word on its own line
- **Any case** - Words can be uppercase, lowercase, or mixed (will be normalized to lowercase internally)
- **Punctuation allowed** - Punctuation marks will be automatically removed during processing
- **Blank lines ignored** - Empty lines are skipped

Example word list file:
```
hello
world
programming
Python's
hyphenated-word
UPPERCASE
```

### Using Custom Word Lists

To use a custom word list, first generate a trie from it:
```bash
# Generate trie from custom word list
uv run python main.py -g -w my_word_list.txt -o my_custom_trie.json.gz

# Then use the custom trie for gibberish removal
uv run python main.py -rg -t my_custom_trie.json.gz
```

### Generating Trie Files (Required for Gibberish Removal)

Before using gibberish removal, you must generate a trie data structure from your word list:

```bash
# Generate trie from word list
uv run python main.py -g -w word_list.txt -o config/word_trie.json.gz

# Use pre-generated trie for gibberish removal
uv run python main.py -rg -t config/word_trie.json.gz
```

The trie generation supports two matching modes:
- **Default**: Allows prefix/suffix matching for words ≥6 characters
- **Exact match only** (`-e`): Requires exact dictionary matches

```bash
# Generate trie with exact matching only
uv run python main.py -g -w word_list.txt -o config/word_trie.json.gz -e
```

**Note:** The trie file is automatically compressed as `.json.gz` for efficient storage.

## Directory Exclusions

The tool supports excluding specific directories from processing using the `config/directoriesignore.txt` file.

### Directory Ignore File

The `config/directoriesignore.txt` file allows you to specify directories that should be skipped during text file processing:

- **One directory name per line** - Each directory pattern on its own line
- **Supports wildcards** - Use `*` for pattern matching (e.g., `*_txt_cleaned` to exclude all directories ending with "_txt_cleaned")
- **Comments allowed** - Lines starting with `#` are treated as comments
- **Blank lines ignored** - Empty lines are skipped

### Default Exclusions

The default `directoriesignore.txt` file includes:
```
config                  # Excludes config directory (contains word list)
*_txt_cleaned           # Excludes already processed directories
*_txt_cleaned_[0-9]*    # Excludes already processed directories
```

### Custom Exclusions

To exclude additional directories, simply add them to the file:
```
temp                # Exclude temp directory
backup              # Exclude backup directory
*_old               # Exclude all directories ending with "_old"
test_*              # Exclude all directories starting with "test_"
```

This helps prevent:
- Processing configuration files as text documents
- Reprocessing already cleaned files
- Including temporary or backup directories in batch operations

## Examples

### Clean up PDF conversions
```bash
# 1. First, identify redundant lines
uv run python main.py -p

# 2. Remove identified headers/footers
uv run python main.py -c "Document Title" -i 1

# 3. Generate trie file if not already done (one-time setup)
uv run python main.py -g -w config/master_word_list_limited_caps_nums_sing_chars.txt

# 4. Clean up OCR gibberish
uv run python main.py -rg
```

### Process multiple directories
```bash
# The tool automatically finds all directories with .txt files recursively
uv run python main.py -rg
```

### Aggressive cleaning for poor quality OCR
```bash
# Ensure trie file exists first (one-time setup)
uv run python main.py -g -w config/master_word_list_limited_caps_nums_sing_chars.txt

# Apply very aggressive gibberish removal
uv run python main.py -rg -lgr -l 3 -m 4
```

## Project Structure

```
clean_txt/
├── README.md          # This file
├── main.py            # CLI entry point
├── helpers.py         # Core processing functions
├── pyproject.toml     # Project dependencies
├── config/            # Configuration directory
│   ├── word_trie.json.gz  # Default trie file (compressed JSON)
│   ├── master_word_list_limited_caps_nums_sing_chars.txt  # Default word list
│   └── directoriesignore.txt  # Directory exclusion list
└── tests/             # Unit tests
    ├── __init__.py
    ├── test_main.py
    ├── test_helpers.py
    ├── conftest.py
    └── integration/
        ├── __init__.py
        └── test_end_to_end.py
```

## Development

### Running Tests

```bash
uv run pytest --cov --cov-report=html .
```

### Code Quality

```bash
# Format code
uv run ruff format .

# Lint code
uv run ruff check .

# Type check
uv run mypy .
```

## How It Works

1. **Directory scanning**: Automatically finds directories containing .txt files by recursively searching through subdirectories
2. **Text analysis**: Uses various algorithms to identify redundant or gibberish content
3. **Batch processing**: Applies operations to all files in target directories
4. **Non-destructive output**: Creates new cleaned files in a separate output directory (original files remain untouched)

### Output Directory Structure

When processing files, the tool creates a new output directory alongside the original:
- If your directory is named `my_documents`, the output will be in `my_documents_txt_cleaned`
- If your directory ends with `_txt` (e.g., `docs_txt`), the output will be in `docs_txt_cleaned`
- If an output directory already exists, it increments with a number: `my_documents_txt_cleaned_2`, `my_documents_txt_cleaned_3`, etc.
- Original filenames are preserved in the output directory
- Original files remain completely untouched

Example:
```
original_dir/
├── file1.txt    (original - unchanged)
├── file2.txt    (original - unchanged)
└── file3.txt    (original - unchanged)

original_dir_txt_cleaned/
├── file1.txt    (cleaned version)
├── file2.txt    (cleaned version)
└── file3.txt    (cleaned version)
```

## Tips

- Original files are preserved - cleaned versions are saved in new directories
- Use `-v` flag to see detailed processing information
- Start with `-p` to understand what redundant content exists
- Test on a small directory first before batch processing
- Check the output directory (ending in `_txt_cleaned`) to review the cleaned files
- **For OCR text**: Line matching is based on word tokens, so variations in whitespace (single vs double spaces, leading/trailing spaces) are automatically handled in a single pass
- The `-p` analysis always scans original directories (not `_cleaned` directories), so it's normal to see redundant lines even after cleaning - your cleaned files are safe in the separate output directory

## Troubleshooting

### Memory Issues with Large Files

**Note:** This tool loads entire text files into memory for processing. For very large files (multiple GBs), you may encounter memory issues.

**Symptoms:**
- `MemoryError` exceptions
- System slowdown or freezing
- Process killed by the OS

**Solutions:**
- Split large files into smaller chunks before processing
- Process files individually rather than in batch mode
- Consider increasing system swap space (temporary solution)

For most text files from PDFs or OCR (typically < 100MB), this is not an issue. However, if you're processing extremely large datasets or concatenated documents, consider preprocessing them into smaller files first.

## Requirements

See `pyproject.toml` for full dependency list. Main dependencies:
- Python 3.12+
- Standard library modules (pathlib, argparse, logging)
- Optional: pytest for running tests

## License

MIT
