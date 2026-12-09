# Reperio

*Latin for "I find."*

Reperio is a map of small multifamily buildings in New York City (3 to 100 units, under $50 million) ranked by how likely their owners are to run into tax trouble. I built it to find owners who might be ready to sell, using only free public data.

**Live demo:** https://tarekmet.github.io/reperio-demo/

## What you are looking at

About 140,000 buildings across Brooklyn, Queens, the Bronx and Manhattan are scored from the city's property tax and housing records. Each one lands in a decile, from 1 (least likely to show distress) to 10 (most). The map shows the top two. Click a dot to see the building's facts and three plain-English reasons for its rank. The Analysis tab has the test results, and the Guide tab explains the method and where it is weak.

Staten Island is left out. The city's deed records have no Richmond County sales, so there is nothing to test it against.

## How much to trust it

Most of the project is about not fooling myself. Before building the model I wrote down the accuracy it would need to reach, and then tested it on buildings it had never seen.

The ranking separates buildings that later appeared on the city's unpaid-tax lien list from those that did not. On a held-out set it scores an AUC of about 0.78, where 0.5 is a coin flip, and the top decile contains roughly 3.7 times the average rate of lien listings.

It has real limits:

- It measures tax distress, which is mostly unpaid property tax. It is not a foreclosure predictor, and for completed foreclosure sales on their own it is weak.
- It is a ranking, not a probability. A building in decile 10 does not have a stated chance of anything.
- It is a good deal weaker when you compare buildings inside one borough or size band than across the whole city.
- I also tried to score how attractive a building is to buy. With public data I could not make that hold up, so the map only shows it as a labelled, unvalidated checklist.

The earlier composite score I started with showed little predictive power in testing, so it was dropped.

## The data

NYC PLUTO and Department of Finance assessment rolls, the tax lien list, ACRIS deeds, and HPD violations and litigation. A daily job pulls Google News headlines on rent regulation, financing and distress. Those are tagged by keyword and shown in the News tab, and they do not affect any score.

## What is in this repository

Only what is needed to show the map: the built page, the vector tiles under `tiles/`, `news.json`, the news collector in `pipeline/` and a small local server. The pipeline, model fitting and test protocol live in a private repository. If you would like to see them, or have thoughts on the method, get in touch.

To run it locally, use the small server included here. The tiles are read with HTTP range requests, which a file URL or Python's default `http.server` do not support:

```
python3 serve_range.py . 8001
```

then open http://127.0.0.1:8001.

## Disclaimer

This is a research and screening tool, not investment, legal or financial advice. Scores are estimates built from public data and have not been verified for any individual building. Confirm rents, loan terms, violations and condition yourself before acting on anything here. Map data from NYC Open Data. Basemaps by OpenStreetMap contributors, CARTO and Esri.
