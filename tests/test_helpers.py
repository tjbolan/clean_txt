#!/usr/bin/env python3
"""
Tests for helper functions and data structures.
"""

import logging
from pathlib import Path

from helpers import (
    Trie,
    TrieNode,
    check_word_validity,
    find_redundant_lines,
    generate_and_save_trie,
    get_safe_output_directory,
    get_safe_trie_output_path,
    get_txt_directories,
    get_txt_files,
    load_word_list,
    log_end_matching_mismatch,
    log_no_word_trie,
    process_and_save_file,
    process_directory_files,
    process_text_remove_gibberish,
    remove_lines_from_content,
    remove_punctuation,
)

# =====================================================================
# === SECTION 1: TRIE DATA STRUCTURE =================================
# =====================================================================


class TestTrieNode:
    """Tests for TrieNode class."""

    def test_initialization(self):
        """Test TrieNode initialization."""
        node = TrieNode()
        assert node.children == {}
        assert node.is_end_of_word is False


class TestTrie:
    """Tests for Trie data structure."""

    def test_initialization_without_partial_matching(self):
        """Test Trie initialization without partial matching (disabled)."""
        trie = Trie(exact_match_only=True)
        assert trie.root is not None
        assert not hasattr(trie, "root_rev")
        assert trie.exact_match_only is True

    def test_initialization_with_partial_matching(self):
        """Test Trie initialization with partial matching (enabled)."""
        trie = Trie(exact_match_only=False)
        assert trie.root is not None
        assert trie.root_rev is not None
        assert trie.exact_match_only is False

    def test_insert_and_search_word(self):
        """Test inserting and searching for words."""
        trie = Trie()
        trie.insert("test")
        trie.insert("testing")

        assert trie.is_word("test") is True
        assert trie.is_word("testing") is True
        assert trie.is_word("tes") is False
        assert trie.is_word("testin") is False

    def test_is_word_with_punctuation(self):
        """Test word search handles punctuation."""
        trie = Trie()
        trie.insert("hello")

        assert trie.is_word("hello!") is True
        assert trie.is_word("hello.") is True
        assert trie.is_word("hello,") is True

    def test_matches_start_or_end(self):
        """Test prefix and suffix matching."""
        trie = Trie(exact_match_only=False)
        trie.insert("testing")
        trie.insert("contest")

        assert trie.matches_start_or_end("test") is True  # Prefix
        assert trie.matches_start_or_end("ing") is True  # Suffix
        assert trie.matches_start_or_end("xyz") is False

    def test_matches_start_or_end_disabled(self):
        """Test that matches_start_or_end is not used when exact_match_only is True.

        Note: Since matches_start_or_end is only called when exact_match_only=False,
        this test verifies that a Trie with exact_match_only=True doesn't have root_rev."""
        trie = Trie(exact_match_only=True)
        trie.insert("testing")

        # When exact_match_only is True, root_rev should not exist
        assert not hasattr(trie, "root_rev")


class TestTrieSerialization:
    """Tests for Trie serialization and deserialization."""

    def test_trie_to_dict_and_from_dict(self):
        """Test converting Trie to dict and back."""
        trie = Trie(exact_match_only=False)
        trie.insert("hello")
        trie.insert("world")
        trie.insert("test")

        trie_dict = trie.to_dict()

        assert "version" in trie_dict
        assert "exact_match_only" in trie_dict
        assert "root" in trie_dict
        assert "root_rev" in trie_dict  # Should have reverse tree
        assert trie_dict["exact_match_only"] is False

        # Forward tree: h -> e -> l -> l -> o -> $
        assert "h" in trie_dict["root"]  # type: ignore[operator]
        assert "e" in trie_dict["root"]["h"]  # type: ignore[operator,index]
        assert "l" in trie_dict["root"]["h"]["e"]  # type: ignore[operator,index]
        assert "l" in trie_dict["root"]["h"]["e"]["l"]  # type: ignore[operator,index]
        assert "o" in trie_dict["root"]["h"]["e"]["l"]["l"]  # type: ignore[operator,index]
        assert "$" in trie_dict["root"]["h"]["e"]["l"]["l"]["o"]  # type: ignore[operator,index]
        assert trie_dict["root"]["h"]["e"]["l"]["l"]["o"]["$"] is True  # type: ignore[index]

        # Reverse tree: o -> l -> l -> e -> h
        assert "o" in trie_dict["root_rev"]  # type: ignore[operator]
        assert "l" in trie_dict["root_rev"]["o"]  # type: ignore[operator,index]
        assert "l" in trie_dict["root_rev"]["o"]["l"]  # type: ignore[operator,index]
        assert "e" in trie_dict["root_rev"]["o"]["l"]["l"]  # type: ignore[operator,index]
        assert "h" in trie_dict["root_rev"]["o"]["l"]["l"]["e"]  # type: ignore[operator,index]

        # Convert back from dict
        restored_trie = Trie.from_dict(trie_dict)

        assert restored_trie.is_word("hello") is True
        assert restored_trie.is_word("world") is True
        assert restored_trie.is_word("test") is True
        assert restored_trie.exact_match_only is False

    def test_trie_to_dict_exact_match_only(self):
        """Test Trie serialization with exact_match_only=True."""
        trie = Trie(exact_match_only=True)
        trie.insert("hello")

        trie_dict = trie.to_dict()

        assert trie_dict["exact_match_only"] is True
        assert "root_rev" not in trie_dict  # Should NOT have reverse tree

        # Convert back
        restored_trie = Trie.from_dict(trie_dict)
        assert restored_trie.exact_match_only is True
        assert restored_trie.is_word("hello") is True

    def test_trie_save_and_load_json(self, tmp_path):
        """Test saving and loading Trie to/from JSON file."""
        trie = Trie(exact_match_only=False)
        trie.insert("python")
        trie.insert("code")
        trie.insert("testing")

        json_file = tmp_path / "test_trie.json.gz"
        trie.save_to_json(json_file)

        assert json_file.exists()

        loaded_trie = Trie.load_from_json(json_file)

        assert loaded_trie.is_word("python") is True
        assert loaded_trie.is_word("code") is True
        assert loaded_trie.is_word("testing") is True
        assert loaded_trie.exact_match_only is False

    def test_trie_load_from_nonexistent_file(self, tmp_path):
        """Test loading Trie from nonexistent file."""
        import pytest

        nonexistent = tmp_path / "nonexistent.json.gz"

        with pytest.raises(FileNotFoundError):
            Trie.load_from_json(nonexistent)


# =====================================================================
# === SECTION 2: FILE I/O UTILITIES ==================================
# =====================================================================


class TestFileOperations:
    """Tests for file operation functions."""

    def test_get_txt_directories(self, tmp_path):
        """Test finding directories with .txt files."""
        (tmp_path / "dir1").mkdir()
        (tmp_path / "dir2").mkdir()
        (tmp_path / "dir3").mkdir()

        (tmp_path / "dir1" / "file1.txt").touch()
        (tmp_path / "dir2" / "file2.txt").touch()
        (tmp_path / "dir3" / "file3.pdf").touch()  # Not a txt file

        dirs = get_txt_directories(tmp_path)

        assert len(dirs) == 2
        assert tmp_path / "dir1" in dirs
        assert tmp_path / "dir2" in dirs
        assert tmp_path / "dir3" not in dirs

    def test_get_txt_files(self, tmp_path):
        """Test getting sorted list of .txt files."""
        (tmp_path / "b.txt").touch()
        (tmp_path / "a.txt").touch()
        (tmp_path / "c.txt").touch()
        (tmp_path / "d.pdf").touch()  # Not a txt file

        files = get_txt_files(tmp_path)

        assert len(files) == 3
        assert files[0].name == "a.txt"
        assert files[1].name == "b.txt"
        assert files[2].name == "c.txt"

    def test_get_txt_files_error_handling(self, tmp_path):
        """Test error handling in get_txt_files."""
        non_existent = tmp_path / "non_existent"
        files = get_txt_files(non_existent)
        # Non-existent directory returns empty list (glob doesn't raise exception)
        assert files == []


class TestDirectoryIgnorePatterns:
    """Tests for directory ignore patterns."""

    def test_get_txt_directories_with_ignore_file(self, tmp_path, monkeypatch):
        """Test get_txt_directories respects ignore file."""
        monkeypatch.chdir(tmp_path)

        config_dir = tmp_path / "config"
        config_dir.mkdir()
        ignore_file = config_dir / "directoriesignore.txt"
        ignore_file.write_text(".git\n__pycache__\nnode_modules\n")

        (tmp_path / "good").mkdir()
        (tmp_path / "good" / "file.txt").write_text("content")

        (tmp_path / ".git").mkdir()
        (tmp_path / ".git" / "file.txt").write_text("content")

        (tmp_path / "__pycache__").mkdir()
        (tmp_path / "__pycache__" / "file.txt").write_text("content")

        dirs = get_txt_directories()

        # Should only include "good" directory
        dir_names = [d.name for d in dirs]
        assert "good" in dir_names
        assert ".git" not in dir_names
        assert "__pycache__" not in dir_names

    def test_get_txt_directories_with_ignore_file_debug_log(self, tmp_path, monkeypatch, caplog):
        """Test get_txt_directories logs debug message for loaded ignore patterns."""
        monkeypatch.chdir(tmp_path)

        config_dir = tmp_path / "config"
        config_dir.mkdir()
        ignore_file = config_dir / "directoriesignore.txt"
        ignore_file.write_text(".git\n__pycache__\nnode_modules\n")

        (tmp_path / "good").mkdir()
        (tmp_path / "good" / "file.txt").write_text("content")

        with caplog.at_level(logging.DEBUG, logger="helpers"):
            _dirs = get_txt_directories()

        assert "Loaded 3 ignore patterns from" in caplog.messages[0]

    def test_get_txt_directories_ignoring_directory_debug_log(self, tmp_path, monkeypatch, caplog):
        """Test get_txt_directories logs debug message for ignored directories."""
        monkeypatch.chdir(tmp_path)

        config_dir = tmp_path / "config"
        config_dir.mkdir()
        ignore_file = config_dir / "directoriesignore.txt"
        ignore_file.write_text(".git\n")

        (tmp_path / "good").mkdir()
        (tmp_path / "good" / "file.txt").write_text("content")

        (tmp_path / ".git").mkdir()
        (tmp_path / ".git" / "file.txt").write_text("content")

        with caplog.at_level(logging.DEBUG, logger="helpers"):
            _dirs = get_txt_directories()

        assert f"Ignoring directory: {tmp_path}/.git" in caplog.messages

    def test_get_txt_directories_without_ignore_file(self, tmp_path):
        """Test get_txt_directories when no ignore file exists."""
        (tmp_path / "dir1").mkdir()
        (tmp_path / "dir1" / "file.txt").write_text("content")

        dirs = get_txt_directories(tmp_path)

        assert len(dirs) == 1

    def test_get_txt_directories_check_cleaned_flag(self, tmp_path, monkeypatch):
        """Test get_txt_directories with check_cleaned flag."""
        monkeypatch.chdir(tmp_path)

        # Create config directory with ignore file
        config_dir = tmp_path / "config"
        config_dir.mkdir()
        ignore_file = config_dir / "directoriesignore.txt"
        ignore_file.write_text("*_txt_cleaned\n*_txt_cleaned_[0-9]*\n")

        # Create regular directory
        (tmp_path / "original").mkdir()
        (tmp_path / "original" / "file.txt").write_text("content")

        # Create cleaned directories
        (tmp_path / "original_txt_cleaned").mkdir()
        (tmp_path / "original_txt_cleaned" / "file.txt").write_text("content")

        (tmp_path / "original_txt_cleaned_2").mkdir()
        (tmp_path / "original_txt_cleaned_2" / "file.txt").write_text("content")

        # Test with check_cleaned=False (default) - should exclude cleaned directories
        dirs_excluded = get_txt_directories(check_cleaned=False)
        dir_names_excluded = [d.name for d in dirs_excluded]
        assert "original" in dir_names_excluded
        assert "original_txt_cleaned" not in dir_names_excluded
        assert "original_txt_cleaned_2" not in dir_names_excluded

        # Test with check_cleaned=True - should include cleaned directories
        dirs_included = get_txt_directories(check_cleaned=True)
        dir_names_included = [d.name for d in dirs_included]
        assert "original" in dir_names_included
        assert "original_txt_cleaned" in dir_names_included
        assert "original_txt_cleaned_2" in dir_names_included


class TestTextProcessing:
    """Tests for text processing functions."""

    def test_remove_punctuation(self):
        """Test punctuation removal."""
        assert remove_punctuation("Hello!") == "Hello"
        assert remove_punctuation("world.") == "world"
        assert remove_punctuation("test,") == "test"
        assert remove_punctuation("test@example.com") == "testexamplecom"
        assert remove_punctuation("a-b_c.d") == "abcd"
        assert remove_punctuation("123") == "123"
        assert remove_punctuation("") == ""


class TestSafeOutputPaths:
    """Tests for safe output path generation."""

    def test_get_safe_output_directory_basic(self, tmp_path):
        """Test basic safe output directory generation."""
        dir_path = tmp_path / "test_txt"
        result = get_safe_output_directory(dir_path)

        assert result.name == "test_txt_cleaned"
        assert result.parent == tmp_path

    def test_get_safe_output_directory_without_txt_suffix(self, tmp_path):
        """Test safe output directory for directory without _txt suffix."""
        dir_path = tmp_path / "documents"
        result = get_safe_output_directory(dir_path)

        assert result.name == "documents_txt_cleaned"

    def test_get_safe_output_directory_existing(self, tmp_path):
        """Test safe output directory when base path exists."""
        dir_path = tmp_path / "test_txt"
        expected_base = tmp_path / "test_txt_cleaned"
        expected_base.mkdir()

        result = get_safe_output_directory(dir_path)

        assert result.name == "test_txt_cleaned_2"

    def test_get_safe_output_directory_multiple_existing(self, tmp_path):
        """Test safe output directory with multiple numbered versions."""
        dir_path = tmp_path / "test_txt"
        (tmp_path / "test_txt_cleaned").mkdir()
        (tmp_path / "test_txt_cleaned_2").mkdir()
        (tmp_path / "test_txt_cleaned_3").mkdir()

        result = get_safe_output_directory(dir_path)

        assert result.name == "test_txt_cleaned_4"


class TestProcessAndSaveFile:
    """Tests for process_and_save_file function."""

    def test_process_and_save_file_with_string(self, tmp_path):
        """Test saving processed content as string."""
        input_file = tmp_path / "input.txt"

        output_dir = tmp_path / "output"
        output_dir.mkdir()

        content = "processed content"

        result = process_and_save_file(input_file, content, output_dir)

        assert result is True
        output_file = output_dir / "input.txt"
        assert output_file.exists()
        assert "processed content" in output_file.read_text()

    def test_process_and_save_file_with_list(self, tmp_path):
        """Test saving processed content as list of lines."""
        input_file = tmp_path / "input.txt"
        output_dir = tmp_path / "output"
        output_dir.mkdir()

        content = ["line1\n", "line2\n", "line3\n"]

        result = process_and_save_file(input_file, content, output_dir)

        assert result is True
        output_file = output_dir / "input.txt"
        assert output_file.exists()
        saved_content = output_file.read_text()
        assert "line1" in saved_content
        assert "line2" in saved_content

    def test_process_and_save_file_with_none(self, tmp_path):
        """Test process_and_save_file with None content."""
        input_file = tmp_path / "input.txt"
        output_dir = tmp_path / "output"
        output_dir.mkdir()

        result = process_and_save_file(input_file, None, output_dir)

        assert result is False

    def test_process_and_save_file_adds_newline_to_string(self, tmp_path):
        """Test that process_and_save_file adds newline to string without one."""
        input_file = tmp_path / "input.txt"
        output_dir = tmp_path / "output"
        output_dir.mkdir()

        content = "no newline at end"

        process_and_save_file(input_file, content, output_dir)

        output_file = output_dir / "input.txt"
        saved = output_file.read_text()
        assert saved.endswith("\n")

    def test_process_and_save_file_adds_newline_to_list(self, tmp_path):
        """Test that process_and_save_file adds newline to list without one."""
        input_file = tmp_path / "input.txt"
        output_dir = tmp_path / "output"
        output_dir.mkdir()

        content = ["line without newline"]

        process_and_save_file(input_file, content, output_dir)

        output_file = output_dir / "input.txt"
        saved = output_file.read_text()
        assert saved.endswith("\n")

    def test_process_and_save_file_debug_log(self, tmp_path, caplog):
        """Test process_and_save_file logs debug message on success."""
        input_file = tmp_path / "input.txt"
        output_dir = tmp_path / "output"
        output_dir.mkdir()

        content = "processed content"

        with caplog.at_level(logging.DEBUG, logger="helpers"):
            result = process_and_save_file(input_file, content, output_dir)

        assert result is True
        assert f"Processed {tmp_path}/input.txt  ----->  {tmp_path}/output/input.txt" in caplog.messages


class TestProcessDirectoryFiles:
    """
    Tests for process_directory_files function.

    process_directory_files creates a new directory in the same folder as the inputted directory,
    adding a nested folder keeps that new directory within tmp_path.
    """

    def test_process_directory_files_no_files(self, tmp_path, caplog):
        """Test processing directory with no txt files."""
        input_dir = tmp_path / "empty_input_txt"
        input_dir.mkdir()

        def dummy_process(content):
            return content

        with caplog.at_level(logging.WARNING, logger="helpers"):
            result = process_directory_files(input_dir, dummy_process, {})

        assert result == 0
        assert "No .txt files to process" in caplog.messages[0]

    def test_process_directory_files_success(self, tmp_path):
        """Test successful directory processing."""
        input_dir = tmp_path / "test_input_txt"
        input_dir.mkdir()

        (input_dir / "file1.txt").write_text("content1")
        (input_dir / "file2.txt").write_text("content2")

        def uppercase_process(content):
            return content.upper()

        result = process_directory_files(input_dir, uppercase_process, {}, read_mode="text")

        assert result == 2
        output_dir = tmp_path / "test_input_txt_cleaned"
        assert output_dir.is_dir()
        assert (output_dir / "file1.txt").read_text() == "CONTENT1\n"
        assert (output_dir / "file2.txt").read_text() == "CONTENT2\n"

    def test_process_directory_files_with_error(self, tmp_path, caplog):
        """Test directory processing with file error."""
        input_dir = tmp_path / "error_test_txt"
        input_dir.mkdir()

        (input_dir / "file1.txt").write_text("content")

        def failing_process(_content):
            raise ValueError("Processing error")

        with caplog.at_level(logging.ERROR, logger="helpers"):
            result = process_directory_files(input_dir, failing_process, {})

        assert result == 0
        assert "Error processing" in caplog.text

    def test_process_directory_files_debug_log(self, tmp_path, caplog):
        """Test process_directory_files logs debug message when processing files."""
        input_dir = tmp_path / "debug_test_txt"
        input_dir.mkdir()

        (input_dir / "file1.txt").write_text("content1")
        (input_dir / "file2.txt").write_text("content2")

        def simple_process(content):
            return content

        with caplog.at_level(logging.DEBUG, logger="helpers"):
            result = process_directory_files(input_dir, simple_process, {})

        assert result == 2
        assert f"Processing 2 files in {input_dir}" in caplog.messages


# =====================================================================
# === SECTION 3: OPTION 4: TRIE GENERATION ===========================
# =====================================================================


class TestGenerateAndSaveTrie:
    """
    Tests for Trie generation.

    generate_and_save_trie creates directories via parent.mkdir() for the output file,
    adding a nested folder keeps that new directory within tmp_path.
    """

    def test_generate_and_save_trie_success(self, word_list_file, tmp_path):
        """Test successful Trie generation and saving."""
        output_file = tmp_path / "output" / "trie.json.gz"

        result = generate_and_save_trie(word_list_file, output_file)

        assert result is True
        assert output_file.exists()

    def test_generate_and_save_trie_missing_word_list(self, tmp_path):
        """Test Trie generation with missing word list."""
        test_dir = tmp_path / "test_trie_dir"
        test_dir.mkdir()

        nonexistent = test_dir / "nonexistent.txt"
        output_file = test_dir / "trie.json.gz"

        result = generate_and_save_trie(nonexistent, output_file)

        assert result is False

    def test_generate_and_save_trie_exact_match_only(self, word_list_file, tmp_path):
        """Test Trie generation with exact_match_only=True."""
        test_dir = tmp_path / "test_trie_dir"
        test_dir.mkdir()

        output_file = test_dir / "trie.json.gz"

        result = generate_and_save_trie(word_list_file, output_file, exact_match_only=True)

        assert result is True

        trie = Trie.load_from_json(output_file)
        assert trie.exact_match_only is True

    def test_generate_and_save_trie_existing_output(self, word_list_file, tmp_path):
        """Test Trie generation when output file exists."""
        test_dir = tmp_path / "test_trie_dir"
        test_dir.mkdir()

        output_file = test_dir / "trie.json.gz"
        output_file.touch()

        result = generate_and_save_trie(word_list_file, output_file)

        assert result is True
        assert (test_dir / "trie_2.json.gz").exists()

    def test_generate_and_save_trie_existing_output_info_log(
        self, word_list_file, tmp_path, caplog
    ):
        """Test Trie generation logs info message when output file exists."""
        test_dir = tmp_path / "test_trie_dir"
        test_dir.mkdir()

        output_file = test_dir / "trie.json.gz"
        output_file.touch()

        with caplog.at_level(logging.INFO, logger="helpers"):
            result = generate_and_save_trie(word_list_file, output_file)

        assert result is True
        assert f"Output file already exists, using new path: {test_dir}/trie_2.json.gz" in caplog.messages


class TestWordListLoading:
    """Tests for word list loading."""

    def test_load_word_list_success(self, tmp_path):
        """Test successful word list loading."""
        word_file = tmp_path / "words.txt"
        with open(word_file, "w") as f:
            f.write("apple\n")
            f.write("banana\n")
            f.write("cherry!\n")  # With punctuation

        trie = load_word_list(word_file)

        assert trie is not None
        assert trie.is_word("apple") is True
        assert trie.is_word("banana") is True
        assert trie.is_word("cherry") is True  # Punctuation removed

    def test_load_word_list_file_not_found(self, tmp_path):
        """Test handling of missing word list file."""
        non_existent = tmp_path / "nonexistent.txt"
        trie = load_word_list(non_existent)
        assert trie is None

    def test_load_word_list_with_partial_matching(self, tmp_path):
        """Test loading with partial matching enabled."""
        word_file = tmp_path / "words.txt"
        with open(word_file, "w") as f:
            f.write("testing\n")

        trie = load_word_list(word_file, exact_match_only=False)

        assert trie is not None
        assert trie.exact_match_only is False
        assert trie.matches_start_or_end("ting") is True


class TestSafeTrieOutputPath:
    """
    Tests for get_safe_trie_output_path function.

    get_safe_trie_output_path creates a new directory in the same folder as the inputted directory,
    adding a nested folder keeps that new directory within tmp_path.
    """

    def test_get_safe_trie_output_path_basic(self, tmp_path):
        """Test basic safe trie output path."""
        test_dir = tmp_path / "test_trie_dir"
        test_dir.mkdir()

        file_path = test_dir / "word_trie.json.gz"
        result = get_safe_trie_output_path(file_path)

        assert result == file_path

    def test_get_safe_trie_output_path_existing(self, tmp_path):
        """Test safe trie output path when file exists."""
        test_dir = tmp_path / "test_trie_dir"
        test_dir.mkdir()

        file_path = test_dir / "word_trie.json.gz"
        file_path.touch()

        result = get_safe_trie_output_path(file_path)

        assert result.name == "word_trie_2.json.gz"

    def test_get_safe_trie_output_path_multiple_existing(self, tmp_path):
        """Test safe trie path with multiple numbered versions."""
        test_dir = tmp_path / "test_trie_dir"
        test_dir.mkdir()

        (test_dir / "word_trie.json.gz").touch()
        (test_dir / "word_trie_2.json.gz").touch()

        result = get_safe_trie_output_path(test_dir / "word_trie.json.gz")

        assert result.name == "word_trie_3.json.gz"


# =====================================================================
# === SECTION 4: OPTION 1: REDUNDANT LINE DETECTION =================
# =====================================================================


class TestRedundantLines:
    """Tests for redundant line detection."""

    def test_find_redundant_lines(self, tmp_path):
        """Test finding redundant lines across files."""
        common_line = "This line appears in all files\n"

        txt_files = []
        for i in range(5):
            file_path = tmp_path / f"file{i}.txt"
            with open(file_path, "w") as f:
                f.write(common_line)
                f.write(f"Unique line {i}\n")
                f.write("Another common line\n")
            txt_files.append(file_path)

        redundant = find_redundant_lines(txt_files, sample_size=5, threshold=0.75)

        assert len(redundant) > 0
        found_common = False
        for line_string, _index, count in redundant:
            if common_line.strip() == line_string:
                found_common = True
                assert count == 5
                break
        assert found_common is True


class TestFindRedundantLinesEdgeCases:
    """Tests for edge cases in redundant line detection."""

    def test_find_redundant_lines_single_file(self, tmp_path):
        """Test redundant line detection with single file."""
        file1 = tmp_path / "file1.txt"
        file1.write_text("line1\nline2\n")

        result = find_redundant_lines([file1])

        assert result == []

    def test_find_redundant_lines_file_read_error(self, tmp_path, caplog, monkeypatch):
        """Test redundant line detection with file read error."""
        import helpers

        file1 = tmp_path / "file1.txt"
        file2 = tmp_path / "file2.txt"
        file1.write_text("content")
        file2.write_text("content")

        # Mock open to raise exception for first file
        original_open = open

        def mock_open_func(file, *args, **kwargs):
            if Path(file) == file1:
                raise PermissionError("Mock permission error")
            return original_open(file, *args, **kwargs)

        monkeypatch.setattr(helpers, "open", mock_open_func, raising=False)

        with caplog.at_level(logging.ERROR, logger="helpers"):
            _result = find_redundant_lines([file1, file2])

        assert "Error reading file" in caplog.text

    def test_find_redundant_lines_excludes_empty_lines(self, tmp_path):
        """Test that empty lines are excluded from redundant line detection."""
        for i in range(5):
            file = tmp_path / f"file{i}.txt"
            file.write_text("\nactual content\n")

        result = find_redundant_lines([tmp_path / f"file{i}.txt" for i in range(5)])

        # Empty lines should be excluded
        empty_line_found = any(line.strip() == "" for line, _, _ in result)
        assert not empty_line_found


# =====================================================================
# === SECTION 5: OPTION 2: LINE REMOVAL ==============================
# =====================================================================


class TestLineRemoval:
    """Tests for specific line removal."""

    def test_remove_lines_from_content_positive_index(self):
        """Test removing lines with positive index."""
        lines = ["line0\n", "line1\n", "line2\n", "line3\n", "line4\n"]

        result = remove_lines_from_content(lines, ["line2"], [2])

        assert result == ["line0\n", "line1\n", "line3\n", "line4\n"]

    def test_remove_lines_from_content_negative_index(self):
        """Test removing lines with negative index."""
        lines = ["line0\n", "line1\n", "line2\n", "line3\n", "line4\n"]

        result = remove_lines_from_content(lines, ["line3"], [-2])

        assert result == ["line0\n", "line1\n", "line2\n", "line4\n"]

    def test_remove_lines_from_content_no_match(self):
        """Test when no lines match."""
        lines = ["line0\n", "line1\n", "line2\n"]

        result = remove_lines_from_content(lines, ["nonexistent"], [1])

        assert result == lines

    def test_remove_lines_from_content_invalid_index(self):
        """Test with invalid index."""
        lines = ["line0\n", "line1\n"]

        result = remove_lines_from_content(lines, ["line0"], [10])

        assert result == lines

    def test_remove_multiple_lines(self):
        """Test removing multiple lines at once."""
        lines = ["line0\n", "line1\n", "line2\n", "line3\n", "line4\n"]

        result = remove_lines_from_content(lines, ["line1", "line3"], [1, 3])

        assert result == ["line0\n", "line2\n", "line4\n"]

    def test_remove_lines_mixed_indices(self):
        """Test removing lines with mixed positive and negative indices."""
        lines = ["line0\n", "line1\n", "line2\n", "line3\n", "line4\n"]

        result = remove_lines_from_content(lines, ["line1", "line4"], [1, -1])

        assert result == ["line0\n", "line2\n", "line3\n"]


class TestLineRemovalEdgeCases:
    """Tests for edge cases in line removal."""

    def test_remove_lines_from_empty_content(self):
        """Test removing lines from empty content."""
        result = remove_lines_from_content([], ["test"], [0])

        assert result == []

    def test_remove_lines_whitespace_handling(self):
        """Test that whitespace variations are handled correctly via word token matching."""
        # Test trailing whitespace
        lines = ["line with trailing spaces   \n", "line2\n"]
        result = remove_lines_from_content(lines, ["line with trailing spaces"], [0])
        assert result is not None
        assert len(result) == 1
        assert "line2" in result[0]

        # Test leading whitespace
        lines = ["  leading spaces\n", "line2\n"]
        result = remove_lines_from_content(lines, ["leading spaces"], [0])
        assert result is not None
        assert len(result) == 1
        assert "line2" in result[0]

        # Test different internal whitespace (single vs double spaces)
        lines = ["Sampling  2020\n", "line2\n"]  # Two spaces
        result = remove_lines_from_content(lines, ["Sampling 2020"], [0])  # One space
        assert result is not None
        assert len(result) == 1
        assert "line2" in result[0]

        # Test multiple whitespace variations
        lines = ["  Sampling    2020  \n", "line2\n"]  # Leading, multiple internal, trailing
        result = remove_lines_from_content(lines, ["Sampling 2020"], [0])  # Normal spacing
        assert result is not None
        assert len(result) == 1
        assert "line2" in result[0]


# =====================================================================
# === SECTION 6: OPTION 3: GIBBERISH REMOVAL =========================
# =====================================================================


class TestLogFunctions:
    """Tests for logging helper functions."""

    def test_log_no_word_trie(self, tmp_path, caplog):
        """Test log_no_word_trie function."""
        trie_path = tmp_path / "missing_trie.json.gz"

        with caplog.at_level(logging.ERROR, logger="helpers"):
            log_no_word_trie(trie_path)

        assert "Failed to load trie" in caplog.text
        assert str(trie_path) in caplog.text

    def test_log_end_matching_mismatch(self, tmp_path, caplog):
        """Test log_end_matching_mismatch function."""
        trie_path = tmp_path / "trie.json.gz"

        with caplog.at_level(logging.ERROR, logger="helpers"):
            log_end_matching_mismatch(True, False, trie_path)

        assert "Pre-generated Trie has exact_match_only=True" in caplog.text
        assert "requested=False" in caplog.text


class TestGibberishRemoval:
    """Tests for gibberish text removal."""

    def test_process_text_remove_gibberish_consecutive(self):
        """Test removing consecutive gibberish words."""
        trie = Trie()
        trie.insert("the")
        trie.insert("quick")
        trie.insert("brown")
        trie.insert("fox")

        text = "the quick brown xyzabc qwerty asdfgh zxcvbn uioplk fox"

        result = process_text_remove_gibberish(text, trie, len_consecutive_gib=5)

        assert "xyzabc" not in result
        assert "the quick brown" in result
        assert "fox" in result

    def test_process_text_remove_gibberish_short_sequence(self):
        """Test keeping short gibberish sequences."""
        trie = Trie()
        trie.insert("hello")
        trie.insert("world")

        text = "hello xyz world"

        result = process_text_remove_gibberish(text, trie, len_consecutive_gib=5)

        assert "xyz" in result

    def test_process_text_remove_gibberish_with_newlines(self):
        """Test preserving newlines during processing."""
        trie = Trie()
        trie.insert("hello")
        trie.insert("world")

        text = "hello\nworld\n"

        result = process_text_remove_gibberish(text, trie)

        assert "\n" in result

    def test_process_text_preserve_newline_formatting(self):
        """Test that newlines are preserved without adding extra spaces."""
        trie = Trie()
        trie.insert("hello")
        trie.insert("world")
        trie.insert("test")

        # Test case 1: Words separated by newline (no spaces)
        text1 = "hello\nworld"
        result1 = process_text_remove_gibberish(text1, trie)
        assert result1 == "hello\nworld"

        # Test case 2: Multiple spaces around newlines are preserved
        text2 = "hello  \n  world"
        result2 = process_text_remove_gibberish(text2, trie)
        assert result2 == "hello  \n  world"

        # Test case 3: Newlines with gibberish removal
        text3 = "hello\nxyzabc qwerty asdfgh zxcvbn mnbvcx\nworld"
        result3 = process_text_remove_gibberish(text3, trie, len_consecutive_gib=5)
        assert result3 == "hello\nworld"

        # Test case 4: Multiple consecutive newlines preserved
        text4 = "hello\n\n\nworld"
        result4 = process_text_remove_gibberish(text4, trie)
        assert result4 == "hello\n\n\nworld"

    def test_process_text_remove_long_gibberish_words(self):
        """Test removing long gibberish words when enabled."""
        trie = Trie()
        trie.insert("hello")
        trie.insert("world")

        text = "hello verylonggibberish world"

        result = process_text_remove_gibberish(
            text, trie, min_gib_len=6, long_gib_rm=True, len_consecutive_gib=10
        )

        assert "verylonggibberish" not in result
        assert "hello" in result
        assert "world" in result


class TestGibberishRemovalEdgeCases:
    """Tests for edge cases in gibberish removal."""

    def test_process_text_empty_string(self):
        """Test processing empty text."""

        trie = Trie()
        trie.insert("hello")

        result = process_text_remove_gibberish("", trie)

        assert result == ""

    def test_process_text_only_whitespace(self):
        """Test processing text with only whitespace."""

        trie = Trie()
        trie.insert("hello")

        result = process_text_remove_gibberish("   \n   \n   ", trie)

        assert result == "   \n   \n   "

    def test_process_text_mixed_valid_invalid(self):
        """Test processing text with mixed valid and invalid words."""

        trie = Trie()
        trie.insert("hello")
        trie.insert("world")

        # Only 2 consecutive gibberish words between hello and world
        text = "hello xyzabc qwerty world"

        result = process_text_remove_gibberish(
            text,
            trie,
            len_consecutive_gib=3,  # Require 3+ to remove
        )

        assert "xyzabc" in result
        assert "hello" in result
        assert "world" in result


class TestCheckWordValidity:
    """Tests for check_word_validity function."""

    def test_check_word_validity_exact_match(self):
        """Test word validity checking with exact match only mode."""
        trie = Trie(exact_match_only=True)
        trie.insert("hello")
        trie.insert("world")
        trie.insert("testing")

        assert check_word_validity("hello", trie, exact_match_only=True) is True
        assert check_word_validity("HELLO", trie, exact_match_only=True) is True
        assert check_word_validity("world", trie, exact_match_only=True) is True
        assert check_word_validity("llo", trie, exact_match_only=True) is False  # suffix of "hello"
        assert check_word_validity("sting", trie, exact_match_only=True) is False  # suffix of "testing"
        assert check_word_validity("hel", trie, exact_match_only=True, min_length=3) is False  # prefix of "hello"
        assert check_word_validity("test", trie, exact_match_only=True, min_length=4) is False  # prefix of "testing"

    def test_check_word_validity_partial_match(self):
        """Test word validity with partial matching."""
        trie = Trie(exact_match_only=False)
        trie.insert("testing")
        trie.insert("beautiful")

        # Words that are prefixes/suffixes of dictionary words should match
        assert (
            check_word_validity("test", trie, min_length=4, exact_match_only=False) is True
        )  # prefix of "testing"
        assert (
            check_word_validity("ful", trie, min_length=3, exact_match_only=False) is True
        )  # suffix of "beautiful"

        # Words that are neither prefixes nor suffixes shouldn't match
        assert check_word_validity("xyz", trie, min_length=3, exact_match_only=False) is False

        # Exact matches should work
        assert check_word_validity("testing", trie, min_length=6, exact_match_only=False) is True

    def test_check_word_validity_with_empty_word(self):
        """Test word validity check with empty string."""
        trie = Trie()
        trie.insert("hello")

        result = check_word_validity("", trie)

        assert result is False

    def test_check_word_validity_case_insensitive(self):
        """Test word validity is case insensitive."""
        trie = Trie()
        trie.insert("hello")

        assert check_word_validity("HELLO", trie) is True
        assert check_word_validity("Hello", trie) is True
        assert check_word_validity("hElLo", trie) is True
