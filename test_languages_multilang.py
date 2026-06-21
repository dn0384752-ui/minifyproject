import sys
import os
import tempfile
from pathlib import Path

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.minifier import PythonMinifier, GenericMinifier
from core.project_manager import ProjectManager

def test_all_languages_minification():
    """Test minification for all supported languages"""
    test_cases = [
        ("python", "def hello():\n    print('Hello, World!')\n# Comment\n\n"),
        ("html", "<!DOCTYPE html>\n<html>\n<head>\n    <title>Test</title>\n    <!-- Comment -->\n</head>\n<body>\n    <h1>Hello</h1>\n</body>\n</html>\n"),
        ("java", "public class Test {\n    public static void main(String[] args) {\n        // Comment\n        System.out.println(\"Hello\");\n    }\n}\n"),
        ("c", "#include <stdio.h>\n\nint main() {\n    // Comment\n    printf(\"Hello\");\n    return 0;\n}\n"),
        ("cpp", "#include <iostream>\n\nint main() {\n    // Comment\n    std::cout << \"Hello\" << std::endl;\n    return 0;\n}\n"),
        ("cs", "using System;\n\nclass Program {\n    static void Main() {\n        // Comment\n        Console.WriteLine(\"Hello\");\n    }\n}\n"),
        ("ruby", "# Comment\nputs \"Hello\"\n\n# Another comment\nif true\n  puts \"World\"\nend\n"),
    ]
    
    for lang, code in test_cases:
        if lang == "python":
            m = PythonMinifier()
        else:
            m = GenericMinifier(lang)
        
        result = m.minify(code)
        
        # Verify that comments are removed
        assert m.get_stats()["comments_removed"] > 0, f"Comments should be removed for {lang}"
        
        # Verify that result is not empty
        assert result.strip(), f"Result should not be empty for {lang}"
        
        print(f"{lang} minification test passed")
    
    print("All languages minification test passed")

def test_multi_language_project():
    """Test multi-language project functionality"""
    import time
    
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_minify.db"
        pm = ProjectManager(projects_dir=tmpdir, db_path=db_path)
        
        # Create a multi-language project
        result = pm.create_project("multi_test", "multi")
        assert result is True
        
        # Add versions with different languages
        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False, encoding="utf-8") as f:
            f.write("def test():\n    return 1\n")
            py_file = f.name
        
        with tempfile.NamedTemporaryFile(mode="w", suffix=".html", delete=False, encoding="utf-8") as f:
            f.write("<h1>Test</h1>\n<!-- Comment -->\n")
            html_file = f.name
        
        try:
            # Add Python version
            version1 = pm.add_version("multi_test", [py_file])
            assert version1["files"][0]["language"] == "python"
            
            # Small delay to ensure different timestamps
            time.sleep(1)
            
            # Create a different multi-language project for HTML test
            result2 = pm.create_project("multi_test2", "multi")
            assert result2 is True
            
            # Another delay to ensure different timestamp for the second version
            time.sleep(1)
            
            with tempfile.NamedTemporaryFile(mode="w", suffix=".html", delete=False, encoding="utf-8") as f:
                f.write("<h2>Test 2</h2>\n<!-- Another comment -->\n")
                html_file2 = f.name
            
            try:
                # Add HTML version to second project
                version2 = pm.add_version("multi_test2", [html_file2])
                assert version2["files"][0]["language"] == "html"
                
                # Verify that multi-language project contains both languages
                projects = pm.list_projects(language="multi")
                assert "multi_test" in projects
                assert "multi_test2" in projects
                
                # Verify that individual language filtering works
                py_projects = pm.list_projects(language="python")
                assert "multi_test" not in py_projects
                assert "multi_test2" not in py_projects
                
                html_projects = pm.list_projects(language="html")
                assert "multi_test" not in html_projects
                assert "multi_test2" not in html_projects
                
                print("Multi-language project test passed")
            finally:
                os.unlink(html_file2)
        finally:
            # Clean up temporary files
            os.unlink(py_file)
            os.unlink(html_file)
            pm.close()

def test_project_manager_language_validation():
    """Test project manager language validation"""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_minify.db"
        pm = ProjectManager(projects_dir=tmpdir, db_path=db_path)
        
        try:
            # Create a Python project
            pm.create_project("py_test", "python")
            
            # Try to add a Java file to Python project (should fail)
            with tempfile.NamedTemporaryFile(mode="w", suffix=".java", delete=False, encoding="utf-8") as f:
                f.write("public class Test {}\n")
                java_file = f.name
            
            try:
                # This should raise an exception
                pm.add_version("py_test", [java_file])
                assert False, "Should have raised an exception for wrong language"
            except Exception as e:
                assert "language" in str(e).lower(), "Error should mention language"
                print("Project manager language validation test passed")
            finally:
                os.unlink(java_file)
        finally:
            pm.close()

def test_minifier_stats_accumulation():
    """Test that minifier stats are properly accumulated across multiple minify calls"""
    m = PythonMinifier()
    
    # First minify call
    code1 = "x = 1\n# Comment\nprint(x)\n"
    result1 = m.minify(code1)
    stats1 = m.get_stats()
    
    assert stats1["comments_removed"] > 0, "Comments should be removed in first call"
    
    # Second minify call (stats should be reset)
    code2 = "y = 2\n# Another comment\nprint(y)\n"
    result2 = m.minify(code2)
    stats2 = m.get_stats()
    
    assert stats2["comments_removed"] > 0, "Comments should be removed in second call"
    assert stats2["comments_removed"] == 1, "Stats should be reset between calls"
    
    print("Minifier stats accumulation test passed")

def test_generic_minifier_no_comment_pattern():
    """Test GenericMinifier with languages that have no comment pattern"""
    m = GenericMinifier("text")
    
    code = "some text\nwithout comments\n"
    result = m.minify(code)
    
    # Should not remove anything since there are no comments
    assert m.get_stats()["comments_removed"] == 0, "No comments should be removed"
    
    # Empty lines should still be removed
    assert "\n\n" not in result, "Empty lines should be removed"
    
    print("GenericMinifier no comment pattern test passed")

def test_project_manager_list_projects_filtering():
    """Test project manager list_projects with language filtering"""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_minify.db"
        pm = ProjectManager(projects_dir=tmpdir, db_path=db_path)
        
        try:
            # Create projects with different languages
            pm.create_project("py1", "python")
            pm.create_project("py2", "python")
            pm.create_project("html1", "html")
            pm.create_project("html2", "html")
            pm.create_project("multi1", "multi")
            
            # Test language filtering
            py_projects = pm.list_projects(language="python")
            assert "py1" in py_projects
            assert "py2" in py_projects
            assert "html1" not in py_projects
            assert "html2" not in py_projects
            assert "multi1" not in py_projects
            
            html_projects = pm.list_projects(language="html")
            assert "html1" in html_projects
            assert "html2" in html_projects
            assert "py1" not in html_projects
            
            multi_projects = pm.list_projects(language="multi")
            assert "multi1" in multi_projects
            assert "py1" not in multi_projects
            
            # Test no language filter
            all_projects = pm.list_projects()
            assert len(all_projects) == 5
            assert set(all_projects) == {"py1", "py2", "html1", "html2", "multi1"}
            
            print("Project manager list_projects filtering test passed")
        finally:
            pm.close()

if __name__ == "__main__":
    test_all_languages_minification()
    test_multi_language_project()
    test_project_manager_language_validation()
    test_minifier_stats_accumulation()
    test_generic_minifier_no_comment_pattern()
    test_project_manager_list_projects_filtering()
    
    print("\nAll language and multi-language tests passed!")
