# Numbers for the README and comments: the scripts that compute them record them here, and the text
# cites them, so no number is typed from memory.
# In a script: import facts; facts.record('chrome.worse.functional', 28, 'Chrome pages rated worse, functional')
#   (data/facts.json; percentages as percent values). Name facts by what they count, as specifically
#   as the text uses them, so citing the wrong one shows.
# In Markdown, follow each number with its fact's name in a comment: 28<!--chrome.worse.functional-->.
#   A number may be rounded to the digits written (3.9 as 4, 0.0000525 as 0.00005); trailing zeros
#   round (11,234 as 11,000) only after "~" or "about". Ranges cite one fact per end:
#   11<!--a-->–16<!--b-->. Settings (caps, timeouts, viewports, sample sizes) are facts too. Mark
#   only numbers outside the research <!--lit--> (a browser version, a year, a section number).
#   Code spans, code blocks, URLs, dates, versions, `#123` references, list numbers and digits
#   inside words (A2, f355f4a) are skipped.
# Usage: facts.py check FILE...  (or --staged: staged .md files) lists numbers without a marker and
#          numbers that don't match their fact; exits 1 if any.
#        facts.py strip FILE     prints FILE without the markers, e.g. a comment to post.
#        facts.py list           prints every fact with its value and definition.
import json, os, re, subprocess, sys

PATH = os.path.join('data', 'facts.json')


def load():
    if not os.path.exists(PATH):
        return {}
    with open(PATH) as f:
        return json.load(f)


def record(name, value, definition):
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise TypeError(f'{name}: facts are numbers, got {value!r}')
    f = load()
    f[name] = {'value': value, 'definition': definition}
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    with open(PATH, 'w') as out:
        json.dump(dict(sorted(f.items())), out, indent=1)
        out.write('\n')


MARKER = re.compile(r'<!--\s*([\w.\-]+)\s*-->')
NUMBER = re.compile(r'(?<![\w.\-/#@])(~\s*)?(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(\s*%)?(?![\w\-]|\.\d)')
SKIP = re.compile('|'.join([
    r'```.*?```', r'`[^`\n]*`', r'<!--.*?-->',  # code, other comments
    r'\]\([^)]*\)', r'<[a-z][^>]*>', r'https?://\S+',  # link targets, tags, bare URLs
    r'\b\d{4}-\d{2}(?:-\d{2})?\b', r'\b\d+(?:\.\d+){2,}\b',  # dates, versions
    r'^[ \t]*(?:#+[ \t]*)?\d+\.\s', r'^\|?[ \t|:\-]+\|?$',  # list or heading numbers, table rules
]), re.S | re.I | re.M)


def numbers(text):
    """(start, written, marker or None) for each number in prose."""
    masked = MARKER.sub(lambda m: ' ' * len(m[0]), text)
    skipped = [m.span() for m in MARKER.finditer(text)] + [m.span() for m in SKIP.finditer(masked)]
    out = []
    for m in NUMBER.finditer(text):
        if any(a <= m.start() < b for a, b in skipped):
            continue
        after = MARKER.match(text, m.end())
        out.append((m.start(), m[0], after[1] if after else None))
    return out


def matches(written, value, text_before):
    approx = '~' in written or re.search(r'\babout\s*$', text_before)
    digits = written.replace('~', '').replace(',', '').replace('%', '').strip()
    w = float(digits)
    decimals = len(digits.split('.')[1]) if '.' in digits else 0
    if round(value, decimals) == w:
        return True
    zeros = len(digits) - len(digits.rstrip('0')) if decimals == 0 else 0
    return bool(approx and zeros and round(value, -zeros) == w)


def check(paths):
    f = load()
    problems = []
    for p in paths:
        with open(p) as fh:
            text = fh.read()
        for start, written, name in numbers(text):
            line = text.count('\n', 0, start) + 1
            where = f'{p}:{line}: {written.strip()!r}'
            if name is None:
                problems.append(f'{where} has no marker (a fact, or <!--lit--> if it isn\'t data)')
            elif name == 'lit':
                continue
            elif name not in f:
                problems.append(f'{where} cites {name}, which data/facts.json lacks')
            elif not matches(written, f[name]['value'], text[max(0, start - 10):start]):
                problems.append(f"{where} doesn't match {name} = {f[name]['value']} ({f[name]['definition']})")
    return problems


def staged():
    out = subprocess.run(['git', 'diff', '--cached', '--name-only', '--diff-filter=ACM', '--', '*.md'],
                         capture_output=True, text=True, check=True).stdout
    return [p for p in out.splitlines() if p]


if __name__ == '__main__':
    cmd, args = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else ('', [])
    if cmd == 'check':
        problems = check(staged() if args == ['--staged'] else args)
        print('\n'.join(problems) or 'all numbers match their facts')
        sys.exit(1 if problems else 0)
    elif cmd == 'strip' and len(args) == 1:
        with open(args[0]) as fh:
            sys.stdout.write(MARKER.sub('', fh.read()))
    elif cmd == 'list':
        for k, v in load().items():
            print(f"{k} = {v['value']}  ({v['definition']})")
    else:
        sys.exit(__doc__ or 'usage: facts.py check FILE...|--staged, strip FILE, list')
