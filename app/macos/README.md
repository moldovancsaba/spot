# {spot} Native macOS App

The operator app of the current system (version 0.6.10 of the app bundle, 2026-12-14; 0.6.0 was 2026-12-01). It is the original
`{spot}` app refactored onto the checker: same pages, layout, metric cards with trend lines, Live Run bar,
menu shortcuts and appearance setting. The notes for 0.5.2 are in
[`../../docs/retired-0.5.2/APP_README.md`](../../docs/retired-0.5.2/APP_README.md).

## What it does and does not do

It shows the whole job and every checked row, and sends commands: pause, resume, add a sheet, plan a round,
start or restart the service, health check. It never loads the model or judges a post, and **closing or
quitting it does not stop the 24/7 worker.** It holds no copy of the checker: it runs
`.venv/bin/spot-checker -m checker ...` in the checkout named in its `Info.plist` (`SpotRepoPath`), written
at build time. Moving the checkout means rebuilding the app.

## Sources

| File | Role |
|---|---|
| `Sources/SpotApp.swift` | app, window, menu and shortcuts, appearance |
| `Sources/SpotCoreService.swift` | the only link to the checker; reading every 5 s; commands; view state |
| `Sources/SpotModels.swift`, `SpotReportModels.swift` | the JSON the checker returns |
| `Sources/SpotFormat.swift` | shared words, colours, chips and the segment map |
| `Sources/SpotViews/` | Dashboard, Live Run strip, sparkline, Control, Intake, Review, Operations, Reports, Settings |

`SpotCaseDecisionControls.swift` (saving human decisions) was removed: {spot} is fully humanless.

## Build and install

```bash
bash build-bundle.sh
```

```bash
bash install-bundle.sh
```

`install-bundle.sh` closes the app window, moves the app it replaces to `runs/_archive/` under a name ending
`.app-disabled`, and installs `/Applications/spot.app`. The built copy in `dist/` has the same bundle
identifier; do not open it beside the installed one.

Builds with Apple's Command Line Tools. SwiftUI's `@State` macro needs full Xcode, so view state lives in
`SpotCoreService`.

## Checks

`swift build`, `bash -n build-bundle.sh`, `bash -n install-bundle.sh`, `plutil -lint Info.plist`. The data
the screens use is tested in `checker/tests/`. The screens themselves have no automated tests; they were
checked by hand on 2026-12-01 (`../../docs/EVIDENCE_2026-12-01.md` §11).

`native_acceptance_smoke.py` belongs to the retired pipeline's backend and does not apply to this app.

Distribution: no declared open-source license; a source-checkout maintainer workflow, not a public installer.
