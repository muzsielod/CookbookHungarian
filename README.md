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

**Recommended: Cloudflare Pages.** It supports private GitHub repositories and has Python in its build image, so it can build and publish this site without relying on GitHub Actions runners.

1. In Cloudflare, open **Workers & Pages → Create application → Pages → Connect to Git**.
2. Authorize the Cloudflare GitHub App for this repository only, then select `muzsielod/CookbookHungarian` and branch `main`.
3. Set the build command to `python build.py` and the build output directory to `dist`.
4. The repository's `.python-version` pins Python 3.12.16. Leave the root directory at `/`.
5. Start the first deployment. Later pushes to `main` will build and publish automatically.

Cloudflare's Git integration supports private repositories, and its Pages build image supports Python. The site itself is public at its `*.pages.dev` address unless you add an access-control layer. Do not authorize the Cloudflare GitHub App for all repositories if it only needs this one.

GitHub Pages is another option, but GitHub Free supports it only for public repositories; private-repository Pages requires a supported paid plan. GitHub Pages sites are public by default. Keep the source repository private unless you are comfortable making its source code public.

## Important recipe notes

- The app includes both source-transcribed recipes and modernized historical adaptations. Read the source note on each regional recipe.
- Recipe amounts in historical adaptations may be estimates.
- Automatically classified categories and allergen indicators are informational only. Always verify ingredients and packaging labels, especially for allergies.
- For future additions, prefer public-domain historical works or recipes with an explicit open licence. Do not copy modern recipe-site text without permission.

## Disclaimer

**Development and content status.** This cookbook website and its recipe collection are in development. Recipes, translations, adaptations, category labels, quantities, timings, and cooking instructions have not all been independently tested or professionally reviewed. Historical recipes may omit modern measurements, and estimated quantities may produce different results depending on ingredients, equipment, and technique.

**Food and allergy safety.** Content is provided for general culinary information, not medical, nutritional, or food-safety advice. Ingredient and allergen indicators may be incomplete or wrong. Always inspect the original ingredient packaging, verify allergens and cross-contact risks, use safe food-handling practices, and check that food is thoroughly cooked. Do not rely on this site to determine whether a dish is safe for a person with an allergy, intolerance, or medical dietary requirement.

**No warranty or liability.** This software and content are provided “AS IS”, without warranties or guarantees of any kind. To the fullest extent permitted by applicable law, the author and contributors disclaim responsibility and liability for loss or damage arising from use of the site, recipes, translations, or generated content, including illness, allergic reactions, food spoilage, property damage, or data loss. Nothing in this notice excludes liability that cannot lawfully be excluded.

**Reuse and licensing.** The repository's `LICENSE` applies only to original software/build code and template files identified as project-authored. Recipe text, translations, datasets, images, and other source-derived material are not relicensed by that file: each item remains governed by the license and attribution recorded for its source. In particular, CC BY-SA material and adaptations must retain the required attribution and ShareAlike terms. Check each item's source and license before copying, modifying, or redistributing it.

## License

The **GNU GPL-2.0-or-later** license in `LICENSE` applies only to original project-authored software/build code and template files. It does **not** relicense recipe text, translations, datasets, images, or other source-derived content. Each content item remains governed by its own source license and attribution recorded in the data. In particular, CC BY-SA material and adaptations retain their attribution and ShareAlike obligations. Check the source metadata before reusing or redistributing any recipe or other content.
