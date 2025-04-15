#!/usr/bin/env python3
"""
Simple script to extract lines from main.py around line 897.
"""

def main():
    with open('main.py', 'r') as f:
        lines = f.readlines()
    
    # Get a range of lines around line 897
    start = max(0, 885)
    end = min(len(lines), 910)
    
    # Print the lines with line numbers
    for i in range(start, end):
        print(f"Line {i+1}: {lines[i].rstrip()}")

if __name__ == "__main__":
    main()