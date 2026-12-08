# Upgrading a site that installed the app under an older package name

This app's Python package has carried four names:

| Package | When |
| --- | --- |
| `vc_connector` | development builds, before the first release |
| `sigzen_ai_scan_crm_connector` | release 1.0.0, when the product was "Sigzen - AI Scan CRM" |
| `ai_snaplead_connector` | releases 1.1.x, when the product was "AI SnapLead" |
| `sigzenlead_connector` | now: the product is **SigzenLEAD** and the app is **SigzenLead - Connector** |

**If you install the app from the Frappe Marketplace, or install it for the first time, none of
this applies to you.**

It applies only to a bench where `bench --site <site> list-apps` shows `vc_connector`,
`sigzen_ai_scan_crm_connector` or `ai_snaplead_connector`.

The repository no longer ships packages under those names (they made Frappe Cloud pick the wrong
app). A plain `bench migrate` on such a site therefore stops early with
`ModuleNotFoundError: No module named '<old name>'` and leaves the connector's records as they
were. One extra command, `install-app`, moves the site to the new name. It is run once per site.

## Steps

Do this in a maintenance window. Deliveries from SigzenLEAD that arrive while the site is down
are retried by the central site; none are lost.

```bash
# 1. Back up every site that has the connector
bench --site <site> backup

# 2. Get the app under its new name (folder apps/sigzenlead_connector)
bench get-app <repository-url> --branch master

# 3. Rename the existing install. On a site that still lists an old name, install-app does NOT
#    install a second copy: it renames the site's records to sigzenlead_connector and stops.
bench --site <site> install-app sigzenlead_connector

# 4. Migrate. Only the patches that never ran under the old name run now.
bench --site <site> migrate

# 5. Take the old folder off the bench (apps/ai_snaplead_connector,
#    apps/sigzen_ai_scan_crm_connector or apps/vc_connector). No site uses it any more.
bench remove-app ai_snaplead_connector

# 6. Rebuild and restart
bench build --app sigzenlead_connector
bench restart
```

Step 3 prints:

```
<site> already had this app under an old name (ai_snaplead_connector, sigzen_ai_scan_crm_connector,
vc_connector); renamed it to sigzenlead_connector (installed_apps=1, ...) instead of installing it again.
Now run: bench --site <site> migrate
```

## If step 3 fails with "No module named '<old name>'"

The bench still lists the old app (`sites/apps.txt` names it) but its folder no longer holds a
package of that name, usually because the new code was pulled into the old folder
(`git pull` inside `apps/ai_snaplead_connector`). bench lists apps by FOLDER name, so it keeps
loading the old name.

Take the old folder off the bench, then repeat steps 2 to 4:

```bash
mkdir -p archived/apps && mv apps/ai_snaplead_connector archived/apps/   # the old folder
sed -i '/^ai_snaplead_connector$/d' sites/apps.txt                       # its line in apps.txt
```

Nothing on the site changed in the failed attempt.

## Frappe Cloud

Frappe Cloud runs no bench commands of yours and fixes an app's name when the app is added, so a
Frappe Cloud site that lists `ai_snaplead_connector` is moved by Sigzen support: write to
support@sigzen.com.

## What is renamed

Your data is not touched. Only the places that record the app's name change:

| Where | What |
| --- | --- |
| Installed apps list | the old name becomes `sigzenlead_connector` |
| Installed Applications | the row shown in the Desk |
| Module Def | the module is now "SigzenLead Connector", loaded from the new package |
| Patch Log | the app's patches are recorded under the new name, so none of them runs a second time |
| Scheduled Job Type | any job method under the old package |
| Desktop Icon, Workspace, Workspace Sidebar, Sidebar Item Group | the `app` they belong to |
| Workspace, sidebar and desk tile | the tile, sidebar and heading read "SigzenLead - Connector"; the workspace is "SigzenLead Connector" (route `/desk/sigzenlead-connector`; the old routes redirect) |
| `/assets/<old name>/...` URLs | logos, saved desktop layouts, files, print formats, letter heads, web pages, settings |
| User / System Settings default app | if it named the old package |
| `site_config.json` | the `installed_apps` key, if the site has one |

The code is `sigzenlead_connector/upgrade/from_old_package.py` (the package rename, from
`before_install`) and `sigzenlead_connector/brand_rename.py` (module, workspace, tile, DocType
and role names, from `before_migrate`).

## What does not change

- **The pairing.** Subscription ID (labelled Business ID before 2026-12), connector token and the
  integration user's API key stay as they are. Nothing has to be entered again on either side.
- **The wire protocol.** `vc-connector/1`, the `X-VC-Connector-Token` header and the field names.
- **Your records.** Leads, Contacts, Addresses, link rows and the log are untouched. DocType
  names (Connector Settings, Connector Log, ...) and the Connector Integration role stay.

The API now answers only under `sigzenlead_connector.api.v1.*`. The central SigzenLEAD site asks
for that name first and re-checks which name a client answers under at least once an hour, so
deliveries to an upgraded site resume on their own within the hour (failed deliveries are retried).

## Checking the result

```bash
bench --site <site> list-apps          # shows sigzenlead_connector, no old name
```

Then open **Connector Settings** and check **Last Request On** after the next scan.

## If something goes wrong

Restore the backup from step 1. The old release keeps working with the old database.
