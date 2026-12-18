#!/usr/bin/env python3
"""Turn local Claude Code history into an 'Agent Wrapped' (stdlib only).

Prompt text is classified in memory and thrown away. Only numbers, months, hours,
built-in tool names and fixed captions reach the output."""
import argparse, collections as C, datetime as dt, glob, json, os, re

p = argparse.ArgumentParser()
p.add_argument('--out', default='~/agent-wrapped.html')
p.add_argument('--exact', action='store_true')
p.add_argument('--project', action='append', default=[], help='generic one-line description of something you built (repeatable, max 4)')
a = p.parse_args()
root = os.path.expanduser(os.environ.get('CLAUDE_CONFIG_DIR', '~/.claude'))

def rows(path):
    try:
        with open(path, errors='ignore') as f:
            for line in f:
                try: r = json.loads(line)
                except ValueError: continue
                if isinstance(r, dict): yield r
    except OSError: return

def low(n):
    if a.exact or n < 20: return n
    step = 10 ** max(len(str(n)) - 2, 1)
    return n // step * step
def fmt(n): return f'{low(n):,}' + ('' if a.exact or n < 20 else '+')
late = lambda h: h >= 23 or h < 4

months, hours, days = C.Counter(), C.Counter(), set()
for r in rows(os.path.join(root, 'history.jsonl')):
    ts, text = r.get('timestamp'), r.get('display')
    if not isinstance(text, str) or not isinstance(ts, (int, float)): continue
    t = dt.datetime.fromtimestamp(ts / 1000)
    months[(t.year, t.month)] += 1; hours[t.hour] += 1; days.add(t.date())
if not months: raise SystemExit('No prompt history found.')
words = [len(r['display'].split()) for r in rows(os.path.join(root, 'history.jsonl'))
         if isinstance(r.get('display'), str) and not r['display'].startswith('/')]

tool, seen, first = C.Counter(), set(), None
for path in glob.glob(os.path.join(root, 'projects', '**', '*.jsonl'), recursive=True):
    for r in rows(path):
        msg = r.get('message')
        if r.get('type') != 'assistant' or not isinstance(msg, dict): continue
        for b in msg.get('content') if isinstance(msg.get('content'), list) else []:
            if not isinstance(b, dict) or b.get('type') != 'tool_use' or b.get('id') in seen: continue
            seen.add(b.get('id'))
            stamp, name = r.get('timestamp'), str(b.get('name'))
            if isinstance(stamp, str) and (first is None or stamp < first): first = stamp
            tool['all'] += 1
            if name.startswith('mcp__'): tool['mcp'] += 1
            elif name in ('Agent', 'Task'): tool['agents'] += 1
            elif name in ('Edit', 'Write'): tool['edit'] += 1
            elif name == 'Bash': tool['bash'] += 1
own = len(glob.glob(os.path.join(root, 'skills', '*', 'SKILL.md')))

keys = sorted(months)
label = lambda k: dt.date(k[0], k[1], 1).strftime('%b %Y')
total, calls = sum(months.values()), max(tool['all'], 1)

# the noun is the stage reached, highest first
if own >= 10: title, line = 'The Toolsmith', 'I stopped repeating myself and gave the agent playbooks.'
elif tool['agents'] >= 20: title, line = 'The Orchestrator', 'One agent was not enough.'
elif tool['mcp'] >= 50: title, line = 'The Connector', 'I plugged the agent into the tools around the code.'
elif tool['edit'] >= 50: title, line = 'The Delegator', 'I stopped asking how, and started saying do it.'
else: title, line = 'The Explorer', 'Curious first. That is how it starts.'
# two adjectives: habit divided by a playful "typical" level, strongest two win
share = lambda hs: sum(hours[h] for h in hs) / total
traits = {'Relentless': len(days) / len(keys) / 18, 'Plugged-In': tool['mcp'] / calls / 0.25,
          'Terminal-Loving': tool['bash'] / calls / 0.4,
          'Straight-Talking': 14 * len(words) / max(sum(words), 1),
          'Night-Owl': share([22, 23, 0, 1, 2, 3]) / 0.15, 'Early-Bird': share(range(5, 9)) / 0.12,
          'Team-Building': min(tool['agents'] / 50, 2), 'Hands-On': tool['edit'] / calls / 0.15}
adj = sorted(traits, key=traits.get, reverse=True)[:2]

def low(n):
    if a.exact or n < 20: return n
    step = 10 ** max(len(str(n)) - 2, 1)
    return n // step * step
# peak hour, busiest day, longest session (breaks over 30 minutes do not count)
day_count, stamps = C.Counter(), C.defaultdict(list)
for r in rows(os.path.join(root, 'history.jsonl')):
    if isinstance(r.get('timestamp'), (int, float)): day_count[dt.date.fromtimestamp(r['timestamp'] / 1000)] += 1
for path in glob.glob(os.path.join(root, 'projects', '**', '*.jsonl'), recursive=True):
    for r in rows(path):
        if not isinstance(r.get('message'), dict): continue  # skip background log entries
        try: stamps[r.get('sessionId')].append(dt.datetime.fromisoformat(r['timestamp'].replace('Z', '+00:00')))
        except (KeyError, ValueError, AttributeError): pass
def active(ts):
    ts = sorted(ts)
    return sum(g for g in ((y - x).total_seconds() for x, y in zip(ts, ts[1:])) if g <= 1800) / 60
longest = int(max(map(active, stamps.values()), default=0))
hour = hours.most_common(1)[0][0]
vibe = ('Midnight engineer' if hour >= 23 or hour < 4 else 'Early bird' if hour < 9 else 'Morning planner' if hour < 12
        else 'Lunch-break shipper' if hour < 14 else 'Afternoon operator' if hour < 18 else 'Golden-hour builder')
moments = [['⏰', 'Peak hour', dt.time(hour).strftime('%I %p').lstrip('0'), vibe],
           ['📅', 'Busiest day', max(day_count, key=day_count.get).strftime('%d %b'), 'You were on a roll']]
if longest: moments.insert(1, ['🏃', 'Longest session', f'{longest // 60}h {longest % 60:02d}m', 'Deep focus mode'])

# toolkit: skills sorted into generic categories; names and descriptions never leave this loop
KINDS = {  # first match wins, checked against the skill's folder name, then its description
    'Code review and PRs': r'review|\bpr\b|pull request|merge',
    'Build and release': r'build|deploy|release|helm|jenkins|chart|publish',
    'Debugging and analysis': r'debug|bug|\brca\b|log|investigat|quer|analy|lookup',
    'Planning and docs': r'plan|spec|estimat|doc|design|writ|ticket|research',
    'Coding helpers': r'code|test|refactor|migrat|generat|api'}
kit = C.Counter()
for f in glob.glob(os.path.join(root, 'skills', '*', 'SKILL.md')):
    with open(f, errors='ignore') as h: about = h.read(600).lower()
    folder = os.path.basename(os.path.dirname(f)).lower().replace('-', ' ')
    kit[next((k for text in (folder, about) for k, rx in KINDS.items() if re.search(rx, text)), 'Everyday shortcuts')] += 1

data = {'kit': kit.most_common(6), 'projects': a.project[:4], 'moments': moments, 'year': str(keys[-1][0]), 'start': label(keys[0]), 'prompts': low(total), 'days': low(len(days)),
        # running total, so the curve only climbs
        'months': [[label(k), low(sum(months[j] for j in keys if j <= k))] for k in keys[-10:]],
        'since': label(tuple(map(int, first[:7].split('-')))) if first else label(keys[-1]),
        'stats': [[k, low(tool[v])] for k, v in (('actions taken', 'all'), ('shell commands', 'bash'),
                  ('connected-tool calls', 'mcp'), ('subagents launched', 'agents'))],
        'skills': low(own), 'persona': title, 'line': line, 'adj': ' · '.join(adj), 'rounded': not a.exact}

out = os.path.expanduser(a.out)
template = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'anim.html')
with open(template, encoding='utf-8') as f: page = f.read()
with open(out, 'w', encoding='utf-8') as f: f.write(page.replace('__DATA__', json.dumps(data)))
print(f'Wrote {out}')
print(f'Persona: {adj[0]}, {adj[1]} {title[4:]}')
