# Szakács könyv

Hungarian cookbook web app. The recipes come from the Hungarian Wikibooks cookbook
(hu.wikibooks.org, "Szakácskönyv"), licensed CC BY-SA 4.0. Every recipe links back to its
Wikibooks page and to the page history, which lists the authors.

## Set up (works from a phone browser)

1. Create a **public** GitHub repository and upload `build.py`, `template.html` and `README.md`.
2. Add `build.yml` as `.github/workflows/build.yml` (Add file, Create new file, type that path,
   paste the content).
3. Settings, Pages, Build and deployment, Source: **GitHub Actions**.
4. Actions tab, "Build Szakács könyv", Run workflow. It takes a few minutes. The site is then at
   `https://USERNAME.github.io/REPOSITORY/`. Open it and use "Add to Home screen".

## If something looks wrong

Open the finished run and download the `szakacskonyv-build` artifact. `report.txt` lists the
counts and the pages that could not be parsed, `raw_sample.json` holds sample pages. Send both
to Claude to tune the parser.

## Notes

- Type, category and allergens are detected automatically from the recipe text and can be wrong.
  Always check the ingredients when allergies matter.
- `recipes.json` (the recipe data) is CC BY-SA 4.0 (Wikibooks authors): share it under the same
  licence. The code is yours to license.
