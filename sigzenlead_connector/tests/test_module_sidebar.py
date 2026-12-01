# Copyright (c) 2026, support@sigzen.com and contributors
"""The app ships its curated sidebar as a `Sidebar` file (Frappe 16.60+).

Run: bench --site clienttest run-tests --module sigzenlead_connector.tests.test_module_sidebar

Frappe 16.60 retired the Workspace Sidebar store. A module's sidebar is now a `Sidebar` document
an app ships under `<app>/<module>/sidebar/`; without one the desk computes a list from whatever
the module holds (alphabetical doctypes, the archive doctype included). The sidebar is named
after the app's label so the app tile, which finds its shell by the tile's label, resolves it.
"""

import json
import os

import frappe
from frappe.tests import IntegrationTestCase

from sigzenlead_connector import brand_rename, install

SHIPPED = os.path.join("sidebar", "sigzenlead___connector", "sigzenlead___connector.json")


def _shipped():
	path = os.path.join(frappe.get_module_path(brand_rename.MODULE), SHIPPED)
	with open(path) as handle:  # nosemgrep -- an installed app's own file
		return json.load(handle)


class TestShippedModuleSidebar(IntegrationTestCase):
	def setUp(self):
		if not brand_rename.has_module_sidebars():
			self.skipTest("Frappe before 16.60 has no Sidebar doctype")

	def test_the_file_is_what_the_module_ships(self):
		declared = _shipped()
		self.assertEqual(declared["doctype"], "Sidebar")
		self.assertEqual((declared["name"], declared["title"]), (install.SIDEBAR,) * 2)
		self.assertEqual(declared["module"], brand_rename.MODULE)
		self.assertEqual(declared["app"], install.APP)
		self.assertEqual(declared["standard"], 1)

	def test_it_is_on_the_site_as_a_standard_sidebar(self):
		row = frappe.db.get_value(
			"Sidebar", install.SIDEBAR, ["module", "app", "standard"], as_dict=True
		)
		self.assertTrue(row, "migrate did not import the shipped sidebar")
		self.assertEqual((row.module, row.app, row.standard), (brand_rename.MODULE, install.APP, 1))
		# one shell for the module: a second Sidebar for it would put two tiles on the rail
		self.assertEqual(frappe.db.count("Sidebar", {"module": brand_rename.MODULE}), 1)

	def test_entries_are_the_curated_set_in_order(self):
		items = frappe.get_all(
			"Sidebar Item",
			filters={"parent": install.SIDEBAR},
			fields=["label", "type", "link_type", "link_to"],
			order_by="idx asc",
		)
		# The workspace first: the app tile lands on the first entry.
		self.assertEqual(
			(items[0].link_type, items[0].link_to), ("Workspace", install.WORKSPACE), items[0]
		)
		linked = [(item.link_type, item.link_to) for item in items]
		for doctype in ("Connector Settings", "Connector Lead Link", "Connector Source Link", "Connector Log"):
			self.assertIn(("DocType", doctype), linked)
		# the archive of retired fields is not day-to-day navigation
		self.assertNotIn(("DocType", "Connector Legacy Field Archive"), linked)
		for link_type, link_to in linked:
			self.assertTrue(frappe.db.exists(link_type, link_to), f"{link_type} {link_to} does not exist")

	def test_the_desk_resolves_it_for_a_system_manager(self):
		from frappe.desk.doctype.sidebar.sidebar import get_sidebar_bases

		bases = get_sidebar_bases([brand_rename.MODULE])
		self.assertIn(install.SIDEBAR, bases)
		self.assertEqual(bases[install.SIDEBAR].computed, 0)
		self.assertNotIn(brand_rename.MODULE, bases, "the module also has a computed shell")
