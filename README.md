# Szakács könyv

Hungarian-language cookbook web app.

## Build the app

The GitHub Actions workflow runs automatically when changes are pushed to `main`. You can also start it from the Actions tab with **Build Szakács könyv → Run workflow**.

After a successful run:

1. Open the completed workflow run.
2. Download the `cookbook-site` artifact.
3. Unzip it and open `index.html` in a browser.

The artifact is a static website; it does not need a server to run locally.

## Recipe sources

The build combines two collections:

- The Hungarian Wikibooks cookbook (`hu.wikibooks.org`), downloaded during each build. These recipes are marked CC BY-SA 4.0 and link back to the original page and author history.
- Curated Hungarian adaptations of Romanian and Transylvanian recipes, stored in `data/romanian_transylvanian_hu.json`. Each entry keeps its original Romanian title, region, source link, attribution, licence and translation note.

The historical recipes are based on Zotti Hodoș's *Poftă Bună!* (Caransebeș, 1902) and the 1842 edition of *200 rețete cercate de bucate* by Mihail Kogălniceanu and Costache Negruzzi. The collection also includes modern user-contributed Dicesia recipes such as Cluj-style sarmale and Bucharest mici, adapted from pages published under CC BY-SA 4.0. The Hungarian texts are edited adaptations, not literal transcriptions. Where the historical source does not give modern quantities, the amounts are estimates for current home cooking; this is recorded on the recipe itself. CC BY-SA material and its adaptations must retain the licence and attribution shown on each recipe.

To add a regional recipe, add an entry to `data/romanian_transylvanian_hu.json`. Keep the original title and source attribution, and provide `region`, `source_url`, `source_title`, ingredient and preparation arrays. The builder validates this file before creating the app.

## Publishing a public website

The workflow currently builds and uploads the static site as an artifact; it does not deploy GitHub Pages.

To publish with GitHub Pages, Pages must be enabled in repository Settings and the repository owner needs a GitHub plan that supports Pages for the repository's visibility. A public Pages website is visible to anyone, even when the source repository itself is private. Do not make this repository public unless you are comfortable publishing its source code.

## Important recipe notes

- The app includes both source-transcribed recipes and modernized historical adaptations. Read the source note on each regional recipe.
- Recipe amounts in historical adaptations may be estimates.
- Automatically classified categories and allergen indicators are informational only. Always verify ingredients and packaging labels, especially for allergies.
- For future additions, prefer public-domain historical works or recipes with an explicit open licence. Do not copy modern recipe-site text without permission.
