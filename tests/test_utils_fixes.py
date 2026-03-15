# Test the actual behavior
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from utils import truncate_text

# Test 1: suffix longer than maxlen
text = "Text"
result = truncate_text(text, 5, suffix="......")
print(f"Test 1: text='{text}', maxlen=5, suffix='......'")
print(f"Result: '{result}', len={len(result)}")
# The function returns suffix[:max_len] when effective_len <= 0
# effective_len = 5 - 6 = -1, so returns "......"[:5] = "....."
print(f"Expected: '.....' (len=5)")
