# Seoul Art On View

A weekly updated map of current exhibitions at museums, galleries and nonprofit spaces in Seoul and Gyeonggi, by JESPR.

Live at https://seoulart.jes-pr.com

- `data/exhibitions.json`: exhibition records (updated weekly)
- `data/map.json`: map outlines
- `template.html`: page template
- `build.py`: writes `index.html`, `sitemap.xml` and `robots.txt` from the template and data. Run `python3 build.py` after changing the data.
