"""Weighted aggregates of BES Internet Panel Wave 29 for the Voting Insights prototype.

The microdata are not part of this repository (download from britishelectionstudy.com).
Only aggregated tables are written to bes_w29_summary.json. Groups with fewer than
MIN_N respondents are suppressed, and confidence intervals use the Kish effective sample size.

    python prepare_data.py path/to/BES2019_W29_v30_1.dta
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

MIN_N = 50
WEIGHT = 'wt'
OUT = Path(__file__).resolve().parent / 'bes_w29_summary.json'
DK = ("Don't know",)

# breakdowns
VOTE_GROUPS = [
    ('lab', 'Labour', ['Labour']),
    ('con', 'Conservative', ['Conservative']),
    ('ref', 'Reform UK', ['Brexit Party/Reform UK']),
    ('ld', 'Liberal Democrat', ['Liberal Democrat']),
    ('grn', 'Green', ['Green Party']),
    ('snp', 'SNP', ['Scottish National Party (SNP)']),
    ('pc', 'Plaid Cymru', ['Plaid Cymru']),
    ('oth', 'Other / independent', ['Other', 'An independent candidate']),
    ('dnv', 'Did not vote', None),
]
EDU_ORDER = ['No qualifications', 'Below GCSE', 'GCSE', 'A-level', 'Undergraduate', 'Postgrad']
EDU_LABELS = {'Undergraduate': 'Undergraduate degree', 'Postgrad': 'Postgraduate degree'}
AGE_ORDER = ['18-25', '26-35', '36-45', '46-55', '56-65', '66+']
REGION_ORDER = ['North East', 'North West', 'Yorkshire and the Humber', 'East Midlands', 'West Midlands',
                'East', 'London', 'South East', 'South West', 'Wales', 'Scotland']

# mii_cat_llm (open answers coded by the BES with an LLM), grouped into broader categories
MII_GROUPS = [
    ('Cost of living', ['Living costs', 'Inflation', 'Economy-personal']),
    ('Economy and taxes', ['Economy-general', 'Taxation', 'Debt/deficit', 'Unemployment', 'International trade']),
    ('Immigration and asylum', ['Immigration', 'Asylum']),
    ('Health and social care', ['Health', 'Social care']),
    ('Environment', ['Environment']),
    ('Housing', ['Housing']),
    ('Poverty and inequality', ['Inequality', 'Poverty', 'Welfare', 'Austerity']),
    ('Politics and democracy', ['Partisan-neg', 'Pol-neg', 'Election outcome', 'Constitutional', 'Devolution',
                                'Scot-ind', 'Referendum unspecified']),
    ('Defence and foreign affairs', ['Defence', 'War', 'Foreign affairs', 'Foreign emergency']),
    ('Crime', ['Crime', 'Terrorism']),
    ('Europe', ['Europe']),
]

# items
# mean = numeric scale, stack = ordered categories, heat = nominal categories
ITEMS = [
    dict(key='leftRight', topic='Values', kind='mean', label='Left–right self-placement',
         low='Left', high='Right', min=0, max=10),
    dict(key='redistSelf', topic='Values', kind='mean', label='Income redistribution',
         low='Government should try to make incomes equal', high='Government should be less concerned about equal incomes',
         min=0, max=10),
    dict(key='immigSelf', topic='Values', kind='mean', label='Immigration',
         low='Allow many fewer', high='Allow many more', min=0, max=10),
    dict(key='al1', topic='Values', kind='stack', label='Young people today don’t respect traditional British values'),
    dict(key='al2', topic='Values', kind='stack', label='For some crimes, the death penalty is the most appropriate sentence'),
    dict(key='euRefVoteAfter', topic='Values', kind='stack', label='Vote in a new referendum on EU membership'),
    dict(key='satDemUK', topic='Democracy', kind='stack', label='Satisfaction with democracy in the UK'),
    dict(key='trustMPs', topic='Democracy', kind='mean', label='Trust in MPs in general',
         low='No trust', high='A great deal of trust', min=1, max=7),
    dict(key='voterIDSupport', topic='Democracy', kind='stack', label='Requiring photo ID for voting'),
    dict(key='polAttention', topic='Democracy', kind='mean', label='Attention to politics',
         low='Pay no attention', high='Pay a great deal of attention', min=0, max=10),
    dict(key='econGenRetro', topic='Economy and issues', kind='stack', label='The general economic situation in the UK over the last 12 months'),
    dict(key='mii', topic='Economy and issues', kind='heat',
         label='Most important issue facing the country (open answers, coded by an LLM)'),
]

# questions for 'Compare yourself'
COMPARE = [
    dict(key='redistSelf', short='Income redistribution', min=0, max=10,
         text='Some people feel that the government should make much greater efforts to make people’s incomes more equal. '
              'Other people feel that the government should be much less concerned about how equal people’s incomes are. '
              'Where would you place yourself?',
         low='Government should try to make incomes equal', high='Government should be less concerned about equal incomes'),
    dict(key='immigSelf', short='Immigration', min=0, max=10,
         text='Some people think that the UK should allow many more immigrants to come to the UK to live, while others '
              'think that the UK should allow many fewer immigrants. Where would you place yourself?',
         low='Allow many fewer', high='Allow many more'),
    dict(key='euRefVoteAfter', short='EU membership', binary=['Rejoin the EU', 'Stay out of the EU'],
         text='If there was another referendum on EU membership, how do you think you would vote?'),
    dict(key='al2', short='Death penalty', agree=True,
         text='How much do you agree or disagree with the following statement? For some crimes, the death penalty is the most appropriate sentence.'),
    dict(key='satDemUK', short='Satisfaction with democracy', ordinal=True,
         text='On the whole, how satisfied or dissatisfied are you with the way that democracy works in the UK?'),
]
COMPARE_PARTIES = ['lab', 'con', 'ref', 'ld', 'grn', 'snp', 'pc']


def wstats(x, w):
    """Weighted mean and 95% CI with the Kish effective sample size."""
    m = np.average(x, weights=w)
    var = np.average((x - m) ** 2, weights=w)
    n_eff = w.sum() ** 2 / (w ** 2).sum()
    se = np.sqrt(var / n_eff)
    return m, m - 1.96 * se, m + 1.96 * se


def scale_values(s, lo, hi):
    """Map categorical 0-10 or 1-7 scales (end points labelled) to numbers; DK -> NaN."""
    cats = list(s.cat.categories)
    valid = [c for c in cats if c not in DK]
    mapping = {c: lo + i for i, c in enumerate(valid)}
    assert len(valid) == hi - lo + 1, (s.name, valid)
    return s.map(mapping).astype(float), s.isin(DK)


def main(path):
    cols = ['wt', 'p_past_vote_2024', 'p_turnout_2024', 'ageGroup', 'gender', 'p_edlevel', 'gor', 'mii_cat_llm', 'starttime'] + \
           [i['key'] for i in ITEMS if i['key'] != 'mii']
    df = pd.read_stata(path, columns=cols)
    w = df[WEIGHT].astype(float)

    # groups
    groups = {'all': {'label': 'All respondents', 'groups': [('all', 'All respondents', pd.Series(True, index=df.index))]}}
    vote = []
    for key, label, vals in VOTE_GROUPS:
        mask = (df.p_turnout_2024 == 'No, I did not vote') if vals is None else df.p_past_vote_2024.isin(vals)
        vote.append((key, label, mask))
    groups['vote'] = {'label': 'Vote at the 2024 General Election', 'groups': vote}
    groups['age'] = {'label': 'Age group', 'groups': [(a, a.replace('-', '–'), df.ageGroup == a) for a in AGE_ORDER]}
    groups['gender'] = {'label': 'Gender', 'groups': [(g.lower(), g, df.gender == g) for g in ['Female', 'Male']]}
    groups['edu'] = {'label': 'Education', 'groups': [(e, EDU_LABELS.get(e, e), df.p_edlevel == e) for e in EDU_ORDER]}
    groups['region'] = {'label': 'Region', 'groups': [(r, r, df.gor == r) for r in REGION_ORDER]}

    mii_map = {src: tgt for tgt, srcs in MII_GROUPS for src in srcs}
    df['mii'] = df.mii_cat_llm.astype(object).map(lambda v: mii_map.get(v, 'Other') if isinstance(v, str) and v != 'Uncoded' else np.nan)

    # explore tables
    items_out, results = [], {}
    for it in ITEMS:
        key, s = it['key'], df[it['key']]
        meta = {k: v for k, v in it.items()}
        if it['kind'] == 'mean':
            x, dk = scale_values(s, it['min'], it['max'])
        elif it['kind'] == 'stack':
            meta['categories'] = [c for c in s.cat.categories]
        else:
            meta['categories'] = [g for g, _ in MII_GROUPS] + ['Other']
        items_out.append(meta)
        results[key] = {}
        for gk, g in groups.items():
            rows = []
            for code, label, mask in g['groups']:
                answered = mask & s.notna()
                n = int(answered.sum())
                row = {'key': code, 'label': label, 'n': n}
                if n < MIN_N:
                    row['suppressed'] = True
                    rows.append(row)
                    continue
                if it['kind'] == 'mean':
                    ok = answered & x.notna()
                    m, lo, hi = wstats(x[ok].values, w[ok].values)
                    row.update(mean=round(m, 2), lo=round(lo, 2), hi=round(hi, 2),
                               dk=round(100 * w[answered & dk].sum() / w[answered].sum(), 1),
                               dist=[round(100 * w[ok & (x == v)].sum() / w[ok].sum(), 1)
                                     for v in range(it['min'], it['max'] + 1)])
                else:
                    tot = w[answered].sum()
                    row['pct'] = [round(100 * w[answered & (s == c)].sum() / tot, 1) for c in meta['categories']]
                rows.append(row)
            results[key][gk] = rows

    # compare yourself
    vote_masks = {k: m for k, _, m in vote}
    comp_out = []
    for q in COMPARE:
        s = df[q['key']]
        if 'binary' in q:
            options = q['binary']
            valid = s.isin(options)
            x = s.map({options[0]: 0.0, options[1]: 1.0}).astype(float)
        else:
            options = [c for c in s.cat.categories if c not in DK]
            if 'min' in q:
                x, _ = scale_values(s, q['min'], q['max'])
                options = list(range(q['min'], q['max'] + 1))
            else:
                x = s.map({c: float(i) for i, c in enumerate(options)}).astype(float)
            valid = x.notna()
        k = len(options)
        stats = {}
        for gk in ['all'] + COMPARE_PARTIES:
            mask = (pd.Series(True, index=df.index) if gk == 'all' else vote_masks[gk]) & valid
            ww, xx = w[mask], x[mask]
            dist = [round(100 * ww[xx == i].sum() / ww.sum(), 1) for i in range(k)] if 'min' not in q else \
                   [round(100 * ww[xx == v].sum() / ww.sum(), 1) for v in options]
            pos = xx - (q.get('min', 0))  # 0..k-1
            stats[gk] = {'n': int(mask.sum()), 'mean': round(float(np.average(pos, weights=ww)) / (k - 1), 3), 'dist': dist}
        comp_out.append({**{kk: vv for kk, vv in q.items() if kk not in ('binary',)},
                         'options': [str(o) for o in options], 'stats': stats})

    out = {
        'meta': {
            'title': 'BES Voting Insights (prototype)',
            'source': 'British Election Study Internet Panel, Wave 29',
            'fieldwork': f"{df.starttime.min().day} to {df.starttime.max().day} {df.starttime.max():%B %Y}",
            'n': int(len(df)),
            'weight': 'wt (Wave 29 weight)',
            'min_n': MIN_N,
            'citation': 'Fieldhouse, E., Green, J., Evans, G., Mellon, J., Prosser, C., Bailey, J., de Geus, R., '
                        'Schmitt, H., van der Eijk, C., Griffiths, J., & Perrett, S. (2026). British Election Study '
                        'Internet Panel Waves 1–31. DOI: 10.5255/UKDA-SN-8202-4',
        },
        'breakdowns': {k: {'label': g['label'], 'groups': [{'key': c, 'label': l} for c, l, _ in g['groups']]} for k, g in groups.items()},
        'parties': [{'key': k, 'label': l} for k, l, _ in VOTE_GROUPS if k in COMPARE_PARTIES],
        'items': items_out,
        'results': results,
        'compare': comp_out,
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print('wrote', OUT, OUT.stat().st_size, 'bytes')


if __name__ == '__main__':
    main(sys.argv[1])
