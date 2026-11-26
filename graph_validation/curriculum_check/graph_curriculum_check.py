"""Coarse external check of the 29 hard prerequisite edges against two public curricula (read 25 Nov 2026).

For each concept, the position of the first lesson whose title names the concept, in the reading order of
MDN "Learn web development" (core then extension modules) and of javascript.info Parts 1-2 (JavaScript
concepts only). An edge A -> B "follows" a curriculum when A's lesson comes before B's, "same lesson" when
both map to one lesson, "against" when it comes after, "not covered" when either concept has no lesson.
Curriculum order is a teaching sequence, not a prerequisite judgment, and the concept-to-lesson mapping
below was made by the authors; this is a consistency check, not independent validation.
"""
import csv
import json
from collections import Counter
from pathlib import Path

GRAPH = Path(__file__).resolve().parents[2] / 'final_research/rq2/adjudicated/knowledge_graph_adjudicated.json'
OUT = Path(__file__).resolve().parent

# concept -> (position, lesson title); None = no lesson in that curriculum
MDN = {
    'C01': (1, 'Basic HTML syntax'), 'C02': (10, 'Structuring documents'), 'C03': (22, 'Forms and buttons'),
    'C04': (20, 'Table accessibility'), 'C05': (2, 'Web page metadata'), 'C06': (25, 'Debugging HTML'),
    'C07': (37, 'Box model'), 'C08': (69, 'Positioning'), 'C09': (71, 'Flexbox'), 'C10': (73, 'CSS grid layout'),
    'C11': (76, 'Responsive web design'), 'C12': (39, 'Handling conflicts'), 'C13': (42, 'Values and units'),
    'C14': (88, 'Variables'), 'C15': (90, 'Numbers and operators'), 'C16': (98, 'Conditionals'),
    'C17': (102, 'Functions'), 'C18': (95, 'Arrays'), 'C19': (117, 'Debugging and error handling'),
    'C20': None, 'C21': (111, 'DOM scripting'), 'C22': (111, 'DOM scripting'), 'C23': (106, 'Events'),
    'C24': (149, 'Client-side web APIs: Introduction'), 'C25': (154, 'Asynchronous JavaScript: Introduction'),
    'C26': (155, 'Using promises'), 'C27': (155, 'Using promises'), 'C28': (113, 'Network requests'),
}
JSINFO = {
    'C14': (8, 'Variables'), 'C15': (9, 'Data types'), 'C16': (14, "Conditional branching: if, '?'"),
    'C17': (19, 'Functions'), 'C18': (29, 'Objects'), 'C19': (73, 'Error handling, "try...catch"'),
    'C20': (85, 'Modules, introduction'), 'C21': (96, 'DOM tree'), 'C22': (101, 'Modifying the document'),
    'C23': (106, 'Introduction to browser events'), 'C24': (95, 'Browser environment, specs'),
    'C25': (126, 'Event loop: microtasks and macrotasks'), 'C26': (76, 'Promise'), 'C27': (82, 'Async/await'),
    'C28': None,  # Fetch is in Part 3, which the site says has no reading order
}


def verdict(table, a, b):
    if a not in table:
        return 'not in scope'
    if table[a] is None or table[b] is None:
        return 'not covered'
    pa, pb = table[a][0], table[b][0]
    return 'follows' if pa < pb else 'same lesson' if pa == pb else 'against'


g = json.loads(GRAPH.read_text(encoding='utf-8'))
name = {n['conceptId']: n['name'] for n in g['nodes']}
edges = [e for e in g['edges'] if e['relation'] == 'prerequisite']
assert len(edges) == 29
rows = []
for e in edges:
    a, b = e['from'], e['to']
    rows.append({'edge': e['edgeId'], 'parent': f'{a} {name[a]}', 'child': f'{b} {name[b]}',
                 'mdn_parent': (MDN[a] or ('', 'none'))[1], 'mdn_child': (MDN[b] or ('', 'none'))[1],
                 'mdn': verdict(MDN, a, b),
                 'jsinfo_parent': (JSINFO.get(a) or ('', ''))[1], 'jsinfo_child': (JSINFO.get(b) or ('', ''))[1],
                 'jsinfo': verdict(JSINFO, a, b)})
with open(OUT / 'GRAPH_CURRICULUM_CHECK.csv', 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print('MDN (29 edges):', dict(Counter(r['mdn'] for r in rows)))
print('javascript.info (JS edges):', dict(Counter(r['jsinfo'] for r in rows if r['jsinfo'] != 'not in scope')))
for r in rows:
    if 'against' in (r['mdn'], r['jsinfo']):
        print(r['edge'], r['parent'], '->', r['child'], '| MDN', r['mdn'], '| jsinfo', r['jsinfo'])
