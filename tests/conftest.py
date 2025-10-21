"""
Pytest configuration and shared fixtures.

This file is automatically loaded by pytest and provides
fixtures and configuration available to all tests.
"""

import pytest


@pytest.fixture
def nested_directory_structure(tmp_path):
    """Create a nested directory structure with various files."""
    # Create a base directory to contain all test files
    base_dir = tmp_path / "test_structure"
    base_dir.mkdir()

    # Root level files
    (base_dir / "root1.txt").write_text("root file 1\n")
    (base_dir / "root2.txt").write_text("root file 2\n")
    (base_dir / "ignore.md").write_text("not a txt file\n")

    # First level subdirectory
    subdir1 = base_dir / "subdir1"
    subdir1.mkdir()
    (subdir1 / "sub1_file1.txt").write_text("subdir1 file 1\n")
    (subdir1 / "sub1_file2.txt").write_text("subdir1 file 2\n")

    # Second level subdirectory
    subdir2 = subdir1 / "subdir2"
    subdir2.mkdir()
    (subdir2 / "sub2_file1.txt").write_text("subdir2 file 1\n")

    # Another first level subdirectory
    subdir3 = base_dir / "subdir3"
    subdir3.mkdir()
    (subdir3 / "sub3_file1.txt").write_text("subdir3 file 1\n")

    return base_dir


@pytest.fixture
def word_list_file(tmp_path):
    """Create a sample word list file for testing."""
    word_file = tmp_path / "words.txt"
    words = ["hello", "world", "testing", "beautiful", "python", "code", "test"]
    word_file.write_text("\n".join(words))
    return word_file


@pytest.fixture
def sample_redundant_files(tmp_path):
    """Create files with redundant lines for testing."""
    files = []
    common_header = "Common Header Line"
    common_footer = "Common Footer Line"

    for i in range(10):
        file_path = tmp_path / f"file{i}.txt"
        content = f"{common_header}\nUnique content {i}\n{common_footer}\n"
        file_path.write_text(content)
        files.append(file_path)

    return files


def pytest_configure(config):
    """Register custom markers used across the suite to avoid PytestUnknownMarkWarning."""
    config.addinivalue_line(
        "markers",
        "slow: marks tests as slow",
    )
    config.addinivalue_line(
        "markers",
        "integration: marks integration/end-to-end tests",
    )
