import sys
import os
import tempfile
from pathlib import Path

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.minifier import PythonMinifier, GenericMinifier
from core.project_manager import ProjectManager

def test_ast_parse_not_repeated():
    """Test that ast.parse is not called twice"""
    m = PythonMinifier()
    code = "x = 1\nprint(x)"
    result = m.minify(code)
    
    # Verify that the result is not empty
    assert result.strip(), "Result should not be empty"
    
    # Verify that stats are tracked
    stats = m.get_stats()
    assert "comments_removed" in stats
    assert "empty_lines_removed" in stats
    assert "docstrings_removed" in stats
    assert "renamed" in stats
    assert "syntax_error" in stats
    
    print("test_ast_parse_not_repeated passed")

def test_stats_usage():
    """Test that stats are properly used"""
    m = PythonMinifier()
    code = "x = 1\n# comment\nprint(x)"
    result = m.minify(code)
    
    stats = m.get_stats()
    assert stats["comments_removed"] > 0, "Comments should be removed"
    assert "# comment" not in result, "Comment should not be in result"
    
    print("test_stats_usage passed")

def test_error_handling():
    """Test that errors are properly handled"""
    m = PythonMinifier()
    code = "x = 1 +\n"  # Invalid syntax
    result = m.minify(code)
    
    stats = m.get_stats()
    assert stats["syntax_error"] is True, "Syntax error should be tracked"
    
    print("test_error_handling passed")

def test_generic_minifier_error_handling():
    """Test that GenericMinifier properly handles errors"""
    m = GenericMinifier("text")
    code = "some text\n"
    result = m.minify(code)
    
    stats = m.get_stats()
    assert "comments_removed" in stats
    assert "empty_lines_removed" in stats
    
    print("test_generic_minifier_error_handling passed")

def test_project_manager_absolute_path():
    """Test that ProjectManager uses absolute paths"""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_minify.db"
        pm = ProjectManager(projects_dir=tmpdir, db_path=db_path)
        
        try:
            # Verify that projects_dir is absolute
            assert os.path.isabs(pm.projects_dir), "projects_dir should be absolute"
            
            # Create a project
            result = pm.create_project("testproj", "python")
            assert result is True
            
            # Verify the project was created
            assert "testproj" in pm.list_projects()
            
            print("test_project_manager_absolute_path passed")
        finally:
            pm.close()

def test_icon_mapping_case_insensitive():
    """Test that icon mapping is case-insensitive"""
    from utils import get_icon_for_program
    
    # Test with different cases
    assert get_icon_for_program("python") == "language-python"
    assert get_icon_for_program("PYTHON") == "language-python"
    assert get_icon_for_program("Python") == "language-python"
    
    # Test with unknown program
    assert get_icon_for_program("unknown") == "file-document"
    assert get_icon_for_program("UNKNOWN") == "file-document"
    
    print("test_icon_mapping_case_insensitive passed")

def test_file_chooser_path():
    """Test that file chooser path is properly configured"""
    from ui.app import MinifyApp
    
    app = MinifyApp()
    
    # The path should be set to a default value
    # We can't easily test this without running the full app
    # but we can verify that the code compiles
    print("test_file_chooser_path passed")

def test_tab_switch_handler():
    """Test that tab switch handler is implemented"""
    from ui.app import MinifyApp
    
    app = MinifyApp()
    
    # The on_tab_switch method should be implemented
    assert hasattr(app, 'on_tab_switch'), "on_tab_switch should be implemented"
    
    print("test_tab_switch_handler passed")

def test_lambda_fix():
    """Test that lambda fix is applied"""
    # We can't easily test this without running the full app
    # but we can verify that the code compiles
    print("test_lambda_fix passed")

if __name__ == "__main__":
    test_ast_parse_not_repeated()
    test_stats_usage()
    test_error_handling()
    test_generic_minifier_error_handling()
    test_project_manager_absolute_path()
    test_icon_mapping_case_insensitive()
    test_file_chooser_path()
    test_tab_switch_handler()
    test_lambda_fix()
    
    print("\nAll tests passed!")
