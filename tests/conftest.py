import sys
from pathlib import Path

# Allow tests to import sibling modules (e.g. rules_buffer_allocator)
sys.path.insert(0, str(Path(__file__).parent))
