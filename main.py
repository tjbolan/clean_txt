#!/usr/bin/env python3
"""Text file cleanup utility for batch processing.

Processes directories of .txt files to find redundant lines, remove
specific lines, and remove gibberish text.
"""

import argparse
import logging
from pathlib import Path

from helpers import (
    Trie,
    find_redundant_lines,
    generate_and_save_trie,
    get_txt_directories,
    get_txt_files,
    log_end_matching_mismatch,
    log_no_word_trie,
    process_directory_files,
    process_text_remove_gibberish,
    remove_lines_from_content,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


def positive_int(value: str) -> int:
    """Validate positive integer input for numeric arguments.

    Args:
        value: String value to validate and convert to positive integer

    Returns:
        Validated positive integer value

    Raises:
        argparse.ArgumentTypeError: If value is not a valid positive integer
    """
    try:
        ivalue = int(value)
    except ValueError as e:
        raise argparse.ArgumentTypeError(f"{value} is not a valid integer") from e
    if ivalue <= 0:
        raise argparse.ArgumentTypeError(f"{value} is not a positive integer")
    return ivalue


def parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments.

    Args:
        argv: Command line arguments (for testing)

    Returns:
        Parsed arguments namespace
    """
    parser = argparse.ArgumentParser(
        description="Clean and truncate text files to either find redundant lines, "
                    "remove redundant lines, or remove gibberish text",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    # Option 1: Find redundant lines
    parser.add_argument(
        "-p",
        "--print-matches",
        action="store_true",
        help="Find and print redundant lines appearing in 75%% of files (empty lines are skipped)",
    )
    parser.add_argument(
        "--check-cleaned",
        action="store_true",
        help="Include already-cleaned directories (*_txt_cleaned, *_txt_cleaned_2, etc.) "
        "in redundant line analysis. By default, cleaned directories are excluded "
        "to avoid reprocessing",
    )

    # Option 2: Remove specific lines
    parser.add_argument(
        "-c",
        "--line-match-string",
        nargs="+",
        type=str,
        help="Line content to match for removal (matches based on word tokens, "
        "all whitespace variations handled automatically). "
        "Lines match if they have the same sequence of words regardless of spacing",
    )
    parser.add_argument(
        "-i",
        "--line-index-number",
        nargs="+",
        type=int,
        help="Line index for match (positive or negative). Use with -c/--line-match-string",
    )

    # Option 3: Remove gibberish (non-dictionary words)
    parser.add_argument(
        "-rg",
        "--remove-gibberish",
        action="store_true",
        help="Remove gibberish words (words not found in the original word list) "
        "based on character length (-m/--min-gib-len) and consecutive repeats "
        "(-l/--len-consecutive-gib). "
        "(Default with only --rg/--remove-gibberish is to remove sequences of "
        "5+ consecutive gibberish words, "
        "keeping words that prefix/suffix match the original word list and are >= 6 chars)",
    )
    parser.add_argument(
        "-m",
        "--min-gib-len",
        type=positive_int,
        default=6,
        help="Minimum length for special gibberish handling (default: 6): "
        "(1) if prefix/suffix matching is enabled (default), unknown words >= this length "
        "are kept if any dictionary word matches their beginning OR end "
        "(e.g., 'seeingcolors' is kept because 'seeing' matches its beginning; "
        "'riskstaken' is kept because 'taken' matches its end); "
        "(2) if -lgr/--long-gib-rm is True (default: False), non-matched words >= this "
        "length are discarded. "
        "Note: Short dictionary words like 'an' or 'at' may cause false matches for "
        "actual gibberish words that happen to start or end with these letters",
    )
    parser.add_argument(
        "-e",
        "--exact-match-only",
        action="store_true",
        help="Require exact dictionary matches for words >= min-gib-len. "
        "When enabled, words must exactly match dictionary entries to be considered valid. "
        "When disabled (default), unknown words >= min-gib-len are kept if any dictionary "
        "word matches their beginning OR end",
    )
    parser.add_argument(
        "-lgr",
        "--long-gib-rm",
        action="store_true",
        help="Discard non-matched words >= min-gib-len (default: False). "
        "When exact-match-only is disabled (default), a prefix/suffix match protects "
        "the word from being discarded",
    )
    parser.add_argument(
        "-l",
        "--len-consecutive-gib",
        type=positive_int,
        default=5,
        help="Minimum number of consecutive gibberish words required to discard runs of "
        "consecutive gibberish in text (default: 5). "
        "Words validated through prefix/suffix matching (when enabled) break the "
        "consecutive count",
    )
    parser.add_argument(
        "-t",
        "--trie-file",
        type=Path,
        default=Path("config/word_trie.json.gz"),
        help="Path to compressed Trie JSON file (.gz) to use for gibberish detection "
        "(default: config/word_trie.json.gz)",
    )

    # Option 4: Generate Word Trie
    parser.add_argument(
        "-g",
        "--generate-trie",
        action="store_true",
        help="Generate and save a Trie from word list for faster loading",
    )
    parser.add_argument(
        "-w",
        "--word-list",
        type=Path,
        default=Path("config/master_word_list_limited_caps_nums_sing_chars.txt"),
        help="Path to word list file for gibberish detection "
             "(default: config/master_word_list_limited_caps_nums_sing_chars.txt)",
    )
    parser.add_argument(
        "-o",
        "--output-trie",
        type=Path,
        default=Path("config/word_trie.json.gz"),
        help="Output path for generated compressed Trie JSON file (.gz) "
        "(default: config/word_trie.json.gz)",
    )

    # General options
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose output")
    parser.add_argument(
        "-d",
        "--directory",
        type=Path,
        help="Specific directory to process recursively (default: scan current directory)",
    )

    args = parser.parse_args(argv)

    # Validate general options
    if args.directory and not args.directory.is_dir():
        parser.error(
            "Specified path is not a directory.  Use -d/--directory with valid directory path"
        )

    # Validate argument combinations
    if args.check_cleaned and not args.print_matches:
        parser.error(
            "--check-cleaned requires -p/--print-matches. "
            "Use -p to find redundant lines with --check-cleaned to include cleaned directories"
        )

    if args.generate_trie and not args.word_list.exists():
        parser.error(
            "Word list file not found, verify or use -w/--word-list with valid path "
            "if in non-default location "
            "(default: config/master_word_list_limited_caps_nums_sing_chars.txt)"
        )

    if args.line_match_string and not args.line_index_number:
        parser.error(
            "Line match string (-c/--line-match-string) requires corresponding line index "
            "(-i/--line-index-number)"
        )

    if args.line_index_number and not args.line_match_string:
        parser.error(
            "Line index (-i/--line-index-number) requires corresponding match string "
            "(-c/--line-match-string)"
        )

    if args.line_match_string and args.line_index_number and len(
        args.line_match_string
    ) != len(args.line_index_number):
        parser.error(
            "Number of match strings (-c/--line-match-string) must equal number of "
            "indices (-i/--line-index-number)"
        )

    if args.remove_gibberish and not args.trie_file.exists():
        parser.error("Word trie JSON file not found: "
                     "(1) verify word trie file (default location: config/word_trie.json.gz), "
                     "(2) specify path with -t/--trie-file (must be .gz file), or "
                     "(3) generate new word trie with -g/--generate-trie")

    # Check that only one operation is selected
    operations = [
        args.print_matches,
        bool(args.line_match_string),
        args.remove_gibberish,
        args.generate_trie,
    ]
    if sum(operations) > 1:
        parser.error("Only one operation can be performed at a time")

    if sum(operations) == 0:
        parser.error("No operation specified. Use -h for help")

    return args


# OPTION 1:  Find and print redundant lines
def print_redundant_lines_for_directory(dir_path: Path) -> None:
    """Print redundant lines found in a directory.

    Analyzes all .txt files in the directory to find lines that appear
    in at least 75% of the files at the same position.

    Args:
        dir_path: Directory to analyze for redundant lines

    Returns:
        None (outputs results to logger)
    """
    logger.info("Analyzing redundant lines in: %s", dir_path)

    txt_files = get_txt_files(dir_path)

    if not txt_files:
        logger.info(
            "No .txt files to analyze in %s (directory may be empty, inaccessible, or not exist)",
            dir_path,
        )
        return

    redundant_lines = find_redundant_lines(txt_files)

    if not redundant_lines:
        logger.info("No redundant lines found")
        return

    logger.info("\nRedundant lines in %s:", dir_path)
    logger.info("-" * 60)

    for line_string, index, count in redundant_lines:
        logger.info("Line at index %d (appears %d times):", index, count)
        logger.info('  """%s"""', line_string)


# OPTION 2:  Remove specific lines
def remove_specific_lines_from_directory(
    dir_path: Path, match_strings: list[str], line_indices: list[int]
) -> bool:
    """Remove specific lines from all files in a directory.

    Args:
        dir_path: Directory to process
        match_strings: Strings to match
        line_indices: Line indices to check

    Returns:
        True if at least one file was successfully processed, False otherwise
    """
    logger.info("Checking files to remove lines from: %s", dir_path)

    process_func_args: dict[str, list[str] | list[int] | Trie | int | bool] = {
        "match_strings": match_strings,
        "line_indices": line_indices
    }

    processed_count = process_directory_files(
        dir_path,
        remove_lines_from_content,
        process_func_args,
        read_mode="lines",
    )

    if processed_count > 0:
        logger.debug("Successfully processed %d files from %s", processed_count, dir_path)

    return bool(processed_count)


# OPTION 3:  Remove gibberish text
def remove_gibberish_from_directory(
    dir_path: Path,
    word_trie: Trie,
    min_gib_len: int = 6,
    exact_match_only: bool = False,
    long_gib_rm: bool = False,
    len_consecutive_gib: int = 5,
) -> bool:
    """Remove gibberish text from all files in a directory.

    Processes all .txt files in the directory to identify and remove
    gibberish text based on dictionary validation using a Trie data structure.

    Args:
        dir_path: Directory to process
        word_trie: Pre-loaded Trie data structure for word validation
        min_gib_len: Minimum length for special handling (default: 6)
        exact_match_only: When True, ALL words must exactly match dictionary entries.
                          When False (default), words >= min_gib_len are kept if any dictionary
                          word matches their beginning or end; shorter words require exact matches
        long_gib_rm: Remove long unmatched words >= min_gib_len (default: False)
        len_consecutive_gib: Minimum consecutive gibberish words for removal (default: 5)

    Returns:
        True if at least one file was successfully processed, False otherwise
    """
    logger.info("Checking files to remove gibberish from: %s", dir_path)

    process_func_args: dict[str, list[str] | list[int] | Trie | int | bool] = {
        "word_trie": word_trie,
        "min_gib_len": min_gib_len,
        "exact_match_only": exact_match_only,
        "long_gib_rm": long_gib_rm,
        "len_consecutive_gib": len_consecutive_gib
    }

    processed_count = process_directory_files(
        dir_path,
        process_text_remove_gibberish,
        process_func_args,
        read_mode="text",
    )

    if processed_count > 0:
        logger.debug(
            "Successfully cleaned gibberish from %d files from %s", processed_count, dir_path
        )

    return bool(processed_count)


def main(argv: list[str] | None = None) -> int:
    """Main entry point for the text cleanup utility.

    Args:
        argv: Command line arguments (for testing)

    Returns:
        Exit code (0 for success, 1 for failure)
    """
    args = parse_arguments(argv)

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    try:
        # Option 4 doesn't need directories, handle it separately
        if args.generate_trie:
            success = generate_and_save_trie(
                args.word_list, args.output_trie, exact_match_only=args.exact_match_only
            )

            if success:
                logger.info("Successfully generated Trie and saved to %s", args.output_trie)
                return 0
            else:
                logger.error("Failed to generate Trie")
                return 1

        # Get directories to process (for options 1-3)
        check_cleaned = getattr(args, 'check_cleaned', False)
        if args.directory:
            txt_dirs = get_txt_directories(args.directory, check_cleaned=check_cleaned)
        else:
            txt_dirs = get_txt_directories(check_cleaned=check_cleaned)

        if not txt_dirs:
            logger.error("No directories with .txt files found")
            return 1

        logger.info("Processing %d directories", len(txt_dirs))

        # Option 1: Find and print redundant lines
        if args.print_matches:
            for dir_path in txt_dirs:
                print_redundant_lines_for_directory(dir_path)

        # Option 2: Remove specific lines
        elif args.line_match_string:
            successful_process = False
            for dir_path in txt_dirs:
                success = remove_specific_lines_from_directory(
                    dir_path, args.line_match_string, args.line_index_number
                )
                if success:
                    successful_process = True
            if successful_process:
                logger.info("Line removal complete")

        # Option 3: Remove gibberish text
        elif args.remove_gibberish:
            try:
                word_trie = Trie.load_from_json(args.trie_file)
            except Exception as e:
                logger.error("Failed to load trie from '%s': %s", args.trie_file, e)
                log_no_word_trie(args.trie_file)
                return 1

            if word_trie.exact_match_only != args.exact_match_only:
                log_end_matching_mismatch(
                    word_trie.exact_match_only,
                    args.exact_match_only,
                    args.trie_file
                )
                return 1

            successful_removal = False
            for dir_path in txt_dirs:
                success = remove_gibberish_from_directory(
                    dir_path,
                    word_trie,
                    args.min_gib_len,
                    args.exact_match_only,
                    args.long_gib_rm,
                    args.len_consecutive_gib,
                )
                if success:
                    successful_removal = True
            if successful_removal:
                logger.info("Gibberish removal complete")

        return 0

    except Exception as e:
        if args.verbose:
            logger.exception("Unexpected error")
        else:
            logger.error("Unexpected error: %s (use --verbose for stack trace)", e)
        return 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        logger.info("Operation interrupted by user")
        raise SystemExit(130) from None
