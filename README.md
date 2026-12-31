# Recall Radar

[Check a package](https://coolcode.ca/recallradar/food/)

<!-- coolcode:guide -->
Search a product, brand, vehicle or recall number. Open a notice to check affected models, lots and instructions. No match doesn’t guarantee safety. **Filters** includes archived notices, issuers and model years. **More** opens specialist searches. Charts and trends follow the results.
Compare two Honda Civic years in Notice Garage or take a model from Vehicle history into the garage without entering a VIN.
Open **Check a package** to compare the two Aoun 800 g notices. Switch lot numbers to see how the same barcode leads to different printed dates. Always open the official instructions. A missing match never establishes safety.
Try **2019 Honda Civic** or **Ford F150**. A separate link shows the exact make and model in Transport Canada’s monthly archive. One campaign can list several years and counts once per model. The notice list and saved terms use the rolling 60-day vehicle details. Check outstanding repairs with the manufacturer.
Compare the same months across three years to distinguish a spike from a steady rise or fall. Try Salmonella, then open the notices that mention pistachios. Compare counts and shares, or include archived notices to see what changes. Each notice counts by its last update. Fewer updates alone cannot tell you whether a product got safer.
Saved terms run when you visit. The watchlist sends no background alerts.
For vehicles, search Transport Canada’s separate history by make, model and year. Confirm any suggested year against the registration. Check the manufacturer’s VIN lookup for outstanding repairs. For child seats, match the exact model number and manufacture date against the selected Transport Canada notices.
Save a term to compare visits. The next visit separates new, revised and missing matches. Recorded edits group by notice number, so two edits to the same notice count once. Open the history to see both versions even if an edit was reversed. Confirm affected lots in the official notice.
Choose U.S. products to look up a model or notice number. Switch to Incident reports to compare publication months for a product category. A report alone does not establish a recall.
<!-- /coolcode:guide -->

## Search and record pages

Keep the primary search, count and first official notice visible before charts or navigation lists. Preserve linked filters, chart fragments, watch comparisons and direct model-year routes. The product pages include static notice links even if their local search cannot start. Vehicle examples put the manufacturer’s VIN lookup above individual campaign details. Search terms stay in the browser.

The title opens the official notice. **Details** opens one record, including its issue, update date, source and any vehicle details. For example, [notice 59821](https://coolcode.ca/recallradar/#notice-59821) uses a public ID. Back returns to the prior search. An archived notice can load its own record without changing the archive filter. Missing records lead to the federal search. These links always use the latest published snapshot.

The build includes monthly vehicle makes in the Canadian snapshot. Brand searches that cannot start a make and model skip the larger model index. Older snapshots keep the previous lookup behaviour. Charts wait until opened to draw bars, while selected chart filters still narrow results when closed.

After a live build, set `CHROMIUM_PATH` if necessary and run the browser checks in `tests/records_browser.py`, `tests/downloads_browser.py`, `tests/topics_browser.py`, `tests/vehicle_browser.py`, `tests/charts_browser.py` and `tests/watch_browser.py`.

## Food package comparison

The [food lookup](https://coolcode.ca/recallradar/food/) compares a typed or scanned barcode and optional stamp with individual rows in selected official notices. Two published records for the same Aoun 800 g product illustrate the difference between a product code and a lot ([November 2025](https://recalls-rappels.canada.ca/en/alert-recall/aoun-brand-tahineh-recalled-due-salmonella-2), [December 2025](https://recalls-rappels.canada.ca/en/alert-recall/aoun-brand-tahineh-recalled-due-salmonella-3)). The example is hidden when those exact fields are unavailable. For all notices, check the entire official row and instructions, including conditions on dates or undeclared ingredients.

The daily Pages build derives the non-archived CFIA notice list from Health Canada’s [federal export](https://open.canada.ca/data/en/dataset/d38de914-c94c-429b-8ab1-8776c31643e3). It lacks structured UPC and lot fields. The standard-library reader in `scripts/food_labels.py` follows up to eight English recall pages per live build, covering up to 100 recent notices by update date plus selected examples. It accepts only a five-column affected-products table for the same notice ID and modification date. No attempt is made to infer combined rows, alternative formats or missing digits. Entries in `history/food-labels.json` are eligible for reuse for under 14 days, with a two-day interval for failed reads. A changed title, URL, product, issue or update date invalidates the retained table. The date shown for each table is its last successful read. Other edits can occur between captures. A skipped, expired or unreadable table leaves the official notice link searchable. The ordinary page build retains this file via the existing `history/` step. Offline builds reuse only records matching their input edition and never request new pages.

The browser validates retail check digits and compares 8, 12, 13 and 14 digit GTINs with left padding. Single-barcode photos use a browser detector when available or an offline EAN-8, EAN-13 and UPC-A reader with repeated scan lines and a check digit. [Local Tesseract assets and notices](web/cc-lens/NOTICE.txt) support optional text extraction after the user selects a crop. Confirm every photo result before comparing. Values remain editable. Clearing, typing or reading a new image removes stale results. No camera stream, account, image upload, storage or third-party OCR service is used. Follow-up links open the public original records without transmitting the visitor’s entries.

Run `python -m unittest discover -s tests`, `node --test tests/*.mjs` and `python scripts/build.py`. With the initial example tables present and Python Playwright installed, run `python tests/food_browser.py` on the built site to check a barcode image, actual local OCR, input privacy, two lots, invalid and unknown codes and narrow screens. Source and reuse information is linked on the food page.

## Saved searches and recorded edits

[Recorded edits](https://coolcode.ca/recallradar/changes/?show=changes) counts distinct Health Canada IDs and individual edits. Filtering includes intervening wording. First and latest values refer to the first and last recorded edit of each field. Added wording lists tokens new to the title or product field, including codes if present. It cannot establish affected batches. The export lacks a complete lot list. Review the official record and [subscribe to federal email alerts](https://recalls-rappels.canada.ca/en/subscribe).

Save a search on the home page to start a local comparison. The union of non-archived matches across all saved terms counts each ID once. Existing IDs that start matching are distinguished from new IDs. Records can stop matching after an edit, archival or departure from the rolling vehicle feed. A missing match does not establish withdrawal. The archive compares portal titles, products, issues, categories and archive flags only. Edits between captures or changes to supplementary vehicle details may go unseen.

The page reads the public history only for a saved watch. A successful visit stores the dated baseline of IDs, matching IDs and available matching official links under `coolcode:recallradar:watch-check:v1`. Editing saved terms restarts comparison. Removing the final term clears the baseline. No background checks run. An unchanged snapshot yields zero new changes. Older or inconsistent snapshots do not advance the baseline. Missing browser storage limits comparisons. No collector or schedule change is needed. After building, run `node --test tests/vehicle_search.mjs` and `CHROMIUM_PATH=/path/to/chromium python3 tests/watch_browser.py` with Python Playwright. This replays the retained edit archive with a synthetic common search label.

## What downloads on a visit

The Canadian search starts with current notices, all vehicle matches and the calendar coverage used by the charts. **Include archived notices** downloads the remaining records once. The browser verifies their digest before putting them back in their original positions. If the files disagree, the archive stays unchecked and the page labels the results as current only. Saving a search also loads the remaining records so the next comparison can distinguish a newly archived notice from a missing one. Returning watchlists, shared archive links and older browsers load the original complete snapshot.

U.S. products starts with the newest 30 listings, the full count and all available years. Searching, selecting a year or type, or browsing past those listings retrieves the complete U.S. file. The search waits for it before showing matches. The same request works for every search, keeping terms and filters in the browser. Incident counts remain separate.

The original Canadian and U.S. `notices.json` and `notices.json.gz` downloads remain available. The build prints byte counts and warns above 1.3 MB per Canadian part or 100 kB for the U.S. preview so new safety notices can still publish. After a live-source build, run `python3 tests/downloads_browser.py` with Playwright and Chromium to check transfer timing, archive verification, saved searches and retries. Set `CHROMIUM_PATH` for a locally installed browser.

## U.S. product search

[U.S. products](https://coolcode.ca/recallradar/us/) keeps a separate local search index. Try `KH158` and switch between recalls and warnings to see why the distinction matters. For affected models and instructions, open the official announcement. When the export supplies no direct link, copy its notice number and use the CPSC search. The index may lag new or amended notices. Neither a missing result nor a low count establishes safety.

- The U.S. Consumer Product Safety Commission [recalls CSV](https://www.cpsc.gov/s3fs-public/recall-data/recalls_recall_listing.csv) and [warnings CSV](https://www.cpsc.gov/s3fs-public/recall-data/product_safety_warning_listing.csv) supply the dated notices. The [recall RSS feed](https://www.cpsc.gov/Newsroom/CPSC-RSS-Feed/Recalls-RSS) and [latest listings](https://www.cpsc.gov/Recalls) supply recent links and additional headlines where the corresponding export lags. These sources require no key. Match by type, date and normalized title, never by number alone. The date beside a result is the publication date. Recent headlines can be missing model numbers and details.
- [Incident reports](https://coolcode.ca/recallradar/us/#reports) uses the [SaferProducts OData API](https://www.saferproducts.gov/FAQs/FrequentlyAskedQuestions11). GitHub Actions sends `SAFERPRODUCTS_APP_KEY` via HTTPS Basic authentication (key as username, blank password) only to `https://www.saferproducts.gov/WebApi/Cpsc.Cpsrms.Web.Api.svc/`. Join `IncidentDetails` to `ProductCategories` on `ProductCategoryId`. Count distinct `IncidentReportId` by month of `IncidentReportPublicationDate` and `ProductCategoryPublicName`. The query excludes narratives and personal details. Only category totals by month are published. CPSC cannot guarantee the accuracy or completeness of submissions. A report is separate from an official recall or warning. No adjustment is made for product sales, ownership or use.
- Each run writes a per-type breakdown in `web/us/data/status.json`. Export rows include records enriched with a link. Only additional official headlines newer than their respective export count as added. Admin verifies both totals and the latest supported date. Run `python -m unittest discover -s tests` before publishing through the normal Pages build.
- The first incident import covers the previous and current calendar months. Each run refreshes recent months and adds up to two earlier months until the current year and four preceding years are covered. Older counts are retained snapshots, so later edits may be absent. The daily Pages job runs `python3 scripts/us_products.py` before the regular build. On failure each source keeps its previous successful edition. The browser fetches just the selected view. A visitor’s search terms are processed locally. No Worker or visitor credential is needed. Freshness is tracked independently in `us/data/status.json` and `us/data/reports.json`. For another tool, reuse the public totals or the notice index, keeping dates, markets and types separate. Do not infer a product-specific incident history from category aggregates or combine them with vehicle counts.

## Which labels appear more or less often?

[Compare three years](https://coolcode.ca/recallradar/#trends). Try [Salmonella](https://coolcode.ca/recallradar/?group=issue&trend=Salmonella#trends), [airbags](https://coolcode.ca/recallradar/?group=issue&trend=Airbag#trends) or [toys and games](https://coolcode.ca/recallradar/?group=category&trend=Toys%20and%20games#trends). Select a year to read the matching notices. The Salmonella example also counts titles or product fields containing “pistachio” or “pistache”, ignoring case. That word match does not establish a common cause.

The comparison uses the same calendar months in three years, stopping before both the retrieval month and the latest observed portal month. Alternatively use the three prior calendar years. If an entire month has no dated portal rows across the snapshot, the comparison is withheld. A month with records can still have incomplete coverage. Revisions move notices between periods. A fall in notices cannot establish a change in safety.

Search filters apply independently of the date and label charts. For historical consistency only portal notices and their searchable fields count. The rolling vehicle feed cannot support a model comparison here. Each distinct label counts once per notice. Shares use all filtered portal notices in the period, including unlabelled rows. The lists rank the largest absolute count changes between the final two periods in each direction. The earliest period helps identify a temporary peak. Restrict either ranking to changes that continued in the same direction in both comparisons. The menu still includes all labels. Use the comparison link to reopen the chosen label, period mode, category, issuer and archive setting. Typed terms stay local, so this link is hidden during a text search.

## Explore notice charts

[Open the charts](https://coolcode.ca/recallradar/#charts) or [start with food inspection notices](https://coolcode.ca/recallradar/?issuer=CFIA#charts). Try selecting a year, then a month. Choose a label to see its history and read the matching notices. Select it again to remove it. **Clear chart selections** keeps the search filters. Chart choices stay in the current page. Only issuer and category search presets are carried in the address.

Each row contributes once to its most recent update date, including supplemental Transport Canada rows. Revisions can move notices between periods. An undated group retains records with missing or unusable dates. Each distinct label counts once per notice, with all matching notices in the selected period as the percentage denominator. The date chart respects the label selection, and the label chart respects the date selection. This keeps alternatives visible. The summary and results apply both.

The counts include safety alerts as well as recalls. They cannot measure product risk, injury rates or the number of affected units. Reporting changes, partial periods and archived records affect comparisons. Recent vehicle details use the 60-day feed. The separate vehicle history and reviewed child-seat data are outside the charts.

After building, run `python3 tests/charts_browser.py` with Playwright and Chromium. Set `CHROMIUM_PATH` to use an installed browser. Chart counting tests run with the existing `node --test tests/vehicle_search.mjs` check.

## Refresh the vehicle history

Treat the Transport Canada recall number as text. The monthly CSV includes seven-digit numbers and historical tire campaigns with six digits followed by T, such as [MOTOMASTER 197801T](https://coolcode.ca/recallradar/vehicle-history/?make=MOTOMASTER&year=1978). The importer preserves this suffix and stops on unfamiliar identifiers so the previous complete archive remains available during review.

The daily Pages job checks the full vehicle file once per UTC month from the fifth onward. It retries after a failed check and keeps the last successful archive available. Notice Garage reads this same copy. The retrieval date reports when we downloaded the file. Check current notices and manufacturer records for newer information.

The normal build also writes `vehicle-history/models.json` from the same per-make files, checking campaign totals. This optional index is fetched on demand. Only a selected public make, model and optional year travel to the vehicle history page. The archive and the notice list can overlap, so their counts must never be added.

Run `python3 scripts/refresh_vehicle_history.py` to download and process the current Transport Canada monthly CSV. For a local copy use `--file /path/to/vrdb_full_monthly.csv`. The download is approximately 204 MB and is partitioned by make for the browser. Review the resulting `web/vehicle-history/data/` changes, run the normal checks and publish `main`. This manual archive refresh is separate from the daily recent-notices collector.

## Checking a used vehicle

Open [vehicle recall history](https://coolcode.ca/recallradar/vehicle-history/#vin-check). Search the saved Canadian archive by make, model and year, or use the VIN field. Try the saved BMW X3 example to follow the steps. Check the four-digit model year against the registration. The [2011 BMW X3 records](https://coolcode.ca/recallradar/vehicle-history/bmw-x3-2011/) include a 2024 label notice and a separate airbag recall.

The vehicle page keeps the VIN field in volatile browser memory and clears it when leaving. Its local decoder matches the first eight characters, model-year character, assembly plant and confirmed year against saved public vPIC examples. Explicitly choosing the external decoder sends only characters 1–8 and 10, plus the year if supplied, directly to NHTSA. It excludes the check digit, plant and serial number. The VIN field has no form submission, analytics, URL persistence or web storage. A low-volume WMI or an incomplete vPIC response falls back to manual selection. The official U.S. decoder has limited coverage for vehicles built exclusively for other markets. The manufacturer link takes the visitor to its public lookup without passing a VIN.

Run `python3 scripts/refresh_vin_examples.py` to verify the bundled public patterns against [NHTSA’s API examples](https://vpic.nhtsa.dot.gov/api/Home/Index/LanguageExamples). Add a documented masked pattern and four-digit year to `EXAMPLES` to extend local coverage. Run `python3 scripts/refresh_manufacturers.py` to import make-specific HTTPS lookups from [Transport Canada’s directory](https://tc.canada.ca/en/road-transportation/defects-recalls-vehicles-tires-child-car-seats/find-vehicle-tire-child-car-seat-manufacturer). The six brands linked through the directory’s historical Mopar address and Kia use their maintained Canadian lookups. Buick, Cadillac, Chevrolet and GMC share the General Motors recall centre. Unlisted makes use the federal directory. Review changes, run `node --test tests/vehicle_search.mjs`, `python3 -m unittest discover -s tests` and the normal build, then publish on main. All three sources can be used without a key. To repeat the desktop and mobile privacy checks after a build, install Python Playwright and its Chromium browser, then run `python3 tests/vehicle_browser.py`. Set `CHROMIUM_PATH` to use an existing Chromium executable.

Search Canadian recall and safety notices by text, issuer and archive status. Save search terms in this browser. The watchlist runs on visits and has no background notifications.

The static snapshot combines the English Health Canada [recalls and safety alerts dataset](https://open.canada.ca/data/dataset/d38de914-c94c-429b-8ab1-8776c31643e3) and the [Transport Canada 60-day vehicle recall dataset](https://open.canada.ca/data/dataset/1991fef6-9dfe-40e2-a0c6-19c60ddf4a02) under the Open Government Licence – Canada. Vehicle models are attached by exact recall number from a Transport Canada notice title. Supplemental rows with no corresponding Health Canada notice link to the official vehicle recall search. Only the supplied vehicle records carry model details. Official notices provide instructions and affected products.

```sh
python3 scripts/build.py
python3 -m http.server --directory dist 8000
```

Build using optional local files with `--health-file` and `--transport-file`. GitHub Actions refreshes the snapshot daily and supports manual dispatch. The prior deployment remains available if an official download or validation fails.

The [snapshot metadata](https://coolcode.ca/recallradar/data-status.json) gives the retrieval timestamp, snapshot build date, record count, number of matched vehicle notices, and latest update recorded in the vehicle feed. Builds using saved input files leave the retrieval timestamp empty.

<!-- schedule-reliability -->
## Schedule reliability

GitHub Actions schedules refreshes through [pages.yml](.github/workflows/pages.yml) and [seat-check.yml](.github/workflows/seat-check.yml). GitHub can disable public schedules after 60 days of inactivity. The weekly [schedule guard](.github/workflows/schedule-guard.yml) asks GitHub to keep the listed workflows and the guard itself enabled. It can restore workflows disabled for inactivity, respects manual disables and never collects data.

The [CoolCode VPS watchdog](https://github.com/jsdyer/jsdyer.github.io/tree/main/services/refresh-watchdog) checks the central registry every five minutes. With GitHub App access, it can request an overdue run through GitHub Actions after a grace period. A dispatch alone does not confirm publication. Compare the [run history](https://github.com/jsdyer/recallradar/actions) with the published timestamps in the [target list](https://github.com/jsdyer/jsdyer.github.io/blob/main/services/refresh-watchdog/targets.json).
<!-- /schedule-reliability -->

## Consumer product topics

The [topic directory](https://coolcode.ca/recallradar/records/) groups notices under Health Canada’s own category labels. Each topic lists the twelve most recently updated non-archived notices. The search link opens the same complete category with brand, product and archive filters. A notice can appear in several groups. A topic appears in the result sitemap when its snapshot contains at least one notice. The existing daily workflow rebuilds these pages from the same source downloads. Edit `web/product-topics.json` to add another exact category label from the export.

The directory at `records/` combines the categories in `web/product-topics.json`. Each category and the combined view have a local search, optional archived notices and four selectable issue counts. The build writes the source rows beside each page. A notice counts once in the directory even if it belongs to several categories. Each distinct issue on a notice counts once, so the bars can overlap and missing issue labels contribute only to the denominator. Open a result to verify the federal notice.

Run `python3 tests/topics_browser.py` after the build to check the counts, filtering and static fallback. Set `CHROMIUM_PATH` to use an installed Chromium.

## Ready-to-use searches

- [Ford F-150 Recalls in Canada](https://coolcode.ca/recallradar/ford-f150.html). See notices with an exact Ford F-150 model entry in the retained Transport Canada data. Choose a model year to narrow the list. Open the official notice to confirm applicable vehicles and repair instructions.
- [Ford Escape Recalls in Canada](https://coolcode.ca/recallradar/ford-escape.html). Review Ford Escape safety notices and the model years listed by Transport Canada. Recent joined records include model details. For a complete history or an individual vehicle, follow the official recall and manufacturer VIN lookup guidance.

## Child-seat model and manufacture dates

[Canadian child-seat lookup](https://coolcode.ca/recallradar/car-seats/) initially covers six Transport Canada notices and 20 distinct model numbers from Cybex, Diono and Evenflo. The lookup preserves model punctuation, source day or month precision, multiple notices for one model and original corrective-action links. A month overlapping only part of a day-specific range requires a day to decide. This reviewed set has limited coverage. Reach the complete federal index from the lookup.

The [weekly checker](.github/workflows/seat-check.yml) opens each reviewed Transport Canada page in a fresh Chrome session with JavaScript available. It compares the original HTML response for the exact official URL against the reviewed main-content SHA-256 value in `web/car-seats/notices.json`. The check time advances only when every notice matches. A denied request, an unresolved security check or changed content leaves the previous time and listings intact. If Chrome times out, the run reports the last HTTP status seen for the exact notice in the main window, or indicates that no response arrived. The daily Pages build displays this separate check date above the lookup.

A separately installed VPS checker can submit the six main-content hashes through [independent verification](.github/workflows/vps-recovery.yml). Its only pinned collector file is `scripts/vps_recovery.py`. The receiver accepts a fresh dispatch from the watchdog App on main. It checks the same six URLs in the same order against the current reviews, validates the model count and advances only the check time. The receiver runs the offline tests against that updated review, including a temporary build with a pre-existing sitemap. It checks that the date and every official link appear on the page and that the new route joins the existing sitemap. It commits the verified receipt before requesting the ordinary Pages build. A refusal, incomplete set or changed notice still needs review. The weekly check stays in place.

To repeat the verification locally, run `python -m pip install playwright==1.62.0`, `python -m playwright install chromium` and `python scripts/check_seats.py --browser`. A visible browser opens for the review. A site that requires interaction must allow access to the actual page. If it does not, stop and leave the saved capture unchanged. The browser session is temporary. No cookies, screenshots or page contents go into the repository. All three collection paths require one unambiguous main section. Partial or incomplete HTML cannot renew the date. The direct HTTP option remains available with `python scripts/check_seats.py` where the publisher accepts it. After a complete check, inspect the change, run the tests below and publish the validated `web/car-seats/notices.json` on `main` to trigger Pages.

Review any changed source against the model numbers, manufacture range and current notice, amend the fields and digest and run `python scripts/check_seats.py`. The daily notices workflow continues separately. Unit and browser checks use `node --test tests/vehicle_search.mjs`, `python -m unittest discover -s tests`, `python scripts/build.py` and `python tests/vehicle_browser.py`.

Category pages filter by the year the publisher last updated each notice. All years includes rows without an update date. Search terms and filters remain in the browser. Open the linked federal record to check the full details.

The daily build compares Health Canada’s [JSON](https://recalls-rappels.canada.ca/sites/default/files/opendata-donneesouvertes/HCRSAMOpenData.json) and [CSV](https://recalls-rappels.canada.ca/sites/default/files/opendata-donneesouvertes/HCRSAMOpenData.csv) exports. Retries can request 4 MiB ranges with a consistent size and strong ETag. Each file must pass schema, size and record checks. We use the valid file with the most recent HTTP Last-Modified time. This is a file timestamp, separate from the retrieval time or any notice date. We never combine rows from different editions. The [snapshot metadata](https://coolcode.ca/recallradar/data-status.json) includes the chosen format, date, distinct IDs and any differences in ID coverage between valid files.

If only one file passes, the build can use it. If the latest notice date would go backwards, the two files disagree on IDs at the same timestamp, or the available edition predates the retained edition, publication stops and the prior site stays available. For offline builds, `--health-file` still accepts a saved JSON export and cannot advance the comparison history.

### Navigation on subpages

Keep the CoolCode tool home link and search on independently opened records
and guides. Pages without the shared layout use `/assets/tool-finder.js` alone,
which adds no visit counter. After editing a template, run
`python3 scripts/build.py` and publish through the existing main branch
workflow. Check a nested page on CoolCode after deployment.

## Safety timelines

[Product timelines](https://coolcode.ca/recallradar/timelines/?q=battery#products) align the Health Canada Consumer product safety archive by last update (including archived records), CPSC recalls and warnings by publication date and SaferProducts category counts by report publication month. Select a row to check the underlying notices and categories. A keyword is a comparison aid and cannot identify the same incident across archives. Dashes indicate unavailable periods. Each column has a separate scale.

[Before a vehicle recall](https://coolcode.ca/recallradar/timelines/?make=HONDA&model=CIVIC&year=2016#vehicles) compares monthly U.S. complaints to a selected Canadian or U.S. recall. Makes and model years must match, and model punctuation and spacing are ignored. Canadian data come from the existing Transport Canada vehicle archive. U.S. data come from the [NHTSA bulk files](https://www.nhtsa.gov/nhtsa-datasets-and-apis).

- [Complaints](https://static.nhtsa.gov/odi/ffdd/cmpl/FLAT_CMPL.zip) and [layout](https://static.nhtsa.gov/odi/ffdd/cmpl/CMPL.txt) supply vehicle reports with a valid LDATE (date received) from January 2010, for model years 2011 onward. The incident view uses FAILDATE when valid and no later than receipt. The all-component series deduplicates ODI numbers per make/model/year. Component counts also deduplicate within the first level of COMPDESC. A report may appear in several components.
- [Vehicle campaigns](https://static.nhtsa.gov/odi/ffdd/rcl/FLAT_RCL_POST_2010.zip) and [layout](https://static.nhtsa.gov/odi/ffdd/rcl/RCL.txt) supply U.S. campaigns, dated by receipt of the manufacturer's recall report. The month containing the selected recall remains separate from earlier and later months. U.S. counts cannot establish recall causation, confirmed defects, comparable risk or Canadian incidence.
- The daily Pages job invokes the keyless Python 3.11+ collector in scripts/vehicle_complaints.py once per UTC month, retrying failed imports. The ZIPs and temporary SQLite database are discarded. Only aggregate complaint series and campaign metadata under web/us/data/nhtsa are committed. The build expands the make shards for same-origin JSON reads. Public index and shard GET requests do not carry the vehicle search. Share links preserve filters.

## Comparing archived notices

Paste a portal reference such as `RA-81810` to match its numeric notice ID exactly. A bare number keeps its usual product and model search. Each notice ID counts once at its last update. Programs can revise an existing ID, and separate IDs can describe related products. Optional links on individual pages are absent from the downloads. Similar titles or shared dates do not establish a replacement. The [two cheese notices](https://coolcode.ca/recallradar/changes/#related-notices) illustrate the distinction using the official pages. Recorded edits show only fields we observed changing between snapshots.

Health Canada clarified on December 18, 2026 that the [federal export](https://open.canada.ca/data/en/dataset/d38de914-c94c-429b-8ab1-8776c31643e3) sets Archived to 1 when a notice is archived. Timing depends on the program, the last update and individual overrides. There is no per-record revision feed. The search explanation links to the export, and the existing watch comparison remains limited to observed snapshots.

## Notice Garage

[Open Notice Garage](https://coolcode.ca/recallradar/noticegarage/) · [Implementation and data sources](merged/noticegarage/README.md)

This repository now builds and publishes both views. Edit the feature in `merged/noticegarage/web`.
Keep the original `noticegarage` measurement ID and saved preferences. The parent build
includes the feature under `/recallradar/noticegarage/`. Run the parent tests and build above
and check the feature by running the following commands from this repository.

```sh
cd merged/noticegarage
node --test tests/*.test.mjs
python3 -m unittest discover -s tests
python3 scripts/build.py
```

The Pages workflow publishes both from main. The previous top-level route is retained
for bookmarks. The nested build uses the legacy manifest internally so existing saved
settings and tests remain compatible.
