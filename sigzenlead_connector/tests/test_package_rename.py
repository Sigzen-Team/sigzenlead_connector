# Copyright (c) 2026, support@sigzen.com and contributors
# For license information, please see license.txt
"""The package was `vc_connector` until its first release, `sigzen_ai_scan_crm_connector` in
release 1.0.0 and `ai_snaplead_connector` in 1.1.x. It is `sigzenlead_connector` now, and the
repository holds no other app.

Run: bench --site <test-site> run-tests --module sigzenlead_connector.tests.test_package_rename

Two promises are pinned here.

1. Frappe Cloud and `bench get-app` see exactly one app, `sigzenlead_connector`. Frappe Cloud
   names an app after the first top-level folder with hooks.py and patches.txt; bench after
   pyproject's [project].name. The old-name stand-in packages were removed so nothing else
   can be picked.

2. A site that installed an old package is moved across by `bench install-app
   sigzenlead_connector` (this app's before_install) without re-running patches. One of those
   patches rewrites the client's existing Leads; running it twice because its name in the
   Patch Log changed is exactly the accident the rename exists to prevent.

The full round trip (install, turn the site back into an old-name install, install-app,
migrate) renames a real site, so it is not run here; it is recorded in docs/CLEANUP_LEGACY.md.
"""

import os
from unittest import mock

import frappe
from frappe.tests import IntegrationTestCase

import sigzenlead_connector
from sigzenlead_connector.brand_rename import has_app_desktop
from sigzenlead_connector.upgrade import from_old_package as upgrade

#: Every earlier package name. None of them ships in this repository any more.
OLD_NAMES = ("ai_snaplead_connector", "sigzen_ai_scan_crm_connector", "vc_connector")
OLD = OLD_NAMES[0]
NEW = "sigzenlead_connector"


class TestOnlyTheNewNameRemains(IntegrationTestCase):
	def test_no_api_path_answers_under_an_old_package(self):
		"""The aliases under the old package names were removed with the stand-ins."""
		aliases = frappe.get_hooks("override_whitelisted_methods") or {}
		for path in aliases:
			with self.subTest(path=path):
				self.assertFalse(path.startswith(tuple(f"{old}." for old in OLD_NAMES)))

	def test_the_app_is_installed_under_its_new_name(self):
		apps = frappe.get_installed_apps()
		self.assertIn(NEW, apps)
		for old in OLD_NAMES:
			self.assertNotIn(old, apps)
		self.assertEqual(frappe.get_hooks("app_name", app_name=NEW), [NEW])


class TestUpgradeFromTheOldPackage(IntegrationTestCase):
	def test_the_installed_apps_list_is_rewritten_in_place(self):
		self.assertEqual(
			upgrade.renamed_app_list(["frappe", "erpnext", OLD, "other"]), ["frappe", "erpnext", NEW, "other"]
		)
		# Already carrying both: the new name must not end up listed twice.
		self.assertEqual(upgrade.renamed_app_list(["frappe", NEW, OLD]), ["frappe", NEW])
		self.assertEqual(upgrade.renamed_app_list(["frappe", "erpnext"]), ["frappe", "erpnext"])
		self.assertEqual(
			upgrade.renamed_app_list(["frappe", "vc_connector"], old="vc_connector"), ["frappe", NEW]
		)

	def test_only_this_apps_patches_are_renamed(self):
		self.assertEqual(
			upgrade.renamed_patch(f"{OLD}.patches.v1_0.migrate_legacy_lead_fields"),
			f"{NEW}.patches.v1_0.migrate_legacy_lead_fields",
		)
		self.assertIsNone(upgrade.renamed_patch("erpnext.patches.v16_0.something"))
		self.assertIsNone(upgrade.renamed_patch(f"{OLD}_other_app.patches.x"))
		self.assertIsNone(upgrade.renamed_patch(None))

	def test_a_patch_that_already_ran_is_not_left_to_run_again(self):
		"""Exercised with throwaway app names so the site's real Patch Log is not touched."""
		old_app, new_app = "zz_old_pkg", "zz_new_pkg"
		for patch in (f"{old_app}.patches.one", f"{old_app}.patches.two", f"{new_app}.patches.two"):
			frappe.get_doc({"doctype": "Patch Log", "patch": patch}).insert(ignore_permissions=True)

		self.assertEqual(upgrade.rename_patch_log(old_app, new_app, dry_run=True), 2)
		self.assertEqual(frappe.db.count("Patch Log", {"patch": ("like", f"{old_app}.%")}), 2)

		self.assertEqual(upgrade.rename_patch_log(old_app, new_app), 2)
		self.assertEqual(frappe.db.count("Patch Log", {"patch": ("like", f"{old_app}.%")}), 0)
		self.assertEqual(frappe.db.count("Patch Log", {"patch": f"{new_app}.patches.one"}), 1)
		# The one that existed under both names is kept once, not twice.
		self.assertEqual(frappe.db.count("Patch Log", {"patch": f"{new_app}.patches.two"}), 1)

		self.assertEqual(upgrade.rename_patch_log(old_app, new_app), 0, "a second run must find nothing")

	def test_this_site_carries_no_trace_of_the_old_package(self):
		for old in OLD_NAMES:
			with self.subTest(old=old):
				self.assertEqual(frappe.db.count("Module Def", {"app_name": old}), 0)
				self.assertEqual(frappe.db.count("Patch Log", {"patch": ("like", f"{old}.%")}), 0)
				# Desktop Icon.app / logo_url and Workspace.app are Frappe 16 columns.
				if frappe.get_meta("Desktop Icon").has_field("app"):
					self.assertEqual(frappe.db.count("Desktop Icon", {"app": old}), 0)
				if frappe.get_meta("Workspace").has_field("app"):
					self.assertEqual(frappe.db.count("Workspace", {"app": old}), 0)
				if frappe.get_meta("Desktop Icon").has_field("logo_url"):
					self.assertEqual(
						frappe.db.count("Desktop Icon", {"logo_url": ("like", f"/assets/{old}/%")}), 0
					)

	def test_app_columns_and_asset_urls_are_rewritten(self):
		"""Throwaway names again; rolled back by IntegrationTestCase."""
		if not has_app_desktop():
			self.skipTest("Frappe 16 desk only: Frappe 15 has no app tiles or Workspace Sidebar")
		old_app, new_app = "zz_old_pkg", "zz_new_pkg"
		frappe.get_doc(
			{
				"doctype": "Desktop Icon",
				"label": "zz rename probe",
				"icon_type": "Link",
				"link_type": "External",
				"link": "/desk",
				"app": old_app,
				"logo_url": f"/assets/{old_app}/images/x.svg",
			}
		).db_insert()
		self.assertGreaterEqual(upgrade.rename_app_columns(old_app, new_app), 1)
		self.assertGreaterEqual(upgrade.rewrite_asset_urls(old_app, new_app), 1)
		row = frappe.db.get_value(
			"Desktop Icon", {"label": "zz rename probe"}, ["app", "logo_url"], as_dict=True
		)
		self.assertEqual(row.app, new_app)
		self.assertEqual(row.logo_url, f"/assets/{new_app}/images/x.svg")
		self.assertEqual(upgrade.rename_app_columns(old_app, new_app), 0, "a second run must find nothing")
		self.assertEqual(upgrade.rewrite_asset_urls(old_app, new_app), 0)


class TestTheRepositoryHoldsOneApp(IntegrationTestCase):
	"""What Frappe Cloud and `bench get-app` read to name the app."""

	def _root(self):
		return os.path.dirname(os.path.dirname(sigzenlead_connector.__file__))

	def test_frappe_cloud_detects_the_real_package(self):
		"""Frappe Cloud (press api/github.py _get_app_name_and_title_from_hooks) names the app after
		the FIRST top-level folder, in repository tree order (alphabetical), that holds both
		hooks.py and patches.txt. When the old-name stand-ins carried a patches.txt that was
		`ai_snaplead_connector`, and the Marketplace built the empty stand-in."""
		root = self._root()
		apps = sorted(
			name
			for name in os.listdir(root)
			if os.path.isfile(os.path.join(root, name, "hooks.py"))
			and os.path.isfile(os.path.join(root, name, "patches.txt"))
		)
		self.assertEqual(apps, [NEW])

	def test_no_other_top_level_package_has_hooks(self):
		root = self._root()
		with_hooks = sorted(
			name for name in os.listdir(root) if os.path.isfile(os.path.join(root, name, "hooks.py"))
		)
		self.assertEqual(with_hooks, [NEW])
		for old in OLD_NAMES:
			self.assertFalse(os.path.exists(os.path.join(root, old)), f"{old}/ is back in the repository")

	def test_bench_get_app_reads_the_new_name(self):
		"""bench (utils/app.py get_app_name) takes pyproject.toml [project].name."""
		try:
			import tomllib
		except ImportError:  # Python 3.10 (Frappe 15)
			self.skipTest("tomllib needs Python 3.11")
		path = os.path.join(self._root(), "pyproject.toml")
		if not os.path.exists(path):
			self.skipTest("pyproject.toml is not next to the package (installed as a wheel)")
		with open(path, "rb") as handle:  # nosemgrep - this repository's own pyproject.toml
			project = tomllib.load(handle)["project"]
		self.assertEqual(project["name"], NEW)
		self.assertEqual(frappe.get_hooks("app_name", app_name=NEW), [NEW])

	def test_the_real_app_renames_instead_of_installing_twice(self):
		self.assertEqual(
			frappe.get_hooks("before_install", app_name=NEW),
			[f"{NEW}.install.before_install"],
		)


class TestUpgradeEntryPoints(IntegrationTestCase):
	def test_a_site_on_the_new_name_is_left_alone(self):
		self.assertFalse(upgrade.site_lists_old_app())
		with mock.patch.object(upgrade, "rename_site") as rename:
			self.assertIsNone(upgrade.before_install())
		rename.assert_not_called()

	def test_install_app_on_an_old_name_site_renames_and_stops(self):
		"""install_app treats False from before_install as "do not install": the rename replaces
		the install, and the migrate that follows runs the pending patches."""
		with (
			mock.patch.object(upgrade, "site_lists_old_app", return_value=True),
			mock.patch.object(upgrade, "rename_site_from_every_old_name", return_value={}) as rename,
			mock.patch.object(upgrade, "forget_cached_app_list"),
			mock.patch.object(frappe.db, "commit"),
		):
			self.assertIs(upgrade.before_install(), False)
		rename.assert_called_once_with()

	def test_the_old_name_is_found_in_the_table(self):
		row = frappe.db.sql(
			"select name, defvalue from `tabDefaultValue` where defkey = 'installed_apps'", as_dict=True
		)[0]
		for old in OLD_NAMES:
			with self.subTest(old=old):
				frappe.db.sql(
					"update `tabDefaultValue` set defvalue = %s where name = %s",
					(row.defvalue.replace(f'"{NEW}"', f'"{old}"'), row.name),
				)
				self.assertTrue(upgrade.site_lists_old_app())
				self.assertTrue(upgrade.site_lists_old_app(old))
				other = next(name for name in OLD_NAMES if name != old)
				self.assertFalse(upgrade.site_lists_old_app(other))
		# rolled back by IntegrationTestCase


class TestTheVcPrefixIsGone(IntegrationTestCase):
	"""The app's DocTypes and role were "VC ..."; migrate renames an existing site's copies."""

	def test_every_renamed_doctype_exists_under_its_new_name_only(self):
		from sigzenlead_connector import brand_rename

		for old, new in brand_rename.LEGACY_DOCTYPES.items():
			with self.subTest(doctype=new):
				self.assertTrue(frappe.db.exists("DocType", new))
				self.assertFalse(frappe.db.exists("DocType", old))
		for old, new in brand_rename.LEGACY_ROLES.items():
			self.assertTrue(frappe.db.exists("Role", new))
			self.assertFalse(frappe.db.exists("Role", old))

	def test_renaming_a_doctype_that_is_already_gone_does_nothing(self):
		from sigzenlead_connector import brand_rename

		brand_rename.rename_doctype("VC Connector Settings", "Connector Settings")
		brand_rename.rename_role("VC Connector Integration", "Connector Integration")
		self.assertTrue(frappe.db.exists("DocType", "Connector Settings"))


class TestInstallSeesItsOwnDocTypes(IntegrationTestCase):
	"""install-app syncs only the modules in the cached app -> modules map. A map cached before
	the app reached the bench made the install skip every DocType of this app and then fail on
	"Lead: Options must be a valid DocType for field Email IDs"."""

	def test_before_install_rebuilds_a_stale_module_map(self):
		from sigzenlead_connector import install

		stale = {app: mods for app, mods in frappe.local.app_modules.items() if app != NEW}
		frappe.local.app_modules = stale
		frappe.cache.set_value("app_modules", stale)

		self.assertIsNone(install.before_install())

		self.assertIn(NEW, frappe.local.app_modules)
		self.assertTrue(frappe.local.app_modules[NEW])
		self.assertIn(NEW, frappe.cache.get_value("app_modules"))
