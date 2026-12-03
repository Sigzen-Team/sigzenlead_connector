# Legacy app names: audit and cleanup (2026-12-01)

Branch `chore/remove-legacy-app-names`, cut from `develop` at `60c0309`.

**Goal (owner, 2026-12-01):** the repository presents ONLY `sigzenlead_connector`. The earlier
package names `ai_snaplead_connector` ("AI SnapLead - Connector", 1.1.x),
`sigzen_ai_scan_crm_connector` ("Sigzen - AI Scan CRM Connector", 1.0.0) and `vc_connector`
("VC Connector", development builds) go, together with everything that only served them.
Frappe Cloud / the Marketplace had picked up `ai_snaplead_connector` as the app's permanent name.

## How the app name is decided

| Tool | Rule | Source |
| --- | --- | --- |
| **Frappe Cloud / Marketplace** (adding an app from a repository) | The repository root must contain `pyproject.toml`. Then it walks the top-level entries **in repository tree order** (git trees are sorted by name, so alphabetical) and takes the **first folder that has both `hooks.py` and `patches.txt`**; that folder's name is the app name, and `app_title = "..."` read from its `hooks.py` by regex is the title. If that first folder's hooks.py has no `app_title`, it stops with "Not a valid Frappe App!" instead of trying the next one. `frappe_version` comes from `pyproject.toml` `[tool.bench.frappe-dependencies]`. | `press/api/github.py`: `get_app_info()` and `_get_app_name_and_title_from_hooks()` - <https://github.com/frappe/press/blob/master/press/api/github.py> |
| **`bench get-app`** | After cloning, the app name is `[project].name` in `pyproject.toml`, else `[metadata] name` in `setup.cfg`, else `setup(name=...)` in `setup.py`; the cloned folder is renamed to it. | `bench/utils/app.py` `get_app_name()` - <https://github.com/frappe/bench/blob/develop/bench/utils/app.py> |
| **A site** | Remembers apps by package name (`installed_apps` default, plus `site_config.json` on v16). `bench migrate` imports `<app>.hooks` for every listed app first (`frappe/migrate.py` `pre_schema_updates`), so a listed name that is not importable stops the migrate with `ModuleNotFoundError`. | frappe 16 source |

So, from 2026-11-19 (`f97678e`) the stand-ins already had no `patches.txt`, and Frappe Cloud
would detect `sigzenlead_connector`. But the listing created before that is named
`ai_snaplead_connector`, and Frappe Cloud fixes an app's name when it is added: that listing
cannot be renamed. Add the app again from this repository and retire the old listing (a person
with the Frappe Cloud account has to do this).

After this branch the repository root holds exactly one folder with `hooks.py` (and
`patches.txt`): `sigzenlead_connector/`. `pyproject.toml` `[project].name` and `hooks.py`
`app_name` are `sigzenlead_connector`; `app_publisher` / pyproject author is "Sigzen
Technologies Pvt. Ltd."; `app_title` stays "SigzenLead - Connector" (it is also the desk tile
and sidebar label, which brand_rename.py keys on; changing it is a separate rename).
`tests/test_package_rename.py` pins all of this.

## Audit

| Item | Why it existed (evidence) | Decision |
| --- | --- | --- |
| `vc_connector/` (hooks.py, upgrade.py, modules.txt, `__init__`) | Stand-in for the pre-release package name. Added 2026-10-06: a site listing `vc_connector` needs `vc_connector.hooks` importable for `bench migrate`/`bench build`; its only hook, `before_migrate`, called `from_old_package.upgrade_during_migrate("vc_connector")` (memory note connector-marketplace-release; package docstring). Also fixed a `bench build` TypeError from a leftover `apps/vc_connector/vc_connector/__pycache__` namespace package. | **Removed.** No live site lists it: all local sites were migrated 2026-10-16 and 2026-10-31 (memory notes ai-snaplead-rename, sigzenlead-rename). The rename it triggered is still available through `install-app` (below). |
| `sigzen_ai_scan_crm_connector/` | Same, for release 1.0.0 (2026-09-30 rename). | **Removed**, same reasons. |
| `ai_snaplead_connector/` | Same, for 1.1.x (2026-10-16 rename). Alphabetically first, so with its old empty `patches.txt` Frappe Cloud built it as the app (`f97678e`). | **Removed**, same reasons. This was the Marketplace problem. |
| Their `patches.txt` | Made Frappe Cloud pick a stand-in. | Already removed in `f97678e`. |
| `override_whitelisted_methods` in `hooks.py`: 18 API aliases (`<old>.api.v1.sync.*`, `<old>.api.v1.legacy_sync.*`) + 4 Connector Settings button paths | A central build from before a rename still called the old dotted paths. | **Removed.** The central (`sigzenlead/connector/remote_capabilities.py` `CONNECTOR_PACKAGES`) tries `sigzenlead_connector` first and falls back; live sigzenlead.com runs that code. Only effect: a client upgraded from an old name may see failed (retried) deliveries until the central's cached package answer expires (at most 1 h, `_PROTOCOL_TTL`). The two button paths only served desk pages loaded before an upgrade. |
| `upgrade/from_old_package.upgrade_during_migrate()` | Called only by the stand-ins' `before_migrate`. | **Removed.** |
| `upgrade/from_old_package.py` (rename steps, `before_install`) | Moves a site's records (installed_apps, Installed Application, Module Def, Patch Log, Scheduled Job Type, app columns, `/assets/<old>/` URLs, site_config) to the new name without re-running patches. | **Kept**: it is customer-data migration inside the real app, and it is now THE upgrade path: `bench --site X install-app sigzenlead_connector` renames instead of installing (tested below). Can be deleted once no customer site lists an old name. |
| `brand_rename.py` (LEGACY_MODULES / WORKSPACES / DOCTYPES / ROLES) | `before_migrate` renames old Module Def, workspace, sidebar, tile, "VC *" DocTypes and role on a site's DATA. | **Kept** (data migration, runs on every migrate, no-op on new sites). Docstring updated. |
| `legacy/` + patches `migrate_legacy_lead_fields`, `drop_legacy_lead_fields`, `restore_stock_lead_contact_fields` | Migrates the development build's Lead custom fields; also imported by live code (`api/v1/sync.py`, `overrides/lead.py`, `utils/lead_contacts.py`, `install.py`). | **Kept** (live code depends on it). |
| `install.LEGACY_LOGO_URLS` (old package prefixes) | Repairs a tile logo that still points at an old asset path. | **Kept** (data repair; harmless; the asset rename normally rewrites these first). |
| `utils/renamed_routes.py`, `patches/v1_0/rename_workspace_to_app_title.py` | Redirect old desk routes; rename old workspace rows. | **Kept** (data / bookmarks, not app names). |
| `pyproject.toml` comment about stand-ins | Explained why the stand-ins were not in the wheel. | **Rewritten.** |
| README, MARKETPLACE.md, docs/REFERENCE.md, docs/UPGRADE_FROM_OLD_PACKAGE.md, CHANGELOG | Told people the old API paths answer and that a plain migrate renames. | **Updated**: install-app path documented; Marketplace checklist gains "re-add the Frappe Cloud app". |
| CI (`.gitlab-ci.yml`, `gitlab-ci/`) | `tag.yml` uses `./$CI_PROJECT_NAME/__init__.py`; the GitLab project is `sigzenlead_connector`. | **Unchanged**: nothing lists an old name. |
| Unchanged on purpose | Wire protocol `vc-connector/1`, header `X-VC-Connector-Token`, field names like `vc_uuid`, DocType names, `Connector Integration` role. | Protocol, not app names; changing them breaks the central. |

## What an existing customer on an old name must do

Only a site where `bench --site <site> list-apps` shows `ai_snaplead_connector`,
`sigzen_ai_scan_crm_connector` or `vc_connector`. Full steps: `docs/UPGRADE_FROM_OLD_PACKAGE.md`.

```bash
bench --site <site> backup
bench get-app <repository-url> --branch master
bench --site <site> install-app sigzenlead_connector   # renames, does not install twice
bench --site <site> migrate
bench remove-app ai_snaplead_connector                  # the old folder, if the bench has it
```

Before `install-app`, `bench migrate` stops with `No module named 'ai_snaplead_connector'` and
leaves the connector's records untouched. If `install-app` itself fails with that error, the
bench still lists the old folder in `sites/apps.txt` without a package in it: move the folder to
`archived/apps/`, delete its line from `apps.txt`, run `install-app` again.

A Frappe Cloud site installed as `ai_snaplead_connector` cannot run these commands; Sigzen support
must move it.

## Tests

Scratch benches (never the shared ones): `~/sigzenlead-worktrees/scratch/cl_new` (this branch),
`cl_base` (develop `60c0309`), `cl_v11` (release 1.1.1 `cc57a98` old folder + this branch),
sites in `scratch/cl_sites`, `cl_sites_b`; Frappe 16.60 in `scratch/cl1660_*`. Each launcher
drops the bench's own connector worktree from `sys.path`, so stand-ins elsewhere cannot leak in.

| # | Test | Result |
| --- | --- | --- |
| a | Fresh `new-site --db-type sqlite --install-app erpnext --install-app sigzenlead_connector`, Frappe 16.26.3 / ERPNext 16.27.0, this branch (`clnew`) | Installed. |
| a | Full suite `run-tests --app sigzenlead_connector` on `clnew` | 296 + 15 tests, **0 failures** (62 skipped, as on develop). |
| a | Same suite on develop (`clbase`, fresh develop install) | 299 + 15 tests, 0 failures (62 skipped). The 3 fewer tests on this branch are the deleted stand-in/alias tests (7 removed, 4 added). **No new failures.** |
| b | Site installed from develop (with stand-ins), then `migrate` with this branch (`clupg`) | Migrate OK; installed_apps `[frappe, erpnext, sigzenlead_connector]`, 11 DocTypes in the module, 7 patch-log rows. |
| c | Real **1.1.1** install (`cc57a98`, package `ai_snaplead_connector`, seeded Lead + Connector Settings business id), bench without the old folder; plain `migrate` with this branch (`clv11b`) | **Fails** with `ModuleNotFoundError: No module named 'ai_snaplead_connector'`; site unchanged (still lists the old name, Lead and business id intact). |
| c | Same site: `install-app sigzenlead_connector`, then `migrate` | install-app prints "renamed it to sigzenlead_connector (installed_apps=1, installed_application=1, module_def=1, patch_log=7, app_columns=3, asset_urls=1, site_config=1) instead of installing it again"; migrate OK and runs **no** patch again; Module Def "SigzenLead Connector" -> sigzenlead_connector; Lead and business id kept. |
| c | Full suite on that upgraded 1.1.1 site | 296 + 15 tests, **0 failures**. |
| c | Same 1.1.1 site, bench that still HAS the old 1.1.1 folder (`apps.txt` lists it, `clv11` in `cl_sites_b`): install-app, migrate, then old folder removed from apps.txt, migrate again | All OK; Desktop Icons, Workspace and Module Def all on sigzenlead_connector; data kept. |
| c | Bench whose `apps.txt` lists the old name but whose folder no longer has the package (`cloldb`) | install-app fails with `No module named 'ai_snaplead_connector'` -> documented fix (move folder, delete apps.txt line). |
| c | Same 1.1.1 site with **develop** code, plain migrate (`clv11d`) - the behaviour this branch replaces | Renamed by the stand-in in one migrate. |
| d | Frappe 16.60.2 / ERPNext 16.60.0 (bench1660 env, MariaDB 3360, own sites dir and Redis): fresh install with this branch (`cl1660new`) | Installed. |
| d | 16.60: install with develop (`cl1660upg`), then migrate with this branch | Migrate OK; `list-apps` shows only sigzenlead_connector. |
| d | 16.60: full suite on `cl1660new` (MariaDB) | 296 + 15 tests, **0 failures** (61 skipped). |
| - | `ruff check` / `ruff format --check` (ruff 0.14.10, as pinned) | Same findings as develop (1 import-order note in test_workspace_repair.py, 5 files format drift, all pre-existing); the files this branch touches are clean. |

Not tested:

- A real Frappe Cloud build of this branch (needs the repository on a host Frappe Cloud can
  reach, and the Frappe Cloud account). The detection rule was checked against press's source
  and pinned by `test_frappe_cloud_detects_the_real_package`.
- `bench get-app`, `bench remove-app` and `bench build` with the real `bench` CLI on an old-name
  bench (the scratch benches drive frappe directly, without bench's folder handling).
- The old-name upgrade on Frappe 15, and on 16.60 (old-name path tested on 16.26.3 only; the
  rename code itself is unchanged from develop).
- A site on `sigzen_ai_scan_crm_connector` or `vc_connector` end to end (same code path as
  `ai_snaplead_connector`, covered by the unit tests over all three names).
- Deliveries from the central to a just-upgraded old-name client (the up-to-1-hour package
  cache on the central).
