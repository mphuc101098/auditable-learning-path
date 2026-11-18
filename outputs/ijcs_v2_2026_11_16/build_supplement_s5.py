"""Build Supplementary Table S5 (per-split response-prediction results) as Markdown and DOCX.

Reads the recorded result files only; computes nothing new. Supplementary Tables S1-S4 are untouched.
"""
import csv
import json
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

O = Path(__file__).resolve().parent
R = O.parents[1]
res = json.loads((R / 'research_audit/revision_splits_2026_11_16/RESULTS_SPLITS.json').read_text(encoding='utf-8'))
deep = json.loads((R / 'research_audit/revision_dkt_2026_11_16/RESULTS_GPU_2.json').read_text(encoding='utf-8'))['models']
classical = {(r['scope'], r['model']): r for r in csv.DictReader((R / 'final_research/rq1/final_run/model_metrics.csv').open(encoding='utf-8'))}

ARMS = [('global_prior', 'Global prior', 'global_prior'), ('skill_prior', 'Skill prior', 'skill_prior'), ('pfa', 'Regularized PFA', 'pfa_probability'),
        ('bkt', 'Fitted BKT', 'bkt_probability'), ('dkt', 'DKT', None), ('akt', 'AKT', None)]
METRICS = ['auc', 'log_loss', 'brier', 'rmse', 'accuracy', 'macro_learner_auc', 'macro_skill_rmse']
HEAD = ['Split', 'Model', 'Test interactions', 'AUC', 'Log loss', 'Brier', 'RMSE', 'Accuracy', 'Mean learner AUC', 'Macro skill RMSE']
SPLITS = [str(s) for s in res['split_seeds']]
assert len(SPLITS) == 5 and all(set(res['splits'][s]['metrics']) == {a for a, _, _ in ARMS} for s in SPLITS)

# Original split: archived values, as reported in the manuscript.
original = {}
for arm, _, name in ARMS:
    row = dict(res['frozen_split_20260818'][arm])
    if name:
        row['macro_learner_auc'] = float(classical[('macro_learner', name)]['auc'])
        row['macro_skill_rmse'] = float(classical[('macro_skill', name)]['rmse'])
    else:
        row['macro_learner_auc'] = deep[arm.upper()]['macro_learner']['auc']
        row['macro_skill_rmse'] = deep[arm.upper()]['macro_skill']['rmse']
    original[arm] = row
assert abs(original['bkt']['macro_learner_auc'] - deep['BKT']['macro_learner']['auc']) < 1e-9  # two archives agree on BKT


def fmt(x):
    return f'{x:.6f}'


rows = [['Original', label, '47,921'] + [fmt(original[arm][m]) for m in METRICS] for arm, label, _ in ARMS]
for letter, s in zip('ABCDE', SPLITS):
    block = res['splits'][s]
    rows += [[letter, label, f"{block['test_interactions']:,}"] + [fmt(block['metrics'][arm][m]) for m in METRICS] for arm, label, _ in ARMS]
summary = [[label, stat] + [fmt(res['summary_over_new_splits'][arm][m][key]) for m in METRICS]
           for arm, label, _ in ARMS for stat, key in [('Mean', 'mean'), ('SD', 'sd'), ('Minimum', 'min'), ('Maximum', 'max')]]
defined = [res['splits'][s]['learners_with_defined_auc'] for s in SPLITS]
assert all(res['splits'][s]['test_learners'] == 625 for s in SPLITS)

TITLE = 'Supplementary Table S5. Response-prediction benchmark on the original learner split and on five further learner splits'
NOTE = (
    'All six models are reported for every split; no result is omitted. Splits A–E were drawn by the procedure of the original split '
    '(learner identifiers sorted, shuffled with a seeded generator, cut 70/15/15) with split seeds 20260819–20260823 in this order; the '
    'original split uses seed 20260818. Each test set has 625 learners; 98, 85, 94, 85 and 90 test learners of splits A–E also belong to '
    'the original test set. The classical models were refitted with the frozen configuration. DKT and AKT were retrained on the GPU with '
    'training seed 20260818. Each model was scored once per split. Rows for the original split repeat the values reported in Section 4.4.1 '
    '(Table VI of the manuscript; its DKT row is the CPU-trained run) and are not included in the summary. Pooled metrics weight every '
    'scored interaction equally. Mean learner AUC is the unweighted mean over test learners with both outcome classes (529 of 625 in the '
    f'original split; {", ".join(map(str, defined[:-1]))} and {defined[-1]} in splits A–E); macro skill RMSE is the unweighted mean over '
    'skills. The check is post hoc and descriptive: the splits reuse the same 4,163 learners and are not independent replications, and no '
    'interval or significance test was computed.')
SUMMARY_TITLE = 'Summary over the five further splits (A–E)'
SUMMARY_NOTE = 'SD is the sample standard deviation over the five splits. The original split is not included.'
SUMMARY_HEAD = ['Model', 'Statistic'] + HEAD[3:]


def md_table(head, body, left):
    lines = ['| ' + ' | '.join(head) + ' |', '| ' + ' | '.join('---' if i < left else '---:' for i in range(len(head))) + ' |']
    return lines + ['| ' + ' | '.join(r) + ' |' for r in body]


md = ['# ' + TITLE, '', NOTE, '', '## Per-split results', ''] + md_table(HEAD, rows, 2) + ['', '## ' + SUMMARY_TITLE, '', SUMMARY_NOTE, ''] + md_table(SUMMARY_HEAD, summary, 2)
(O / 'SUPPLEMENTARY_TABLE_S5.md').write_text('\n'.join(md) + '\n', encoding='utf-8', newline='\r\n')

doc = Document()
section = doc.sections[0]
section.page_width, section.page_height = Inches(8.268), Inches(11.693)
section.left_margin = section.right_margin = Inches(0.65)
section.top_margin = section.bottom_margin = Inches(0.70)
normal = doc.styles['Normal']
normal.font.name = 'Times New Roman'
normal.element.rPr.rFonts.set(qn('w:eastAsia'), 'Times New Roman')
normal.font.size = Pt(10)


def paragraph(text, bold=False, after=6):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.bold = bold
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.space_before = Pt(0)
    return p


def table(head, body, left, widths):
    t = doc.add_table(rows=1, cols=len(head))
    t.style = 'Table Grid'
    t.autofit = False
    header = OxmlElement('w:tblHeader')  # repeat the header row on every page
    header.set(qn('w:val'), 'true')
    t.rows[0]._tr.get_or_add_trPr().append(header)
    for r, values in enumerate([head] + body):
        cells = t.rows[0].cells if r == 0 else t.add_row().cells
        for i, value in enumerate(values):
            cells[i].width = Inches(widths[i])
            p = cells[i].paragraphs[0]
            p.paragraph_format.space_after = p.paragraph_format.space_before = Pt(0)
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if i < left else WD_ALIGN_PARAGRAPH.RIGHT
            run = p.add_run(value)
            run.font.size = Pt(8)
            run.bold = r == 0
    return t


paragraph(TITLE, bold=True)
paragraph(NOTE)
table(HEAD, rows, 2, [0.55, 1.05, 0.75] + [0.66] * 7)
doc.add_page_break()  # keep the summary table on one page
paragraph(SUMMARY_TITLE, bold=True)
paragraph(SUMMARY_NOTE)
table(SUMMARY_HEAD, summary, 2, [1.05, 0.75] + [0.73] * 7)
doc.core_properties.author = ''  # the library's default template names itself as author
doc.core_properties.comments = ''
doc.save(O / 'IJCS_supplementary_table_S5.docx')
print('rows', len(rows), 'summary rows', len(summary))
for r in rows[:6] + rows[6:12]:
    print(r)
