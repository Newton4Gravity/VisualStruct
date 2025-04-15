#!/usr/bin/env python3
"""
Script to fix JavaScript EOF error in main.py.
This extracts the JavaScript, makes fixes, and creates a patched version.
"""

import re
import sys

def extract_javascript_from_html(html_content):
    """Extract JavaScript blocks from HTML content"""
    script_pattern = re.compile(r'<script>(.*?)</script>', re.DOTALL)
    return script_pattern.findall(html_content)

def check_for_missing_brackets(js_code):
    """Check for missing brackets in JavaScript code"""
    # Simple check for bracket balance
    open_curly = js_code.count('{')
    close_curly = js_code.count('}')
    open_square = js_code.count('[')
    close_square = js_code.count(']')
    open_paren = js_code.count('(')
    close_paren = js_code.count(')')
    
    print(f"Open curly braces: {open_curly}, Close curly braces: {close_curly}")
    print(f"Open square brackets: {open_square}, Close square brackets: {close_square}")
    print(f"Open parentheses: {open_paren}, Close parentheses: {close_paren}")
    
    return (open_curly != close_curly, 
            open_square != close_square, 
            open_paren != close_paren)

def check_for_unterminated_strings(js_code, block_num):
    """Check for unterminated strings in JavaScript code"""
    # Very basic check - this won't catch all cases
    lines = js_code.splitlines()
    line_num = 0
    for line in lines:
        line_num += 1
        # Check for odd number of quotes
        single_quotes = line.count("'")
        double_quotes = line.count('"')
        if single_quotes % 2 != 0 and "//" not in line:  # Skip comments
            print(f"Potential unterminated single quote at line {line_num}: {line}")
        if double_quotes % 2 != 0 and "//" not in line:  # Skip comments
            print(f"Potential unterminated double quote at line {line_num}: {line}")
            
    # For block 2, investigate the area around line 897 specifically
    if block_num == 2 and len(lines) > 890:
        print("\nExamining lines around the reported error (line 897):")
        for i in range(max(0, 890), min(len(lines), 905)):
            print(f"Line {i}: {lines[i]}")

def main():
    try:
        with open('main.py', 'r') as f:
            content = f.read()
        
        # Extract the HTML part
        html_part = content.split("'''")[1]
        
        # Extract JavaScript
        js_blocks = extract_javascript_from_html(html_part)
        
        print(f"Found {len(js_blocks)} JavaScript blocks")
        
        # Check each block
        for i, js in enumerate(js_blocks):
            print(f"\nChecking JavaScript block {i+1}:")
            curly_imbalance, square_imbalance, paren_imbalance = check_for_missing_brackets(js)
            
            if curly_imbalance or square_imbalance or paren_imbalance:
                print(f"Block {i+1} has imbalanced brackets:")
                if curly_imbalance:
                    print("- Curly braces {} are imbalanced")
                if square_imbalance:
                    print("- Square brackets [] are imbalanced")
                if paren_imbalance:
                    print("- Parentheses () are imbalanced")
            else:
                print(f"Block {i+1} has balanced brackets")
                
            print(f"\nChecking for unterminated strings in block {i+1}:")
            check_for_unterminated_strings(js, i+1)
        
    except Exception as e:
        print(f"Error: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    sys.exit(main())