import re

with open('main.py', 'r') as f:
    content = f.read()

# Extract the JavaScript part
js_match = re.search(r'<script>(.*?)</script>', content, re.DOTALL)
if js_match:
    js_code = js_match.group(1)
    
    # Check for basic errors
    bracket_count = js_code.count('{') - js_code.count('}')
    print(f"Bracket imbalance: {bracket_count} (positive means more opening brackets)")
    
    paren_count = js_code.count('(') - js_code.count(')')
    print(f"Parenthesis imbalance: {paren_count} (positive means more opening parentheses)")
    
    # Create a modified version with the corrected code
    if bracket_count != 0 or paren_count != 0:
        print("Found imbalanced brackets or parentheses!")
else:
    print("Could not find JavaScript code in main.py")
