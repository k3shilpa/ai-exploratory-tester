"""Clean up stale duplicate content from testcase_generator.py"""
path = 'backend/ai/testcase_generator.py'
lines = open(path, encoding='utf-8').readlines()

# The new _build_select_prompt ends with 'Return ONLY the JSON object."""'
# Find that closing line in the range 280-290
cut_at = None
for i in range(279, min(295, len(lines))):
    if 'Return ONLY the JSON object.' in lines[i] and '"""' in lines[i]:
        cut_at = i + 1  # keep up to and including this line
        break

if cut_at is None:
    print("ERROR: Could not find cut point! Looking for line with 'Return ONLY the JSON object.'")
    for i, l in enumerate(lines[279:300], start=280):
        print(f"{i}: {repr(l)}")
else:
    # Keep lines[0:cut_at] and add a trailing newline
    kept = lines[:cut_at]
    # Add a clean blank line at the end
    if kept and kept[-1].strip():
        kept.append('\n')
    
    open(path, 'w', encoding='utf-8').writelines(kept)
    print(f"OK: truncated at line {cut_at} (1-indexed: {cut_at+1})")
    print(f"Total lines now: {len(kept)}")
    print("Last 5 lines:")
    for l in kept[-5:]:
        print(repr(l))
