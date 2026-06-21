import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pytest

if __name__ == "__main__":
    test_file = os.path.join(os.path.dirname(__file__), "projects/234/versions/20260619_233348/original_0.py")
    pytest.main([test_file, "-v"])
