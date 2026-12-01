# Voting Insights

A prototype that makes data from the British Election Study (BES) explorable for the public.

Live version: https://josephnserat.github.io/bes-voting-insights/

The page has two parts. In *Explore the data*, users can look at twelve questions from Wave 29 of the BES Internet Panel and split the results by 2024 vote, age, gender, education and region. In *Compare yourself*, users answer five questions from the survey and see how close their answers are to the average voter of each party.

## Data

The data come from Wave 29 of the BES Internet Panel (fieldwork 5 to 19 July 2024, N = 31,098). The microdata are not included in this repository and can be downloaded from the BES website after registration. The repository only contains weighted aggregates in `bes_w29_summary.json`.

Fieldhouse, E., Green, J., Evans, G., Mellon, J., Prosser, C., Bailey, J., de Geus, R., Schmitt, H., van der Eijk, C., Griffiths, J., & Perrett, S. (2026). British Election Study Internet Panel Waves 1-31. DOI: 10.5255/UKDA-SN-8202-4

## Method

All estimates use the Wave 29 weight (`wt`), and the confidence intervals are based on the Kish effective sample size. Groups with fewer than 50 respondents are not shown, and "don't know" answers are excluded from means. The most important issue question was coded by the BES with an LLM (`mii_cat_llm`), and I grouped these codes into twelve categories. Closeness in *Compare yourself* is 100 minus the mean absolute distance between the user's answer and the weighted mean of a party's voters, with all questions rescaled to 0-100. The answers are processed in the browser and are not stored.

## Reproduce

```
python prepare_data.py path/to/BES2019_W29_v30_1.dta
python build_page.py
```

The scripts need Python 3 with pandas and numpy. The page is a single HTML file without external libraries.

This is a personal prototype and not an official product of the British Election Study.
