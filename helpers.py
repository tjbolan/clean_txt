#!/usr/bin/env python3
"""Helper functions and data structures for text file cleanup operations.

This module is organized into the following sections:
1. TRIE DATA STRUCTURE - Core Trie implementation for word lookup
2. FILE I/O UTILITIES - Generic file and directory processing functions
3. OPTION 4: TRIE GENERATION - Generate and save Trie from word lists
4. OPTION 1: REDUNDANT LINE DETECTION - Find lines appearing across multiple files
5. OPTION 2: LINE REMOVAL - Remove specific lines from files
6. OPTION 3: GIBBERISH REMOVAL - Remove non-dictionary words and gibberish text
"""

import fnmatch
import gzip
import json
import logging
import re
import string
from collections.abc import Callable
from pathlib import Path

logger = logging.getLogger(__name__)

# Type aliases for Trie serialization
type NodeDict = dict[str, bool | "NodeDict"]
type TrieDict = dict[str, bool | str | NodeDict]


# =====================================================================
# === TRIE DATA STRUCTURE ============================================
# =====================================================================


class TrieNode:
    """Node in a Trie data structure with memory optimization."""

    __slots__ = ("children", "is_end_of_word")

    def __init__(self) -> None:
        """Initialize an empty Trie node."""
        self.children: dict[str, TrieNode] = {}
        self.is_end_of_word = False


class Trie:
    """Trie data structure for efficient word lookup."""

    __slots__ = ("exact_match_only", "root", "root_rev")

    def __init__(self, exact_match_only: bool = False):
        """Initialize the Trie.

        Args:
            exact_match_only: When True, only accept exact dictionary matches.
                              When False (default), allow prefix/suffix matching
        """
        self.root = TrieNode()
        self.exact_match_only = exact_match_only
        if not exact_match_only:
            self.root_rev = TrieNode()

    def insert(self, word: str) -> None:
        """Insert a word into the Trie.

        Args:
            word: The word to insert
        """
        # Forward tree insertion
        node = self.root
        for char in word:
            if char not in node.children:
                node.children[char] = TrieNode()
            node = node.children[char]
        node.is_end_of_word = True

        # Reverse tree insertion for suffix matching
        if not self.exact_match_only:
            node_rev = self.root_rev
            for char in reversed(word):
                if char not in node_rev.children:
                    node_rev.children[char] = TrieNode()
                node_rev = node_rev.children[char]

    def is_word(self, word: str) -> bool:
        """Check if a word exists in the Trie.

        Args:
            word: The word to search for

        Returns:
            True if word exists, False otherwise
        """
        word = remove_punctuation(word)
        if not word:
            return False

        node = self.root
        for char in word:
            if char not in node.children:
                return False
            node = node.children[char]
        return node.is_end_of_word

    def matches_start_or_end(self, segment: str) -> bool:
        """Check if a segment matches the start or end of any word.

        Args:
            segment: The word segment to check

        Returns:
            True if segment matches start or end of a word
        """
        segment = remove_punctuation(segment)
        if not segment:
            return False

        # Check prefix match
        node = self.root
        for char in segment:
            if char not in node.children:
                break
            node = node.children[char]
        else:
            return True  # Prefix match found

        # Check suffix match
        node_rev = self.root_rev
        for char in reversed(segment):
            if char not in node_rev.children:
                return False
            node_rev = node_rev.children[char]

        return True  # Suffix match found

    def to_dict(self) -> TrieDict:
        """Convert Trie to a JSON-serializable dictionary."""

        def node_to_dict(node: TrieNode) -> NodeDict:
            """Recursively convert TrieNode to dictionary."""
            result: NodeDict = {}
            if node.is_end_of_word:
                result["$"] = True  # Use '$' as end-of-word marker
            for char, child in node.children.items():
                result[char] = node_to_dict(child)
            return result

        trie_dict: TrieDict = {
            "version": "1.0",
            "exact_match_only": self.exact_match_only,
            "root": node_to_dict(self.root),
        }

        if not self.exact_match_only:
            trie_dict["root_rev"] = node_to_dict(self.root_rev)

        return trie_dict

    @classmethod
    def from_dict(cls, data: TrieDict) -> "Trie":
        """Create Trie from a dictionary (JSON data)."""

        def dict_to_node(node_dict: dict[str, object]) -> TrieNode:
            """Recursively convert dictionary to TrieNode."""
            node = TrieNode()
            for key, value in node_dict.items():
                if key == "$":
                    node.is_end_of_word = True
                else:
                    node.children[key] = dict_to_node(value)  # type: ignore[arg-type]
            return node

        trie = cls(exact_match_only=bool(data["exact_match_only"]))
        trie.root = dict_to_node(data["root"])  # type: ignore[arg-type]

        if not trie.exact_match_only and "root_rev" in data:
            trie.root_rev = dict_to_node(data["root_rev"])  # type: ignore[arg-type]

        return trie

    def save_to_json(self, filepath: Path) -> None:
        """Save Trie to compressed JSON file.

        Args:
            filepath: Path for the output file (must include .gz extension)
        """
        json_data = json.dumps(self.to_dict(), separators=(",", ":"))

        with gzip.open(filepath, "wt", encoding="utf-8") as f:
            f.write(json_data)

    @classmethod
    def load_from_json(cls, filepath: Path) -> "Trie":
        """Load Trie from compressed JSON file.

        Args:
            filepath: Path to the compressed Trie file (must be .gz file)

        Returns:
            Loaded Trie instance

        Raises:
            FileNotFoundError: If the file doesn't exist
            json.JSONDecodeError: If the file is not valid JSON
            Exception: For other errors during loading
        """
        with gzip.open(filepath, "rt", encoding="utf-8") as f:
            data = json.loads(f.read())

        return cls.from_dict(data)


# =====================================================================
# === FILE I/O UTILITIES =============================================
# =====================================================================


def get_txt_directories(base_path: Path | None = None, check_cleaned: bool = False) -> list[Path]:
    """Find all directories recursively that contain .txt files.

    Excludes directories listed in config/directoriesignore.txt. By default, also excludes
    cleaned directories (*_txt_cleaned, *_txt_cleaned_2, etc.) unless check_cleaned=True.

    Args:
        base_path: Base directory to search (default: current directory)
        check_cleaned: When True, include cleaned directories in results (default: False)

    Returns:
        List of directory paths containing .txt files, sorted
    """
    if base_path is None:
        base_path = Path.cwd()

    ignore_patterns = []
    # Always look for ignore file relative to CWD (project root), not base_path
    ignore_file_path = Path.cwd() / "config" / "directoriesignore.txt"

    if ignore_file_path.exists():
        try:
            with open(ignore_file_path, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    # Skip comments and empty lines
                    if line and not line.startswith("#"):
                        ignore_patterns.append(line)
            logger.debug(
                "Loaded %d ignore patterns from %s", len(ignore_patterns), ignore_file_path
            )
        except Exception as e:
            logger.warning("Could not load directory ignore file %s: %s", ignore_file_path, e)

    # Handle cleaned directory patterns based on check_cleaned flag
    if check_cleaned:
        # Remove cleaned directory patterns to include them in results
        cleaned_patterns = ["*_txt_cleaned", "*_txt_cleaned_[0-9]*"]
        ignore_patterns = [p for p in ignore_patterns if p not in cleaned_patterns]

    txt_dirs = set()

    try:
        # Find all .txt files recursively and collect their parent directories
        for txt_file in base_path.rglob("*.txt"):
            txt_dirs.add(txt_file.parent)
    except PermissionError as e:
        logger.error("Permission denied accessing %s: %s", base_path, e)
    except Exception as e:
        logger.error("Error scanning directories: %s", e)

    # Filter out ignored directories
    filtered_dirs = []
    for dir_path in txt_dirs:
        relative_path = str(dir_path.relative_to(base_path))

        should_ignore = False
        for pattern in ignore_patterns:
            # For patterns with path separators, match against full relative path
            if "/" in pattern:
                should_ignore = fnmatch.fnmatch(relative_path, pattern)
            else:
                # For simple patterns, check if any part of the path matches
                should_ignore = any(fnmatch.fnmatch(part, pattern) for part in dir_path.parts)

            if should_ignore:
                break

        if not should_ignore:
            filtered_dirs.append(dir_path)
        else:
            logger.debug("Ignoring directory: %s", dir_path)

    return sorted(filtered_dirs)


def get_txt_files(dir_path: Path) -> list[Path]:
    """Get sorted list of .txt files in a directory.

    Args:
        dir_path: Directory path to search

    Returns:
        Sorted list of .txt file paths (empty if no files or error)
    """
    try:
        txt_files = sorted(dir_path.glob("*.txt"))
        return txt_files
    except Exception as e:
        logger.error("Error accessing directory %s: %s", dir_path, e)
        return []


def remove_punctuation(text: str) -> str:
    """Remove punctuation from text.

    Args:
        text: Input text

    Returns:
        Text with punctuation removed
    """
    translator = str.maketrans("", "", string.punctuation)
    return text.translate(translator)


def get_safe_output_directory(dir_path: Path) -> Path:
    """Generate a safe output directory path for cleaned files.

    Creates a directory name with appropriate suffix:
    - Strips any existing "_cleaned" or "_txt_cleaned" suffixes (with optional _N numbers)
    - If base name ends with "_txt", appends "_cleaned"
    - Otherwise appends "_txt_cleaned"
    - If directory exists, increments with _2, _3, etc.

    Args:
        dir_path: Original directory path

    Returns:
        Safe output directory path that won't overwrite existing directories
    """
    dir_name = dir_path.name
    parent = dir_path.parent

    # Strip any existing _txt_cleaned_N or _txt_cleaned, or a bare trailing _txt
    base_name = re.sub(r"(?:_txt_cleaned(?:_\d+)?|_txt)$", "", dir_name)
    final_suffix = "_txt_cleaned"
    base_dir = parent / f"{base_name}{final_suffix}"

    # If base directory doesn't exist, use it
    if not base_dir.exists():
        return base_dir

    # Otherwise, find the next available numbered version
    counter = 2
    while True:
        numbered_dir = parent / f"{base_name}{final_suffix}_{counter}"
        if not numbered_dir.exists():
            return numbered_dir
        counter += 1


def process_and_save_file(
    file_path: Path, processed_content: str | list[str] | None, output_dir: Path
) -> bool:
    """Process and save file content to a specified output directory.

    Common helper for the pattern: process file → save to output directory.

    Args:
        file_path: Original file path
        processed_content: Processed content to write (string, list of lines, or None if error)
        output_dir: Output directory for the file

    Returns:
        True if successful, False otherwise
    """
    if processed_content is None:
        # Error already logged by the processing function
        # (applicable to option 2 path, not option 3 path)
        return False

    output_path = output_dir / file_path.name

    try:
        with open(output_path, "w", encoding="utf-8") as f:
            if isinstance(processed_content, list):
                f.writelines(processed_content)
                if processed_content and not processed_content[-1].endswith("\n"):
                    f.write("\n")
            else:
                f.write(processed_content)
                if processed_content and not processed_content.endswith("\n"):
                    f.write("\n")

        logger.debug("Processed %s  ----->  %s", file_path, output_path)
        return True

    except Exception as e:
        logger.error("Error saving %s  ----->  %s\n    %s", file_path, output_path, e)
        return False


def process_directory_files(
    dir_path: Path,
    process_func: Callable[..., str | list[str] | None],
    process_func_args: dict[str, list[str] | list[int] | Trie | int | bool],
    read_mode: str = "text",
) -> int:
    """Generic directory processor for applying operations to all .txt files.

    Common helper for the pattern: get files → read → process → save → handle errors.
    Creates a new output directory with cleaned suffix and preserves original filenames.

    Args:
        dir_path: Directory to process
        process_func: Function to process file content (takes content and keyword args,
                      returns processed content or None)
        process_func_args: Additional arguments for the processing function
        read_mode: How to read files - "text" for full text, "lines" for list of lines

    Returns:
        Number of successfully processed files
    """
    txt_files = get_txt_files(dir_path)

    if not txt_files:
        logger.warning(
            "No .txt files to process in %s (directory may be empty, inaccessible, or not exist)",
            dir_path,
        )
        return 0

    logger.debug("Processing %d files in %s", len(txt_files), dir_path)

    output_dir = get_safe_output_directory(dir_path)
    output_dir.mkdir(parents=True, exist_ok=True)
    logger.info("Creating directory for new processed files: %s", output_dir)

    successful = 0
    for file_path in txt_files:
        try:
            content: str | list[str]
            with open(file_path, encoding="utf-8") as f:
                if read_mode == "lines":  # noqa: SIM108
                    content = f.readlines()
                else:  # read_mode == "text"
                    content = f.read()

            processed_content = process_func(content, **process_func_args)

            if process_and_save_file(file_path, processed_content, output_dir):
                successful += 1

        except Exception as e:
            logger.error("Error processing %s: %s", file_path, e)

    return successful


# =====================================================================
# === OPTION 4: TRIE GENERATION ======================================
# =====================================================================


def generate_and_save_trie(
    word_list_path: Path, output_path: Path, exact_match_only: bool = False
) -> bool:
    """Generate a Trie from a word list and save it as a JSON file.

    Args:
        word_list_path: Path to the word list file
        output_path: Path where to save the JSON file
        exact_match_only: When True, only accept exact dictionary matches.
                          When False (default), allow prefix/suffix matching

    Returns:
        True if successful, False otherwise
    """
    logger.info("Generating Trie from %s...", word_list_path)

    trie = load_word_list(word_list_path, exact_match_only)
    if not trie:
        return False

    # Use safe output path to avoid overwriting
    safe_output_path = get_safe_trie_output_path(output_path)
    if safe_output_path != output_path:
        logger.info("Output file already exists, using new path: %s", safe_output_path)

    try:
        safe_output_path.parent.mkdir(parents=True, exist_ok=True)

        trie.save_to_json(safe_output_path)

        size_mb = safe_output_path.stat().st_size / 1_000_000
        logger.info("Trie saved to %s (%.2f MB compressed)", safe_output_path, size_mb)
        return True

    except Exception as e:
        logger.error("Error saving Trie to JSON: %s", e)
        return False


def load_word_list(file_path: Path, exact_match_only: bool = False) -> Trie | None:
    """Load word list from file into a Trie structure.

    Args:
        file_path: Path to word list file
        exact_match_only: When True, only accept exact dictionary matches.
                          When False (default), allow prefix/suffix matching

    Returns:
        Populated Trie or None if error
    """
    try:
        word_trie = Trie(exact_match_only=exact_match_only)

        with open(file_path, encoding="utf-8") as f:
            for line in f:
                word = remove_punctuation(line.strip())
                if word:
                    word_trie.insert(word.lower())

        return word_trie

    except FileNotFoundError:
        logger.error("Word list file not found: %s", file_path)
        return None
    except Exception as e:
        logger.error("Error loading word list: %s", e)
        return None


def get_safe_trie_output_path(file_path: Path) -> Path:
    """Generate a safe output path for trie JSON files that doesn't overwrite existing files.

    Args:
        file_path: Desired output path for the trie JSON file (must include .gz extension)

    Returns:
        Safe output path that won't overwrite existing files
    """
    if not file_path.exists():
        return file_path

    # Otherwise, find the next available numbered version
    # Split off .gz, then split the base name (e.g., word_trie.json.gz -> word_trie_2.json.gz)
    base_path = file_path.with_suffix("")  # Remove .gz -> word_trie.json
    base_stem = base_path.stem  # word_trie
    base_ext = base_path.suffix  # .json
    parent = file_path.parent

    counter = 2
    while True:
        numbered_path = parent / f"{base_stem}_{counter}{base_ext}.gz"
        if not numbered_path.exists():
            return numbered_path
        counter += 1


# =====================================================================
# === OPTION 1: REDUNDANT LINE DETECTION =============================
# =====================================================================


def find_redundant_lines(
    txt_files: list[Path],
    sample_size: int = 20,
    threshold: float = 0.75,
) -> list[tuple[str, int, int]]:
    """Find lines that appear redundantly across files.

    Args:
        txt_files: Pre-fetched list of txt files
        sample_size: Number of files to sample
        threshold: Percentage of files line must appear in

    Returns:
        List of (line_string, index, count) tuples sorted by frequency
    """
    # find sample page numbers
    total_to_sample = min(sample_size, len(txt_files))
    if total_to_sample == 1:
        return []

    step = (len(txt_files) - 1) / (total_to_sample - 1)
    sample_page_set = sorted({round(i * step) for i in range(total_to_sample)})

    # count line occurrences: dict key = (line_str, idx)
    counts: dict[tuple[str, int], int] = {}
    processed_files = 0
    for file_index in sample_page_set:
        try:
            with open(txt_files[file_index], encoding="utf-8") as f:
                lines = f.readlines()
        except Exception as e:
            logger.error("Error reading file %s: %s", txt_files[file_index], e)
            continue

        processed_files += 1
        lines = [ln.rstrip() for ln in lines]

        L = len(lines)
        for idx, line in enumerate(lines):
            counts[(line, idx)] = counts.get((line, idx), 0) + 1
            # Negative index counting:
            counts[(line, idx - L)] = counts.get((line, idx - L), 0) + 1

    required_count = max(1, int(processed_files * threshold))

    result = [
        (Li, i, c)
        for (Li, i), c in counts.items()
        if c >= required_count and Li.strip()  # Exclude empty/whitespace-only lines
    ]
    result.sort(key=lambda x: (-x[2], x[1]))  # Sort by count (descending), then by index
    return result


# =====================================================================
# === OPTION 2: LINE REMOVAL =========================================
# =====================================================================


def remove_lines_from_content(
    lines: list[str], match_strings: list[str], line_indices: list[int]
) -> list[str] | None:
    """Remove specific lines from content based on matching strings and indices.

    Matching is performed by comparing word tokens (split on any whitespace). Lines are
    tokenized by splitting on whitespace, and a match occurs when the token sequences
    are identical. This handles variations in whitespace (leading, trailing, or internal)
    between words, making it robust for OCR text with inconsistent spacing.

    Args:
        lines: List of lines to process
        match_strings: Strings to match at specified indices (tokenized on whitespace)
        line_indices: Line indices (positive or negative) to check

    Returns:
        Modified lines with matching lines removed, or None if error
    """
    try:
        if not lines:
            return lines

        indices_to_remove = set()

        for match_str, line_idx in zip(match_strings, line_indices, strict=True):
            pos_idx = line_idx + len(lines) if line_idx < 0 else line_idx

            # Validate index bounds
            if pos_idx < 0 or pos_idx >= len(lines):
                continue

            actual_line = lines[pos_idx]

            # Split into word tokens and compare token lists
            actual_tokens = actual_line.split()
            match_tokens = match_str.split()
            if actual_tokens == match_tokens:
                indices_to_remove.add(pos_idx)

        if indices_to_remove:
            filtered_lines = [line for i, line in enumerate(lines) if i not in indices_to_remove]
            return filtered_lines
        else:
            return lines

    except Exception as e:
        logger.error("Error processing lines: %s", e)
        return None


# =====================================================================
# === OPTION 3: GIBBERISH REMOVAL ====================================
# =====================================================================


def log_no_word_trie(trie_json_path: Path) -> None:
    """Log an error message when the trie file cannot be loaded.

    Args:
        trie_json_path: Path to the trie JSON file that failed to load
    """
    logger.error(
        "Failed to load trie from '%s'. A valid trie file is required for gibberish removal.\n"
        "\n"
        "To fix this:\n"
        "1. Generate a trie using: uv run python main.py -g -w <word_list_file> -o %s\n"
        "   Default word list: config/master_word_list_limited_caps_nums_sing_chars.txt\n"
        "   Note: If %s already exists, the new trie will be saved as "
        "%s_2.json.gz, %s_3.json.gz, etc.\n"
        "\n"
        "2. Or specify an existing trie file: python main.py -rg -t <path_to_trie.json.gz>\n"
        "\n"
        "The trie file must be a valid compressed JSON (.gz) Trie object "
        "generated with the -g option.",
        trie_json_path,
        trie_json_path,
        trie_json_path,
        trie_json_path.stem,
        trie_json_path.stem,
    )


def log_end_matching_mismatch(
    trie_exact_match: bool, requested_exact_match: bool, trie_json_path: Path
) -> None:
    """Log an error message when the trie's matching mode doesn't match requested CLI option.

    Args:
        trie_exact_match: The trie's current exact_match_only setting
        requested_exact_match: The requested exact_match_only setting
        trie_json_path: Path to the trie JSON file
    """
    logger.error(
        "Pre-generated Trie has exact_match_only=%s but requested=%s.\n"
        "Please regenerate the trie with the correct settings:\n"
        "\n"
        "Option 1 - Replace existing trie:\n"
        "  1. Remove or rename existing file: %s\n"
        "  2. Generate new trie: python main.py -g -w <word_list_file> -o %s %s\n"
        "\n"
        "Option 2 - Generate numbered trie (will save as %s_2.json.gz, %s_3.json.gz, etc.):\n"
        "  python main.py -g -w <word_list_file> -o %s %s\n"
        "  Then use the newly generated file with -t <new_trie_path>",
        trie_exact_match,
        requested_exact_match,
        trie_json_path,
        trie_json_path,
        "-e" if requested_exact_match else "",
        trie_json_path.stem,
        trie_json_path.stem,
        trie_json_path,
        "-e" if requested_exact_match else "",
    )


def process_text_remove_gibberish(
    text: str,
    word_trie: Trie,
    min_gib_len: int = 6,
    exact_match_only: bool = False,
    long_gib_rm: bool = False,
    len_consecutive_gib: int = 5,
) -> str:
    """Remove gibberish text based on dictionary validation.

    Args:
        text: Input text to process
        word_trie: Trie containing valid words
        min_gib_len: Minimum length for special gibberish handling
        exact_match_only: When True, require exact dictionary matches.
                          When False, allow prefix/suffix matching for words >= min_gib_len
        long_gib_rm: Remove long unmatched words
        len_consecutive_gib: Minimum consecutive gibberish words for removal

    Returns:
        Processed text with gibberish removed
    """
    NEWLINE_TOKEN = "\x00NEWLINE\x00"  # noqa: S105
    text = text.replace("\n", f" {NEWLINE_TOKEN} ")
    word_chunks = text.split(" ")
    new_text_lst = []

    i = 0
    while i < len(word_chunks):
        word = word_chunks[i]

        if word == "":  # preserve for whitespace
            new_text_lst.append(word)
            i += 1
            continue

        if word == NEWLINE_TOKEN:
            new_text_lst.append(word)
            i += 1
            continue

        if not check_word_validity(word, word_trie, min_gib_len, exact_match_only):
            # Count length of gibberish sequence for removal if its len < len_consecutive_gib
            j = i + 1
            gibberish_count = 1

            while j < len(word_chunks):
                if word_chunks[j] == "" or word_chunks[j] == NEWLINE_TOKEN:
                    # Don't count empty strings or newlines as gibberish
                    j += 1
                    continue
                elif check_word_validity(word_chunks[j], word_trie, min_gib_len, exact_match_only):
                    # Stop at valid word
                    break
                else:
                    # Another gibberish word
                    gibberish_count += 1
                    j += 1

            if gibberish_count < len_consecutive_gib:
                # Keep short sequences but optionally remove long words
                for k in range(i, j):
                    if word_chunks[k] == "" or word_chunks[k] == NEWLINE_TOKEN:
                        new_text_lst.append(word_chunks[k])
                    elif long_gib_rm and len(remove_punctuation(word_chunks[k])) >= min_gib_len:
                        continue  # Skip long gibberish words
                    else:
                        new_text_lst.append(word_chunks[k])
            # Else: Skip entire gibberish sequence including interspersed newlines

            i = j  # Move to next valid word or end
        else:
            new_text_lst.append(word)
            i += 1

    result = " ".join(new_text_lst)

    # Replace token back to newline - handle all cases where token appears
    # The token might not always have spaces on both sides after gibberish removal
    result = result.replace(f" {NEWLINE_TOKEN} ", "\n")  # Normal case: space-token-space
    result = result.replace(f"{NEWLINE_TOKEN} ", "\n")  # Token at start or after removal
    result = result.replace(f" {NEWLINE_TOKEN}", "\n")  # Token at end or before removal
    result = result.replace(NEWLINE_TOKEN, "\n")  # Isolated token (edge case)

    return result


def check_word_validity(
    word: str, word_trie: Trie, min_length: int = 6, exact_match_only: bool = False
) -> bool:
    """Check if a word is valid according to the dictionary.

    Args:
        word: Word to check
        word_trie: Trie containing valid words
        min_length: Minimum length for partial matching (only used when exact_match_only=False)
        exact_match_only: When True, require exact dictionary match.
                          When False, allow prefix/suffix matching for words >= min_length

    Returns:
        True if word is valid, False otherwise
    """
    word = word.strip().lower()

    if not exact_match_only and len(word) >= min_length:
        return word_trie.matches_start_or_end(word)
    else:
        return word_trie.is_word(word)
