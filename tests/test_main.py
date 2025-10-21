#!/usr/bin/env python3
"""
Tests for main CLI functionality.
"""

import logging
from pathlib import Path

import pytest

from main import (
    main,
    parse_arguments,
    positive_int,
    print_redundant_lines_for_directory,
    remove_gibberish_from_directory,
    remove_specific_lines_from_directory,
)


class TestPositiveIntValidator:
    """Tests for positive_int validator function."""

    def test_positive_int_valid(self):
        """Test positive_int with valid positive integer."""
        assert positive_int("5") == 5
        assert positive_int("100") == 100
        assert positive_int("1") == 1

    def test_positive_int_zero(self):
        """Test positive_int with zero."""
        import argparse

        with pytest.raises(argparse.ArgumentTypeError) as excinfo:
            positive_int("0")

        assert "not a positive integer" in str(excinfo.value)

    def test_positive_int_negative(self):
        """Test positive_int with negative number."""
        import argparse

        with pytest.raises(argparse.ArgumentTypeError) as excinfo:
            positive_int("-5")

        assert "not a positive integer" in str(excinfo.value)

    def test_positive_int_invalid_string(self):
        """Test positive_int with non-numeric string."""
        import argparse

        with pytest.raises(argparse.ArgumentTypeError) as excinfo:
            positive_int("abc")

        assert "not a valid integer" in str(excinfo.value)


class TestArgumentParsing:
    """Tests for successful command-line argument parsing."""

    def test_parse_arguments_option1_print_matches(self):
        """Test Option 1: parsing print matches option."""
        args = parse_arguments(["-p"])

        assert args.print_matches is True
        assert args.line_match_string is None
        assert args.remove_gibberish is False
        assert args.generate_trie is False

    def test_parse_arguments_option2_remove_lines(self):
        """Test Option 2: parsing line removal options."""
        args = parse_arguments(["-c", "footer", "header", "-i", "10", "-1"])

        assert args.line_match_string == ["footer", "header"]
        assert args.line_index_number == [10, -1]
        assert args.print_matches is False
        assert args.remove_gibberish is False
        assert args.generate_trie is False

    def test_parse_arguments_option3_remove_gibberish(self, tmp_path):
        """Test Option 3: parsing gibberish removal options."""
        trie = tmp_path / "word_trie.json.gz"
        trie.write_text("")

        args = parse_arguments(["-rg", "-m", "8", "-lgr", "-l", "3", "-t", str(trie)])

        assert args.remove_gibberish is True
        assert args.min_gib_len == 8
        assert args.long_gib_rm is True
        assert args.len_consecutive_gib == 3
        assert args.print_matches is False
        assert args.line_match_string is None
        assert args.generate_trie is False

    def test_parse_arguments_option3_exact_match_only(self, tmp_path):
        """Test Option 3: exact-match-only flag with gibberish removal."""
        trie = tmp_path / "word_trie.json.gz"
        trie.write_text("")

        args = parse_arguments(["-rg", "-e", "-t", str(trie)])

        assert args.remove_gibberish is True
        assert args.exact_match_only is True
        assert args.generate_trie is False

    def test_parse_arguments_option3_defaults(self, tmp_path):
        """Test Option 3: default argument values for gibberish removal."""
        trie = tmp_path / "word_trie.json.gz"
        trie.write_text("")

        args = parse_arguments(["-rg", "-t", str(trie)])

        assert args.remove_gibberish is True
        assert args.min_gib_len == 6
        assert args.exact_match_only is False
        assert args.long_gib_rm is False
        assert args.len_consecutive_gib == 5
        assert args.generate_trie is False

    def test_parse_arguments_option4_generate_trie(self, tmp_path):
        """Test Option 4: parsing generate trie option."""
        word_list = tmp_path / "words.txt"
        word_list.write_text("")

        args = parse_arguments(["-g", "-w", str(word_list)])

        assert args.generate_trie is True
        assert args.word_list == word_list
        assert args.print_matches is False
        assert args.line_match_string is None
        assert args.remove_gibberish is False

    def test_parse_arguments_option4_with_output_and_exact_match(self, tmp_path):
        """Test Option 4: generate trie with custom output path and exact-match-only."""
        word_list = tmp_path / "words.txt"
        word_list.write_text("")
        output_trie = tmp_path / "custom_trie.json.gz"

        args = parse_arguments(["-g", "-w", str(word_list), "-o", str(output_trie), "-e"])

        assert args.generate_trie is True
        assert args.word_list == word_list
        assert args.output_trie == output_trie
        assert args.exact_match_only is True

    def test_parse_arguments_verbose(self):
        """Test verbose flag."""
        args = parse_arguments(["-p", "-v"])

        assert args.verbose is True

    def test_parse_arguments_directory(self, tmp_path):
        """Test directory specification."""
        test_dir = tmp_path / "test_dir"
        test_dir.mkdir()

        args = parse_arguments(["-p", "-d", str(test_dir)])

        assert args.directory == test_dir


class TestArgumentParsingErrors:
    """Tests for argument parsing error cases."""

    def test_parse_arguments_error_no_operation(self, capsys):
        """Test error: no operation specified."""
        with pytest.raises(SystemExit) as excinfo:
            parse_arguments([])
        captured = capsys.readouterr()

        assert excinfo.value.code == 2
        assert "No operation specified" in captured.err

    def test_parse_arguments_error_multiple_operations_option1_option2(self, capsys):
        """Test error: Option 1 and Option 2 cannot be used together."""
        with pytest.raises(SystemExit) as excinfo:
            parse_arguments(["-p", "-c", "footer", "-i", "-1"])
        captured = capsys.readouterr()

        assert excinfo.value.code == 2
        assert "Only one operation can be performed at a time" in captured.err

    def test_parse_arguments_error_multiple_operations_option1_option3(self, tmp_path, capsys):
        """Test error: Option 1 and Option 3 cannot be used together."""
        trie = tmp_path / "word_trie.json.gz"
        trie.write_text("")

        with pytest.raises(SystemExit) as excinfo:
            parse_arguments(["-p", "-rg", "-t", str(trie)])
        captured = capsys.readouterr()

        assert excinfo.value.code == 2
        assert "Only one operation can be performed at a time" in captured.err

    def test_parse_arguments_error_multiple_operations_option1_option4(self, tmp_path, capsys):
        """Test error: Option 1 and Option 4 cannot be used together."""
        word_list = tmp_path / "words.txt"
        word_list.write_text("")

        with pytest.raises(SystemExit) as excinfo:
            parse_arguments(["-p", "-g", "-w", str(word_list)])
        captured = capsys.readouterr()

        assert excinfo.value.code == 2
        assert "Only one operation can be performed at a time" in captured.err

    def test_parse_arguments_error_multiple_operations_option2_option3(self, tmp_path, capsys):
        """Test error: Option 2 and Option 3 cannot be used together."""
        trie = tmp_path / "word_trie.json.gz"
        trie.write_text("")

        with pytest.raises(SystemExit) as excinfo:
            parse_arguments(["-c", "footer", "-i", "-1", "-rg", "-t", str(trie)])
        captured = capsys.readouterr()

        assert excinfo.value.code == 2
        assert "Only one operation can be performed at a time" in captured.err

    def test_parse_arguments_error_multiple_operations_option2_option4(self, tmp_path, capsys):
        """Test error: Option 2 and Option 4 cannot be used together."""
        word_list = tmp_path / "words.txt"
        word_list.write_text("")

        with pytest.raises(SystemExit) as excinfo:
            parse_arguments(["-c", "footer", "-i", "-1", "-g", "-w", str(word_list)])
        captured = capsys.readouterr()

        assert excinfo.value.code == 2
        assert "Only one operation can be performed at a time" in captured.err

    def test_parse_arguments_error_multiple_operations_option3_option4(self, tmp_path, capsys):
        """Test error: Option 3 and Option 4 cannot be used together."""
        trie = tmp_path / "word_trie.json.gz"
        trie.write_text("")
        word_list = tmp_path / "words.txt"
        word_list.write_text("")

        with pytest.raises(SystemExit) as excinfo:
            parse_arguments(["-rg", "-t", str(trie), "-g", "-w", str(word_list)])
        captured = capsys.readouterr()

        assert excinfo.value.code == 2
        assert "Only one operation can be performed at a time" in captured.err

    def test_parse_arguments_error_option2_match_without_index(self, capsys):
        """Test error: Option 2 requires both -c and -i."""
        with pytest.raises(SystemExit) as excinfo:
            parse_arguments(["-c", "footer"])
        captured = capsys.readouterr()

        assert excinfo.value.code == 2
        assert "requires corresponding line index" in captured.err

    def test_parse_arguments_error_option2_index_without_match(self, capsys):
        """Test error: Option 2 requires both -c and -i."""
        with pytest.raises(SystemExit) as excinfo:
            parse_arguments(["-i", "-1"])
        captured = capsys.readouterr()

        assert excinfo.value.code == 2
        assert "requires corresponding match string" in captured.err

    def test_parse_arguments_error_option2_mismatched_count(self, capsys):
        """Test error: Option 2 requires equal number of match strings and indices."""
        with pytest.raises(SystemExit) as excinfo:
            parse_arguments(["-c", "footer", "header", "-i", "-1"])  # 2 strings, 1 index
        captured = capsys.readouterr()

        assert excinfo.value.code == 2
        assert "must equal number of" in captured.err

    def test_parse_arguments_error_option3_missing_trie_file(self, tmp_path, capsys):
        """Test error: Option 3 requires valid trie file."""
        nonexistent_trie = tmp_path / "nonexistent" / "trie.json.gz"

        with pytest.raises(SystemExit) as excinfo:
            parse_arguments(["-rg", "-t", str(nonexistent_trie)])
        captured = capsys.readouterr()

        assert excinfo.value.code == 2
        assert "Word trie JSON file not found" in captured.err

    def test_parse_arguments_error_option3_invalid_min_gib_len(self, tmp_path, capsys):
        """Test error: Option 3 -m requires positive integer."""
        trie = tmp_path / "word_trie.json.gz"
        trie.write_text("")

        with pytest.raises(SystemExit) as excinfo:
            parse_arguments(["-rg", "-m", "0", "-t", str(trie)])
        captured = capsys.readouterr()

        assert excinfo.value.code == 2
        assert "not a positive integer" in captured.err

    def test_parse_arguments_error_option3_invalid_len_consecutive(self, tmp_path, capsys):
        """Test error: Option 3 -l requires positive integer."""
        trie = tmp_path / "word_trie.json.gz"
        trie.write_text("")

        with pytest.raises(SystemExit) as excinfo:
            parse_arguments(["-rg", "-l", "-1", "-t", str(trie)])
        captured = capsys.readouterr()

        assert excinfo.value.code == 2
        assert "not a positive integer" in captured.err

    def test_parse_arguments_error_option4_missing_word_list(self, tmp_path, capsys):
        """Test error: Option 4 requires valid word list file."""
        nonexistent_word_list = tmp_path / "nonexistent" / "words.txt"

        with pytest.raises(SystemExit) as excinfo:
            parse_arguments(["-g", "-w", str(nonexistent_word_list)])
        captured = capsys.readouterr()

        assert excinfo.value.code == 2
        assert "Word list file not found" in captured.err

    def test_parse_arguments_error_invalid_directory(self, tmp_path, capsys):
        """Test error: -d requires valid directory."""
        nonexistent_directory = tmp_path / "nonexistent" / "directory"

        with pytest.raises(SystemExit) as excinfo:
            parse_arguments(["-p", "-d", str(nonexistent_directory)])
        captured = capsys.readouterr()

        assert excinfo.value.code == 2
        assert "not a directory" in captured.err

    def test_parse_arguments_error_check_cleaned_without_print_matches(self, tmp_path, capsys):
        """Test error: --check-cleaned requires -p/--print-matches."""
        trie = tmp_path / "word_trie.json.gz"
        trie.write_text("")

        with pytest.raises(SystemExit) as excinfo:
            parse_arguments(["-rg", "--check-cleaned", "-t", str(trie)])
        captured = capsys.readouterr()

        assert excinfo.value.code == 2
        assert "--check-cleaned requires -p/--print-matches" in captured.err


class TestPrintRedundantLinesForDirectory:
    """Unit tests for print_redundant_lines_for_directory function."""

    def test_print_redundant_lines_with_results(self, mocker, caplog):
        """Test printing redundant lines when found."""
        dir_path = Path("/test/dir")

        mock_get_files = mocker.patch("main.get_txt_files")
        mock_get_files.return_value = [Path("/test/file1.txt"), Path("/test/file2.txt")]

        mock_find = mocker.patch("main.find_redundant_lines")
        mock_find.return_value = [
            ("Line content", 0, 10),
            ("Another line", -1, 8),
        ]

        with caplog.at_level(logging.INFO, logger="main"):
            print_redundant_lines_for_directory(dir_path)

        mock_get_files.assert_called_once_with(dir_path)
        mock_find.assert_called_once()
        assert "Line at index 0 (appears 10 times):" in caplog.text
        assert "Line at index -1 (appears 8 times):" in caplog.text

    def test_print_redundant_lines_no_results(self, mocker, caplog):
        """Test when no redundant lines found."""
        dir_path = Path("/test/dir")

        mock_get_files = mocker.patch("main.get_txt_files")
        mock_get_files.return_value = [Path("/test/file1.txt")]

        mock_find = mocker.patch("main.find_redundant_lines")
        mock_find.return_value = []

        with caplog.at_level(logging.INFO, logger="main"):
            print_redundant_lines_for_directory(dir_path)

        assert "No redundant lines found" in caplog.messages

    def test_print_redundant_lines_no_txt_files(self, mocker, caplog):
        """Test when no .txt files found in directory."""
        dir_path = Path("/test/dir")

        mock_get_files = mocker.patch("main.get_txt_files")
        mock_get_files.return_value = []

        with caplog.at_level(logging.INFO, logger="main"):
            print_redundant_lines_for_directory(dir_path)

        assert "No .txt files to analyze in /test/dir (directory may be empty, inaccessible, or not exist)" in caplog.messages


class TestRemoveSpecificLinesFromDirectory:
    """Unit tests for remove_specific_lines_from_directory function."""

    def test_remove_specific_lines_success(self, mocker):
        """Test successful line removal from files."""
        dir_path = Path("/test/dir")
        match_strings = ["footer"]
        line_indices = [-1]

        mock_process = mocker.patch("main.process_directory_files")
        mock_process.return_value = 2  # Indicate 2 files processed

        success = remove_specific_lines_from_directory(dir_path, match_strings, line_indices)

        assert success is True
        mock_process.assert_called_once()

    def test_remove_specific_lines_success_with_debug_log(self, mocker, caplog):
        """Test successful line removal with debug log message verification."""
        dir_path = Path("/test/dir")
        match_strings = ["footer"]
        line_indices = [-1]

        mock_process = mocker.patch("main.process_directory_files")
        mock_process.return_value = 2  # Indicate 2 files processed

        with caplog.at_level(logging.DEBUG, logger="main"):
            success = remove_specific_lines_from_directory(dir_path, match_strings, line_indices)

        assert success is True
        assert "Checking files to remove lines from: /test/dir" in caplog.messages
        assert "Successfully processed 2 files from /test/dir" in caplog.messages


class TestRemoveGibberishFromDirectory:
    """Unit tests for remove_gibberish_from_directory function."""

    def test_remove_gibberish_success(self, mocker):
        """Test successful gibberish removal."""
        dir_path = Path("/test/dir")

        mock_process = mocker.patch("main.process_directory_files")
        mock_process.return_value = 1  # Indicate 1 file processed

        mock_trie = mocker.Mock()

        result = remove_gibberish_from_directory(
            dir_path,
            mock_trie,
            min_gib_len=6,
            exact_match_only=False,
            long_gib_rm=False,
            len_consecutive_gib=5,
        )

        assert result is True
        mock_process.assert_called_once()

    def test_remove_gibberish_success_with_debug_log(self, mocker, caplog):
        """Test successful gibberish removal with debug log message verification."""
        dir_path = Path("/test/dir")

        mock_process = mocker.patch("main.process_directory_files")
        mock_process.return_value = 3  # Indicate 3 files processed

        mock_trie = mocker.Mock()

        with caplog.at_level(logging.DEBUG, logger="main"):
            result = remove_gibberish_from_directory(
                dir_path,
                mock_trie,
                min_gib_len=6,
                exact_match_only=False,
                long_gib_rm=False,
                len_consecutive_gib=5,
            )

        assert result is True
        assert "Successfully cleaned gibberish from 3 files from /test/dir" in caplog.messages


class TestMainOption4GenerateTrie:
    """Integration tests for main() with Option 4: Generate trie."""

    def test_main_generate_trie_success(self, mocker, tmp_path):
        """Test successful trie generation."""
        word_list = tmp_path / "words.txt"
        word_list.write_text("")

        mock_generate = mocker.patch("main.generate_and_save_trie")
        mock_generate.return_value = True

        result = main(["-g", "-w", str(word_list)])

        assert result == 0
        mock_generate.assert_called_once()

    def test_main_generate_trie_failure(self, mocker, tmp_path):
        """Test failed trie generation."""
        word_list = tmp_path / "words.txt"
        word_list.write_text("")

        mock_generate = mocker.patch("main.generate_and_save_trie")
        mock_generate.return_value = False

        result = main(["-g", "-w", str(word_list)])

        assert result == 1

    def test_main_generate_trie_with_exact_match(self, mocker, tmp_path):
        """Test trie generation with exact_match_only flag."""
        word_list = tmp_path / "words.txt"
        word_list.write_text("")

        mock_generate = mocker.patch("main.generate_and_save_trie")
        mock_generate.return_value = True

        result = main(["-g", "-e", "-w", str(word_list)])

        assert result == 0
        call_args = mock_generate.call_args
        assert call_args.kwargs.get("exact_match_only") is True


class TestMainOption1PrintMatches:
    """Integration tests for main() with Option 1: Print redundant lines."""

    def test_main_print_matches(self, mocker):
        """Test main with print matches option."""
        mock_get_dirs = mocker.patch("main.get_txt_directories")
        mock_get_dirs.return_value = [Path("/test/dir1")]

        mock_print = mocker.patch("main.print_redundant_lines_for_directory")

        result = main(["-p"])

        assert result == 0
        mock_print.assert_called_once()


class TestMainOption2RemoveLines:
    """Integration tests for main() with Option 2: Remove specific lines."""

    def test_main_remove_lines(self, mocker, caplog):
        """Test main with line removal."""
        mock_get_dirs = mocker.patch("main.get_txt_directories")
        mock_get_dirs.return_value = [Path("/test/dir1")]

        mock_remove = mocker.patch("main.remove_specific_lines_from_directory")
        mock_remove.return_value = True  # Indicate success

        with caplog.at_level(logging.INFO, logger="main"):
            result = main(["-c", "footer", "-i", "-1"])

        assert result == 0
        mock_remove.assert_called_once()
        assert "Line removal complete" in caplog.messages

    def test_main_remove_lines_multiple_directories(self, mocker, caplog):
        """Test line removal across multiple directories."""
        mock_get_dirs = mocker.patch("main.get_txt_directories")
        mock_remove = mocker.patch("main.remove_specific_lines_from_directory")

        mock_get_dirs.return_value = [
            Path("/test/dir1"),
            Path("/test/dir2"),
            Path("/test/dir3"),
        ]
        # First two succeed, third fails
        mock_remove.side_effect = [True, True, False]

        with caplog.at_level(logging.INFO, logger="main"):
            result = main(["-c", "footer", "-i", "-1"])

        assert result == 0
        assert mock_remove.call_count == 3
        assert "Line removal complete" in caplog.messages

    def test_main_remove_lines_all_fail(self, mocker, caplog):
        """Test line removal when all directories fail."""
        mock_get_dirs = mocker.patch("main.get_txt_directories")
        mock_remove = mocker.patch("main.remove_specific_lines_from_directory")

        mock_get_dirs.return_value = [Path("/test/dir1"), Path("/test/dir2")]
        mock_remove.return_value = False  # All fail

        with caplog.at_level(logging.INFO, logger="main"):
            result = main(["-c", "footer", "-i", "-1"])

        # Should still return 0, but no completion message
        assert result == 0
        assert "Line removal complete" not in caplog.messages


class TestMainOption3RemoveGibberish:
    """Integration tests for main() with Option 3: Remove gibberish text."""

    def test_main_remove_gibberish(self, mocker, tmp_path, caplog):
        """Test main with gibberish removal."""
        trie = tmp_path / "word_trie.json.gz"
        trie.write_text("")

        mock_get_dirs = mocker.patch("main.get_txt_directories")
        mock_get_dirs.return_value = [Path("/test/dir1")]

        mock_load_trie = mocker.patch("main.Trie.load_from_json")

        mock_remove = mocker.patch("main.remove_gibberish_from_directory")
        mock_remove.return_value = True

        mock_trie = mocker.Mock()
        mock_trie.exact_match_only = False
        mock_load_trie.return_value = mock_trie

        with caplog.at_level(logging.INFO, logger="main"):
            result = main(["-rg", "-t", str(trie)])

        assert result == 0
        mock_load_trie.assert_called_once()
        mock_remove.assert_called_once()
        assert "Gibberish removal complete" in caplog.messages

    def test_main_remove_gibberish_with_all_options(self, mocker, tmp_path, caplog):
        """Test gibberish removal with all CLI options."""
        trie = tmp_path / "word_trie.json.gz"
        trie.write_text("")

        mock_get_dirs = mocker.patch("main.get_txt_directories")
        mock_get_dirs.return_value = [Path("/test/dir")]

        mock_load_trie = mocker.patch("main.Trie.load_from_json")

        mock_remove = mocker.patch("main.remove_gibberish_from_directory")
        mock_remove.return_value = True

        mock_trie = mocker.Mock()
        mock_trie.exact_match_only = False
        mock_load_trie.return_value = mock_trie

        with caplog.at_level(logging.INFO, logger="main"):
            result = main(["-rg", "-m", "8", "-lgr", "-l", "3", "-t", str(trie)])

        assert result == 0
        mock_remove.assert_called_once()
        call_args = mock_remove.call_args
        assert call_args[0][1] == mock_trie  # word_trie
        assert call_args[0][2] == 8  # min_gib_len
        assert call_args[0][3] is False  # exact_match_only
        assert call_args[0][4] is True  # long_gib_rm
        assert call_args[0][5] == 3  # len_consecutive_gib
        assert "Gibberish removal complete" in caplog.messages

    def test_main_remove_gibberish_load_error(self, mocker, tmp_path):
        """Test main with trie loading error."""
        trie = tmp_path / "word_trie.json.gz"
        trie.write_text("")

        mock_get_dirs = mocker.patch("main.get_txt_directories")
        mock_get_dirs.return_value = [Path("/test/dir")]

        mock_load_trie = mocker.patch("main.Trie.load_from_json")
        mock_load_trie.side_effect = Exception("Failed to load")

        result = main(["-rg", "-t", str(trie)])

        assert result == 1

    def test_main_remove_gibberish_exact_match_mismatch(self, mocker, tmp_path):
        """Test main with exact_match_only mismatch."""
        trie = tmp_path / "word_trie.json.gz"
        trie.write_text("")

        mock_get_dirs = mocker.patch("main.get_txt_directories")
        mock_get_dirs.return_value = [Path("/test/dir")]

        mock_load_trie = mocker.patch("main.Trie.load_from_json")

        mock_log_mismatch = mocker.patch("main.log_end_matching_mismatch")

        mock_trie = mocker.Mock()
        mock_trie.exact_match_only = True  # Trie has exact_match_only=True
        mock_load_trie.return_value = mock_trie

        result = main(["-rg", "-t", str(trie)])  # Default is exact_match_only=False

        assert result == 1
        mock_log_mismatch.assert_called_once()

    def test_main_remove_gibberish_no_successful_directories(self, mocker, tmp_path, caplog):
        """Test gibberish removal with no successful directory processing."""
        trie = tmp_path / "word_trie.json.gz"
        trie.write_text("")

        mock_get_dirs = mocker.patch("main.get_txt_directories")
        mock_get_dirs.return_value = [Path("/test/dir1"), Path("/test/dir2")]

        mock_load_trie = mocker.patch("main.Trie.load_from_json")

        mock_remove = mocker.patch("main.remove_gibberish_from_directory")
        mock_remove.return_value = False

        mock_trie = mocker.Mock()
        mock_trie.exact_match_only = False
        mock_load_trie.return_value = mock_trie

        with caplog.at_level(logging.INFO, logger="main"):
            result = main(["-rg", "-t", str(trie)])

        # Should still return 0 (success), but no success message
        assert result == 0
        assert "Gibberish removal complete" not in caplog.messages


class TestMainExceptionHandling:
    """Tests for exception handling and edge cases in main function."""

    def test_main_unexpected_exception_verbose(self, mocker, caplog):
        """Test main with unexpected exception in verbose mode."""
        mock_get_dirs = mocker.patch("main.get_txt_directories")
        mock_get_dirs.side_effect = RuntimeError("Unexpected error")

        with caplog.at_level(logging.DEBUG):
            result = main(["-p", "-v"])

        assert result == 1
        assert "Unexpected error" in caplog.text
        assert "(use --verbose for stack trace)" not in caplog.text

    def test_main_unexpected_exception_non_verbose(self, mocker, caplog):
        """Test main with unexpected exception in non-verbose mode."""
        mock_get_dirs = mocker.patch("main.get_txt_directories")
        mock_get_dirs.side_effect = RuntimeError("Unexpected error")

        with caplog.at_level(logging.ERROR):
            result = main(["-p"])

        assert result == 1
        assert "Unexpected error" in caplog.text
        assert "(use --verbose for stack trace)" in caplog.text

    def test_main_no_directories(self, mocker, caplog):
        """Test main when no directories found."""
        mock_get_dirs = mocker.patch("main.get_txt_directories")
        mock_get_dirs.return_value = []

        with caplog.at_level(logging.ERROR, logger="main"):
            result = main(["-p"])

        assert result == 1
        assert "No directories with .txt files found" in caplog.messages

    def test_main_with_specific_directory(self, mocker, tmp_path):
        """Test main with specific directory argument."""
        test_dir = tmp_path / "specific_dir"
        test_dir.mkdir()

        mock_get_dirs = mocker.patch("main.get_txt_directories")
        mock_get_dirs.return_value = [test_dir]

        _mock_print = mocker.patch("main.print_redundant_lines_for_directory")

        result = main(["-p", "-d", str(test_dir)])

        assert result == 0
        mock_get_dirs.assert_called_once()
