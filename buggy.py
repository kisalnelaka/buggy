import ast
import tokenize
import io
import re
import traceback
import os
import pathlib

class SyntaxFixer:
    def __init__(self, max_iterations=200, verbose=True):
        self.max_iterations = max_iterations
        self.verbose = verbose
        self.fixes_applied = []
        self.indent_size = None
        self.tried_lines = {}

    def detect_indent_size(self, code):
        """Detect the most common indentation size in the code."""
        indents = []
        lines = code.splitlines()
        for line in lines:
            stripped = line.rstrip()
            if stripped:
                indent = len(line) - len(line.lstrip())
                if indent > 0:
                    indents.append(indent)
        self.indent_size = max(set(indents), key=indents.count, default=4) if indents else 4
        if self.verbose:
            print(f"Detected indent size: {self.indent_size} spaces")

    def fix_code(self, code):
        """
        Attempts to fix syntax errors in the given Python code string.
        Handles missing colons, parentheses, quotes, commas, and indentation.
        
        :param code: str - The Python code to fix.
        :return: tuple - (fixed_code: str, success: bool, message: str)
        """
        self.detect_indent_size(code)
        iteration = 0
        original_code = code
        lines = code.splitlines()
        self.tried_lines = {i: 0 for i in range(len(lines))}
        while iteration < self.max_iterations:
            try:
                ast.parse(code)
                if self.verbose:
                    print(f"Code parsed successfully after {iteration} iterations.")
                return code, True, f"Fixed successfully. Applied {len(self.fixes_applied)} fixes: {self.fixes_applied}"
            except SyntaxError as e:
                error_msg = str(e)
                lineno = e.lineno - 1 if e.lineno else 0
                offset = e.offset - 1 if e.offset else 0
                lines = code.splitlines()
                
                if self.verbose:
                    print(f"Iteration {iteration}: Error at line {lineno+1}: {error_msg}")
                
                fixed = False
                tokens = self._get_tokens(code)
                error_token = next((t for t in tokens if t.start[0] - 1 == lineno and t.start[1] <= offset <= t.end[1]), None)
                
                # Try specific fixes based on error message
                if "expected ':'" in error_msg or "invalid syntax" in error_msg:
                    fixed = self._fix_missing_colon(lines, lineno)
                    if not fixed and lineno > 0:
                        fixed = self._fix_missing_colon(lines, lineno - 1)
                elif "was never closed" in error_msg or "unmatched" in error_msg or "unexpected EOF" in error_msg:
                    fixed = self._fix_mismatched_brackets(lines, lineno, offset)
                    if not fixed and lineno > 0:
                        fixed = self._fix_mismatched_brackets(lines, lineno - 1, len(lines[lineno - 1]))
                elif "unterminated string literal" in error_msg:
                    fixed = self._fix_missing_quotes(lines, lineno, offset)
                    if not fixed and lineno > 0:
                        fixed = self._fix_missing_quotes(lines, lineno - 1, len(lines[lineno - 1]))
                elif "forgot a comma" in error_msg or "invalid syntax" in error_msg:
                    fixed = self._fix_missing_commas(lines, lineno)
                elif "expected an indented block" in error_msg:
                    fixed = self._fix_indentation(lines, lineno, 'indent')
                elif "unexpected indent" in error_msg:
                    fixed = self._fix_indentation(lines, lineno, 'dedent')
                elif "unindent does not match" in error_msg:
                    fixed = self._fix_indentation(lines, lineno, 'align')
                
                # Try heuristic fixes if specific fixes fail
                if not fixed:
                    fixed = self._try_heuristic_fixes(lines, lineno, offset, error_token)
                
                # Fallback only after max attempts
                if not fixed and self.tried_lines[lineno] >= 10:
                    fixed = self._fallback_fix(lines, lineno)
                
                if fixed:
                    self.fixes_applied.append(error_msg)
                    self.tried_lines[lineno] += 1
                    code = '\n'.join(lines) + '\n'  # Ensure trailing newline
                    iteration += 1
                    continue
                else:
                    return original_code, False, f"Failed to fix after {iteration} iterations. Last error: {error_msg}"

        return original_code, False, f"Exceeded max iterations ({self.max_iterations}). Possible infinite loop or unfixable code."

    def _get_tokens(self, code):
        """Tokenize the code for precise error analysis."""
        try:
            return list(tokenize.tokenize(io.BytesIO(code.encode('utf-8')).readline))
        except tokenize.TokenError:
            return []

    def _try_heuristic_fixes(self, lines, lineno, offset, error_token):
        """Attempt all fix types in order of likelihood."""
        if lineno > 0 and self.tried_lines[lineno - 1] < 10:
            prev_offset = len(lines[lineno - 1])
            if (self._fix_missing_colon(lines, lineno - 1) or
                self._fix_mismatched_brackets(lines, lineno - 1, prev_offset) or
                self._fix_missing_quotes(lines, lineno - 1, prev_offset) or
                self._fix_missing_commas(lines, lineno) or
                self._fix_indentation(lines, lineno, 'align')):
                self.tried_lines[lineno - 1] += 1
                return True
        if self.tried_lines[lineno] < 10:
            if (self._fix_missing_colon(lines, lineno) or
                self._fix_mismatched_brackets(lines, lineno, offset) or
                self._fix_missing_quotes(lines, lineno, offset) or
                self._fix_missing_commas(lines, lineno) or
                self._fix_indentation(lines, lineno, 'align')):
                self.tried_lines[lineno] += 1
                return True
        return False

    def _fix_missing_colon(self, lines, lineno):
        """Fix missing colons in control structures."""
        line = lines[lineno].rstrip()
        control_keywords = ['def', 'class', 'if', 'elif', 'else', 'for', 'while', 'with', 'try', 'except', 'finally']
        if any(line.lstrip().startswith(kw) for kw in control_keywords):
            # Ensure parentheses are balanced first
            open_p = line.count('(') - line.count(')')
            if open_p > 0:
                lines[lineno] = line + ')' * open_p
                if self.verbose:
                    print(f"Added {open_p} closing parentheses to line {lineno+1}: {lines[lineno]}")
                return True
            # Then add colon
            if not line.endswith(':'):
                lines[lineno] = line + ':'
                if self.verbose:
                    print(f"Added colon to line {lineno+1}: {lines[lineno]}")
                return True
        return False

    def _fix_missing_quotes(self, lines, lineno, offset):
        """Fix missing quotes in strings."""
        line = lines[lineno].rstrip()
        # Handle f-strings and regular strings
        for quote in ('"', "'"):
            count = line.count(quote)
            # Check for unterminated f-strings or regular strings
            if count % 2 != 0 or (quote == '"' and 'f"' in line and not line.endswith('"')) or (quote == "'" and "f'" in line and not line.endswith("'")):
                lines[lineno] = line + quote
                if self.verbose:
                    print(f"Added closing {quote} quote to line {lineno+1}.")
                return True
        return False

    def _fix_mismatched_brackets(self, lines, lineno, offset):
        """Fix mismatched brackets/parentheses/braces."""
        line = lines[lineno].rstrip()
        pairs = {('(', ')'): line.count('(') - line.count(')'),
                 ('[', ']'): line.count('[') - line.count(']'),
                 ('{', '}'): line.count('{') - line.count('}')}
        for (open_char, close_char), count in pairs.items():
            if count > 0:
                lines[lineno] = line + close_char * count
                if self.verbose:
                    print(f"Added {count} closing {close_char} to line {lineno+1}.")
                return True
            elif count < 0:
                pos = line.rfind(close_char)
                if pos != -1:
                    lines[lineno] = line[:pos] + line[pos + 1:]
                    if self.verbose:
                        print(f"Removed extra {close_char} from line {lineno+1}.")
                    return True
        return False

    def _fix_missing_commas(self, lines, lineno):
        """Fix missing commas in lists, tuples, or dictionaries."""
        if lineno > 0:
            prev_line = lines[lineno - 1].rstrip()
            curr_line = lines[lineno].lstrip()
            # Check for missing comma in lists/dicts/tuples
            if prev_line and not prev_line.endswith((',', '[', '(', '{', '\\')) and curr_line.startswith(('{', '[', '(', '"', "'", 'f"', "f'", 'r"', "r'", 'u"', "u'", 'b"', "b'")):
                lines[lineno - 1] = prev_line + ','
                if self.verbose:
                    print(f"Added comma to line {lineno}.")
                return True
        line = lines[lineno].rstrip()
        # Fix consecutive dict items without commas
        if re.search(r'\[\s*.*\s*\]$|\(\s*.*\s*\)$|\{\s*.*\s*\}$', line):
            if '}{' in line:
                lines[lineno] = re.sub(r'}\s*{', '}, {', line)
                if self.verbose:
                    print(f"Added commas to line {lineno+1}: {lines[lineno]}")
                return True
        return False

    def _fix_indentation(self, lines, lineno, mode):
        """Fix indentation issues."""
        curr_line = lines[lineno]
        curr_indent = len(curr_line) - len(curr_line.lstrip())
        if lineno == 0:
            return False
        prev_line = lines[lineno - 1].rstrip()
        prev_indent = len(prev_line) - len(prev_line.lstrip())
        if mode == 'indent':
            expected_indent = prev_indent + self.indent_size if prev_line.endswith(':') else prev_indent
            if curr_indent < expected_indent:
                lines[lineno] = ' ' * expected_indent + curr_line.lstrip()
                if self.verbose:
                    print(f"Indented line {lineno+1} to {expected_indent} spaces.")
                return True
        elif mode == 'dedent':
            if curr_indent > prev_indent:
                lines[lineno] = ' ' * prev_indent + curr_line.lstrip()
                if self.verbose:
                    print(f"Dedented line {lineno+1} to {prev_indent} spaces.")
                return True
        elif mode == 'align':
            for i in range(lineno - 1, -1, -1):
                prev_indent = len(lines[i]) - len(lines[i].lstrip())
                if prev_indent < curr_indent:
                    lines[lineno] = ' ' * prev_indent + curr_line.lstrip()
                    if self.verbose:
                        print(f"Aligned line {lineno+1} to {prev_indent} spaces.")
                    return True
        return False

    def _fallback_fix(self, lines, lineno):
        """Comment out the line only as a last resort."""
        if not lines[lineno].startswith('#'):
            lines[lineno] = '#' + lines[lineno]
            if self.verbose:
                print(f"Fallback: Commented out line {lineno+1}.")
            return True
        return False

def main(input_file, output_file=None, verbose=True):
    """Read input file, fix syntax errors, and write to output file or print."""
    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            code = f.read()
    except FileNotFoundError:
        print(f"Error: Input file '{input_file}' not found.")
        return
    except PermissionError:
        print(f"Error: Permission denied reading '{input_file}'.")
        return
    except Exception as e:
        print(f"Error reading input file: {e}")
        return
    
    fixer = SyntaxFixer(verbose=verbose)
    fixed_code, success, message = fixer.fix_code(code)
    
    print(message)
    if success:
        if output_file:
            try:
                # Normalize and resolve output path
                output_path = os.path.abspath(os.path.normpath(output_file))
                output_dir = os.path.dirname(output_path)
                if not os.path.exists(output_dir):
                    os.makedirs(output_dir)
                with open(output_path, 'w', encoding='utf-8') as f:
                    f.write(fixed_code)
                if os.path.exists(output_path):
                    print(f"Fixed code saved to {output_path}")
                else:
                    print(f"Error: Failed to verify {output_path} was written.")
            except PermissionError:
                print(f"Error: Permission denied writing to '{output_path}'.")
            except OSError as e:
                print(f"Error writing to output file: {e}")
            except Exception as e:
                print(f"Unexpected error writing to output file: {e}")
        else:
            print("Fixed code:\n" + fixed_code)
    else:
        print("Original code:\n" + code)

if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python syntax_fixer_improved.py <input_file> [output_file]")
        sys.exit(1)
    input_file = sys.argv[1]
    output_file = sys.argv[2] if len(sys.argv) > 2 else None
    main(input_file, output_file)