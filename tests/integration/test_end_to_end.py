"""
End-to-end integration tests for clean_txt application.

These tests verify the complete workflow from command-line
invocation to final output.
"""

import subprocess
import sys
from pathlib import Path

import pytest

main_py_path = Path(__file__).parent.parent.parent


# =============================================================================
# HELPER FUNCTION
# =============================================================================

def run_main(args: list[str], cwd: Path = main_py_path) -> subprocess.CompletedProcess[str]:
    """Run main.py with given arguments.

    Args:
        args: Command line arguments to pass to main.py
        cwd: Working directory for the command

    Returns:
        CompletedProcess with stdout, stderr, and returncode
    """
    return subprocess.run(  # noqa: S603
        [sys.executable, "main.py", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=cwd,
    )


# =============================================================================
# TEST NO ARGUMENTS (should fail)
# =============================================================================

@pytest.mark.integration
def test_no_arguments():
    """Test that running with no arguments returns error."""
    result = run_main([])

    assert result.returncode == 2  # argparse uses exit code 2
    assert "error: No operation specified. Use -h for help" in result.stderr


# =============================================================================
# TEST -p (PRINT MATCHES) VARIATIONS
# =============================================================================

@pytest.mark.integration
def test_print_matches_basic(sample_redundant_files):
    """Test -p to print redundant lines."""
    test_dir = sample_redundant_files[0].parent

    result = run_main(["-p", "-d", str(test_dir)])

    assert result.returncode == 0
    assert "Line at index 0 (appears 10 times):" in result.stderr
    assert "Common Header Line" in result.stderr
    assert "Line at index 2 (appears 10 times):" in result.stderr
    assert "Common Footer Line" in result.stderr


@pytest.mark.integration
def test_print_matches_with_directory(nested_directory_structure):
    """Test -p -d with specific directory."""
    subdir = nested_directory_structure / "subdir1"

    result = run_main(["-p", "-d", str(subdir)])

    assert result.returncode == 0
    assert "INFO: Processing 2 directories" in result.stderr


@pytest.mark.integration
def test_print_matches_no_redundant_lines(tmp_path):
    """Test -p when no redundant lines exist."""
    test_dir = tmp_path / "unique"
    test_dir.mkdir()

    for i in range(3):
        (test_dir / f"file{i}.txt").write_text(f"Unique content {i}\n")

    result = run_main(["-p", "-d", str(test_dir)])

    assert result.returncode == 0
    assert "No redundant lines found" in result.stderr


# =============================================================================
# TEST -c -i (REMOVE SPECIFIC LINES) VARIATIONS
# =============================================================================

@pytest.mark.integration
def test_remove_lines_basic(tmp_path):
    """Test -c -i to remove specific lines."""
    test_dir = tmp_path / "test_txt"
    test_dir.mkdir()

    for i in range(3):
        (test_dir / f"file{i}.txt").write_text("Header\nContent\nFooter\n")

    result = run_main(["-c", "Footer", "-i", "-1", "-d", str(test_dir)])

    output_dir = tmp_path / "test_txt_cleaned"
    output_file = output_dir / "file0.txt"
    content = output_file.read_text()

    assert result.returncode == 0
    assert "Line removal complete" in result.stderr
    assert output_dir.is_dir()
    assert "Header" in content
    assert "Content" in content
    assert "Footer" not in content


@pytest.mark.integration
def test_remove_lines_verbose(tmp_path):
    """Test -c -i -v for verbose line removal."""
    test_dir = tmp_path / "test_txt"
    test_dir.mkdir()
    (test_dir / "file.txt").write_text("Header\nContent\nFooter\n")

    result = run_main(["-c", "Footer", "-i", "-1", "-v", "-d", str(test_dir)])

    assert result.returncode == 0
    assert "DEBUG: Processing 1 files in" in result.stderr
    assert "Line removal complete" in result.stderr


@pytest.mark.integration
def test_remove_lines_verbose_with_directory(tmp_path):
    """Test -c -i -v -d together."""
    test_dir = tmp_path / "test_txt"
    test_dir.mkdir()
    (test_dir / "file.txt").write_text("Line1\nLine2\nLine3\n")

    result = run_main(["-c", "Line2", "-i", "1", "-v", "-d", str(test_dir)])

    output_dir = tmp_path / "test_txt_cleaned"
    content = (output_dir / "file.txt").read_text()

    assert result.returncode == 0
    assert "DEBUG: Processing 1 files in" in result.stderr
    assert "Line removal complete" in result.stderr
    assert "Line1" in content
    assert "Line2" not in content
    assert "Line3" in content


@pytest.mark.integration
def test_remove_multiple_lines(tmp_path):
    """Test removing multiple different lines with -c -i."""
    test_dir = tmp_path / "test_txt"
    test_dir.mkdir()
    (test_dir / "file.txt").write_text("Header\nLine2\nLine3\nFooter\n")

    result = run_main(["-c", "Header", "Footer", "-i", "0", "-1", "-d", str(test_dir)])

    output_dir = tmp_path / "test_txt_cleaned"
    content = (output_dir / "file.txt").read_text()

    assert result.returncode == 0
    assert "Header" not in content
    assert "Footer" not in content
    assert "Line2" in content


# =============================================================================
# TEST -rg (REMOVE GIBBERISH) VARIATIONS
# =============================================================================

@pytest.mark.integration
def test_remove_gibberish_basic(tmp_path, word_list_file):
    """Test -rg for basic gibberish removal with default parameters.

    Default: len_consecutive_gib=5, so need 5+ consecutive gibberish words for removal.
    """
    trie_file = tmp_path / "trie.json.gz"
    trie_result = run_main(["-g", "-w", str(word_list_file), "-o", str(trie_file)])
    assert trie_result.returncode == 0

    test_dir = tmp_path / "test_txt"
    test_dir.mkdir()
    (test_dir / "file.txt").write_text("hello world abcdef ghijkl mnopqr stuvwx yzabcd test\n")

    result = run_main(["-rg", "-t", str(trie_file), "-d", str(test_dir)])

    output_dir = tmp_path / "test_txt_cleaned"
    content = (output_dir / "file.txt").read_text()

    assert result.returncode == 0
    assert "Gibberish removal complete" in result.stderr
    assert content == "hello world test\n"


@pytest.mark.integration
def test_remove_gibberish_verbose(tmp_path, word_list_file):
    """Test -rg -v for verbose gibberish removal with default parameters.

    Default: len_consecutive_gib=5, so need 5+ consecutive gibberish words for removal.
    """
    trie_file = tmp_path / "trie.json.gz"
    run_main(["-g", "-w", str(word_list_file), "-o", str(trie_file)])

    test_dir = tmp_path / "test_txt"
    test_dir.mkdir()
    (test_dir / "file.txt").write_text("hello world qwerty asdfgh zxcvbn poiuyt lkjhgf mnbvcx test\n")

    result = run_main(["-rg", "-v", "-t", str(trie_file), "-d", str(test_dir)])

    output_dir = tmp_path / "test_txt_cleaned"
    content = (output_dir / "file.txt").read_text()

    assert result.returncode == 0
    assert "DEBUG: Processing 1 files in" in result.stderr
    assert "Gibberish removal complete" in result.stderr
    assert content == "hello world test\n"


@pytest.mark.integration
def test_remove_gibberish_verbose_with_directory(tmp_path, word_list_file):
    """Test -rg -v -d together with default parameters.

    Default: len_consecutive_gib=5, so need 5+ consecutive gibberish words for removal.
    """
    trie_file = tmp_path / "trie.json.gz"
    run_main(["-g", "-w", str(word_list_file), "-o", str(trie_file)])

    test_dir = tmp_path / "test_txt"
    test_dir.mkdir()
    (test_dir / "file.txt").write_text("hello world xkcdqw zaqws xswed cvfrt bgthn python\n")

    result = run_main(["-rg", "-v", "-d", str(test_dir), "-t", str(trie_file)])

    output_dir = tmp_path / "test_txt_cleaned"
    content = (output_dir / "file.txt").read_text()

    assert result.returncode == 0
    assert "DEBUG: Processing 1 files in" in result.stderr
    assert content == "hello world python\n"


@pytest.mark.integration
def test_remove_gibberish_with_all_options(tmp_path, word_list_file):
    """Test -rg -m -e -lgr -l with non-default parameters.

    Parameters tested:
    - min_gib_len=4 (vs default 6): short words (< 4 chars) stay even if gibberish
    - exact_match=True (vs default False): no prefix/suffix matching
    - long_gib_rm=True (vs default False): long gibberish (>= min_gib_len) in short runs removed
    - len_consecutive_gib=3 (vs default 5): runs of 3+ gibberish removed
    """
    trie_file = tmp_path / "trie.json.gz"
    run_main(["-g", "-e", "-w", str(word_list_file), "-o", str(trie_file)])

    test_dir = tmp_path / "test_txt"
    test_dir.mkdir()

    # Input demonstrates all parameter effects:
    # - "gib1 gib2": 2 consecutive 4-char gibberish, removed by long_gib_rm
    # - "xyz abc": 2 consecutive 3-char gibberish, kept (< min_gib_len=4)
    # - "gi3 gi4 gi5": 3 consecutive gibberish, entire run removed (>= len_consecutive_gib=3)
    input_text = "hello gib1 gib2 world test xyz abc beautiful gi3 gi4 gi5 python code"
    (test_dir / "file.txt").write_text(f"{input_text}\n")

    result = run_main([
        "-rg",
        "-m", "4",        # min_gib_len=4
        "-e",             # exact_match=True
        "-lgr",           # long_gib_rm=True
        "-l", "3",        # len_consecutive_gib=3
        "-t", str(trie_file),
        "-d", str(test_dir)
    ])

    output_dir = tmp_path / "test_txt_cleaned"
    content = (output_dir / "file.txt").read_text()

    assert result.returncode == 0
    # Verify complete output shows parameter effects:
    # - "gib1 gib2" removed (long_gib_rm=True)
    # - "xyz abc" kept (short words < min_gib_len=4)
    # - "gi3 gi4 gib" removed (3 consecutive >= len_consecutive_gib=3)
    expected_output = "hello world test xyz abc beautiful python code\n"
    assert content == expected_output


# =============================================================================
# TEST -g (GENERATE TRIE) VARIATIONS
# =============================================================================

@pytest.mark.integration
def test_generate_trie_basic(tmp_path, word_list_file):
    """Test -g to generate trie."""
    trie_file = tmp_path / "output_trie.json.gz"

    result = run_main(["-g", "-w", str(word_list_file), "-o", str(trie_file)])

    assert result.returncode == 0
    assert trie_file.exists()
    assert f"Successfully generated Trie and saved to {trie_file}" in result.stderr


@pytest.mark.integration
@pytest.mark.parametrize(
    "word_content",
    [
        "alpha\nbeta\ngamma\ndelta\n",
        "one\ntwo\nthree\nfour\nfive\n",
    ],
)
def test_generate_trie_different_wordlists(tmp_path, word_content):
    """Test -g -w -o with different word lists."""
    word_file = tmp_path / "wordstest.txt"
    word_file.write_text(word_content)
    trie_file = tmp_path / "trietest.json.gz"

    result = run_main(["-g", "-w", str(word_file), "-o", str(trie_file)])

    assert result.returncode == 0
    assert trie_file.exists()


# =============================================================================
# TEST INVALID COMBINATIONS (should fail)
# =============================================================================

@pytest.mark.integration
def test_multiple_operations_p_and_c():
    """Test that -p and -c together fails."""
    result = run_main(["-p", "-c", "test", "-i", "0"])

    assert result.returncode == 2
    assert "error: Only one operation can be performed at a time" in result.stderr


@pytest.mark.integration
def test_multiple_operations_p_and_rg():
    """Test that -p and -rg together fails."""
    result = run_main(["-p", "-rg"])

    assert result.returncode == 2
    assert "error: Only one operation can be performed at a time" in result.stderr


@pytest.mark.integration
def test_multiple_operations_p_and_g():
    """Test that -p and -g together fails."""
    result = run_main(["-p", "-g"])

    assert result.returncode == 2
    assert "error: Only one operation can be performed at a time" in result.stderr


@pytest.mark.integration
def test_multiple_operations_c_and_rg():
    """Test that -c/-i and -rg together fails."""
    result = run_main(["-c", "test", "-i", "0", "-rg"])

    assert result.returncode == 2
    assert "error: Only one operation can be performed at a time" in result.stderr


@pytest.mark.integration
def test_multiple_operations_c_and_g():
    """Test that -c/-i and -g together fails."""
    result = run_main(["-c", "test", "-i", "0", "-g"])

    assert result.returncode == 2
    assert "error: Only one operation can be performed at a time" in result.stderr


@pytest.mark.integration
def test_multiple_operations_rg_and_g():
    """Test that -rg and -g together fails."""
    result = run_main(["-rg", "-g"])

    assert result.returncode == 2
    assert "error: Only one operation can be performed at a time" in result.stderr


@pytest.mark.integration
def test_multiple_operations_all_three():
    """Test that -p, -c/-i, and -rg together fails."""
    result = run_main(["-p", "-c", "test", "-i", "0", "-rg"])

    assert result.returncode == 2
    assert "error: Only one operation can be performed at a time" in result.stderr


# =============================================================================
# TEST NESTED DIRECTORIES
# =============================================================================

@pytest.mark.integration
def test_nested_directories_print_matches(nested_directory_structure):
    """Test -p with nested directory structure."""
    result = run_main(["-p", "-d", str(nested_directory_structure)])

    assert result.returncode == 0
    assert "INFO: Processing 4 directories" in result.stderr


@pytest.mark.integration
def test_nested_directories_specific_subdir(nested_directory_structure):
    """Test targeting specific subdirectory."""
    subdir = nested_directory_structure / "subdir1" / "subdir2"

    result = run_main(["-p", "-d", str(subdir)])

    assert result.returncode == 0


@pytest.mark.integration
def test_nested_directories_remove_lines(nested_directory_structure):
    """Test -c -i with nested directories."""
    for txt_file in nested_directory_structure.rglob("*.txt"):
        txt_file.write_text("Header\nContent\nFooter\n")

    # Verify the target line is present in the source file before removal
    test_file = nested_directory_structure / "root1.txt"
    content_before = test_file.read_text()
    assert content_before == "Header\nContent\nFooter\n"
    assert "Header" in content_before  # Confirm target line is present

    result = run_main(["-c", "Header", "-i", "0", "-d", str(nested_directory_structure)])

    cleaned_dir = nested_directory_structure.parent / "test_structure_txt_cleaned"
    cleaned_test_file = cleaned_dir / "root1.txt"
    content_after = cleaned_test_file.read_text()

    assert result.returncode == 0
    assert "Line removal complete" in result.stderr
    assert content_after == "Content\nFooter\n"
    assert "Header" not in content_after  # Header should be removed


@pytest.mark.integration
def test_nested_directories_gibberish(nested_directory_structure, word_list_file):
    """Test -rg with nested directory structure."""
    trie_file = nested_directory_structure / "trie.json.gz"
    run_main(["-g", "-w", str(word_list_file), "-o", str(trie_file)])

    for txt_file in nested_directory_structure.rglob("*.txt"):
        txt_file.write_text("hello world test xyzabc asdfds sdfs adsffsdg sfdsf\n")

    # Verify gibberish is present in the source file before cleaning
    test_file = nested_directory_structure / "root1.txt"
    content_before = test_file.read_text()
    assert content_before == "hello world test xyzabc asdfds sdfs adsffsdg sfdsf\n"

    result = run_main(["-rg", "-t", str(trie_file), "-d", str(nested_directory_structure)])

    cleaned_dir = nested_directory_structure.parent / "test_structure_txt_cleaned"
    cleaned_test_file = cleaned_dir / "root1.txt"
    content_after = cleaned_test_file.read_text()

    assert result.returncode == 0
    assert content_after == "hello world test\n"


# =============================================================================
# TEST SAFE NAMING (multiple runs)
# =============================================================================

@pytest.mark.integration
def test_safe_naming_single_run(tmp_path):
    """Test that first run creates _txt_cleaned directory."""
    test_dir = tmp_path / "test_txt"
    test_dir.mkdir()
    (test_dir / "file.txt").write_text("Header\nContent\nFooter\n")

    run_main(["-c", "Footer", "-i", "-1", "-d", str(test_dir)])

    output_dir = tmp_path / "test_txt_cleaned"
    assert output_dir.exists()
    assert (output_dir / "file.txt").exists()


@pytest.mark.integration
def test_safe_naming_multiple_runs(tmp_path):
    """Test safe naming behavior when running multiple times."""
    test_dir = tmp_path / "test_txt"
    test_dir.mkdir()
    (test_dir / "file.txt").write_text("Header\nContent\nFooter\n")

    # First run
    run_main(["-c", "Footer", "-i", "-1", "-d", str(test_dir)])
    output_dir_1 = tmp_path / "test_txt_cleaned"
    assert output_dir_1.exists()

    # Second run (should create _txt_cleaned_2)
    run_main(["-c", "Header", "-i", "0", "-d", str(test_dir)])
    output_dir_2 = tmp_path / "test_txt_cleaned_2"
    assert output_dir_2.exists()

    # Third run (should create _txt_cleaned_3)
    run_main(["-c", "Content", "-i", "1", "-d", str(test_dir)])
    output_dir_3 = tmp_path / "test_txt_cleaned_3"
    assert output_dir_3.exists()


@pytest.mark.integration
def test_safe_naming_gibberish_multiple_runs(tmp_path, word_list_file):
    """Test safe naming with gibberish removal across multiple runs."""
    trie_file = tmp_path / "trie.json.gz"
    run_main(["-g", "-w", str(word_list_file), "-o", str(trie_file)])

    test_dir = tmp_path / "test_txt"
    test_dir.mkdir()
    (test_dir / "file.txt").write_text("hello world xyzabc\n")

    # First run
    run_main(["-rg", "-t", str(trie_file), "-d", str(test_dir)])
    assert (tmp_path / "test_txt_cleaned").exists()

    # Second run
    run_main(["-rg", "-t", str(trie_file), "-d", str(test_dir)])
    assert (tmp_path / "test_txt_cleaned_2").exists()


# =============================================================================
# ADDITIONAL ERROR HANDLING TESTS
# =============================================================================

@pytest.mark.integration
def test_error_no_directories(tmp_path):
    """Test error handling when no directories with txt files found."""
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()

    result = run_main(["-p", "-d", str(empty_dir)])

    assert result.returncode == 1
    assert "No directories with .txt files found" in result.stderr


@pytest.mark.integration
def test_error_missing_word_list(tmp_path):
    """Test error when word list file doesn't exist."""
    fake_path = tmp_path / "nonexistent.txt"

    result = run_main(["-g", "-w", str(fake_path)])

    assert result.returncode == 2
    assert "error: Word list file not found" in result.stderr


@pytest.mark.integration
def test_error_missing_trie_file(tmp_path):
    """Test error when trie file doesn't exist."""
    test_dir = tmp_path / "test_txt"
    test_dir.mkdir()
    (test_dir / "file.txt").write_text("test\n")

    fake_trie = tmp_path / "nonexistent_trie.json.gz"

    result = run_main(["-rg", "-t", str(fake_trie), "-d", str(test_dir)])

    assert result.returncode == 2
    assert "error: Word trie JSON file not found" in result.stderr


@pytest.mark.integration
def test_error_c_without_i():
    """Test error when -c provided without -i."""
    result = run_main(["-c", "test"])

    assert result.returncode == 2
    assert "error: Line match string (-c/--line-match-string) requires corresponding line index" in result.stderr


@pytest.mark.integration
def test_error_i_without_c():
    """Test error when -i provided without -c."""
    result = run_main(["-i", "0"])

    assert result.returncode == 2
    assert "error: Line index (-i/--line-index-number) requires corresponding match string" in result.stderr


@pytest.mark.integration
def test_error_mismatched_c_and_i_counts():
    """Test error when -c and -i have different counts."""
    result = run_main(["-c", "test1", "test2", "-i", "0"])

    assert result.returncode == 2
    assert "error: Number of match strings (-c/--line-match-string) must equal number of indices" in result.stderr


@pytest.mark.integration
def test_error_invalid_directory(tmp_path):
    """Test error when specified directory doesn't exist."""
    fake_dir = tmp_path / "nonexistent"

    result = run_main(["-p", "-d", str(fake_dir)])

    assert result.returncode == 2
    assert "error: Specified path is not a directory" in result.stderr


# =============================================================================
# HELP AND INFO TESTS
# =============================================================================

@pytest.mark.integration
def test_help_message():
    """Test that help message works."""
    result = run_main(["--help"])

    assert result.returncode == 0
    assert "usage:" in result.stdout.lower()
    assert "Clean and truncate text files" in result.stdout


@pytest.mark.integration
def test_help_short_flag():
    """Test that -h works for help."""
    result = run_main(["-h"])

    assert result.returncode == 0
    assert "usage:" in result.stdout.lower()


# =============================================================================
# PERFORMANCE TESTS
# =============================================================================

@pytest.mark.integration
@pytest.mark.slow
def test_large_directory(tmp_path):
    """Test processing a large directory with many files."""
    test_dir = tmp_path / "large_txt"
    test_dir.mkdir()

    for i in range(50):
        file_path = test_dir / f"file{i:03d}.txt"
        file_path.write_text(f"Line 1\nLine 2\nLine {i}\n")

    result = run_main(["-p", "-d", str(test_dir)])

    assert result.returncode == 0


@pytest.mark.integration
@pytest.mark.slow
def test_large_files(tmp_path):
    """Test processing large individual files."""
    test_dir = tmp_path / "test_txt"
    test_dir.mkdir()

    large_content = "\n".join(f"Line {i}" for i in range(1000))
    (test_dir / "large.txt").write_text(large_content)

    result = run_main(["-c", "Line 500", "-i", "500", "-d", str(test_dir)])

    assert result.returncode == 0


# =============================================================================
# EDGE CASES
# =============================================================================

@pytest.mark.integration
def test_empty_files(tmp_path):
    """Test processing empty files."""
    test_dir = tmp_path / "test_txt"
    test_dir.mkdir()
    (test_dir / "empty.txt").write_text("")

    result = run_main(["-p", "-d", str(test_dir)])

    assert result.returncode == 0


@pytest.mark.integration
def test_single_line_files(tmp_path):
    """Test processing single line files."""
    test_dir = tmp_path / "test_txt"
    test_dir.mkdir()
    (test_dir / "single.txt").write_text("Only one line")

    result = run_main(["-p", "-d", str(test_dir)])

    assert result.returncode == 0


@pytest.mark.integration
def test_unicode_content(tmp_path):
    """Test processing files with unicode content."""
    test_dir = tmp_path / "test_txt"
    test_dir.mkdir()
    (test_dir / "unicode.txt").write_text("Hello 世界\nPrivet mir\n")

    result = run_main(["-p", "-d", str(test_dir)])

    assert result.returncode == 0


@pytest.mark.integration
def test_special_characters_in_filenames(tmp_path):
    """Test processing files with special characters in names."""
    test_dir = tmp_path / "test_txt"
    test_dir.mkdir()
    (test_dir / "file with spaces.txt").write_text("content\n")
    (test_dir / "file-with-dashes.txt").write_text("content\n")

    result = run_main(["-p", "-d", str(test_dir)])

    assert result.returncode == 0
