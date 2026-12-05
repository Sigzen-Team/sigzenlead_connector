# Copyright (c) 2026, support@sigzen.com and contributors
"""Customers read "Subscription", never "Business" or "Subscriber", for their SigzenLEAD account.

Central renamed its DocType Business -> SigzenLEAD Subscription (the unreleased "Subscriber" step
in between never reached a customer). New subscriptions get SUB-xxxxx IDs, older ones keep
ORG-xxxxx. Only the WORDING changed here: the fieldname ``business_id``, the wire key
and the error code ``BUSINESS_MISMATCH`` stay, because central and installed sites read them.

These tests pin both halves: the new labels and messages, and that both ID shapes still work.
Nothing here commits.
"""

import hashlib
import os
import re
from unittest.mock import patch

import frappe

from sigzenlead_connector.api.v1 import legacy_sync, sync
from sigzenlead_connector.legacy.definitions import lead_legacy_fields, source_legacy_fields
from sigzenlead_connector.sigzenlead_connector.doctype.connector_settings import connector_settings
from sigzenlead_connector.tenancy import SETTINGS
from sigzenlead_connector.tests.test_release_hardening import SettingsTestCase
from sigzenlead_connector.tests.test_sync_api import _configure

NEW_STYLE_ID = "SUB-00190"
OLD_STYLE_ID = "ORG-00103"
STARTING_HASH = hashlib.sha256(b"starting-token").hexdigest()

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETTINGS_JS = os.path.join(
	APP_DIR, "sigzenlead_connector", "doctype", "connector_settings", "connector_settings.js"
)


def _label(doctype, fieldname):
	frappe.clear_cache(doctype=doctype)
	return frappe.get_meta(doctype).get_field(fieldname).label


class TestSubscriptionLabels(SettingsTestCase):
	def test_doctype_labels_say_subscription_and_fieldnames_are_unchanged(self):
		expected = {
			("Connector Settings", "business_id"): "Subscription ID",
			("Connector Settings", "reject_business_mismatch"): "Reject Subscription Mismatch",
			("Connector Lead Link", "business_id"): "Subscription ID",
			("Connector Source Link", "business_id"): "Subscription ID",
		}
		for (doctype, fieldname), label in expected.items():
			with self.subTest(doctype=doctype, fieldname=fieldname):
				self.assertEqual(_label(doctype, fieldname), label)

	def test_settings_help_mentions_both_id_shapes(self):
		meta = frappe.get_meta(SETTINGS)
		description = meta.get_field("business_id").description
		self.assertIn("SUB-00001", description)
		self.assertIn("ORG-00001", description)
		self.assertNotIn("Business ID", meta.get_field("central_site").description)

	def test_legacy_custom_field_label_says_subscription(self):
		for fields in (lead_legacy_fields("utm_source"), source_legacy_fields(True)):
			field = next(f for f in fields if f["fieldname"] == "custom_business_id")
			self.assertEqual(field["label"], "Subscription ID")

	def test_settings_form_script_has_no_business_id_wording(self):
		with open(SETTINGS_JS) as f:
			source = f.read()
		translated = re.findall(r'__\(\s*"([^"]*)"', source)
		self.assertTrue(translated)
		for text in translated:
			self.assertNotIn("Business", text)
			self.assertNotIn("Subscriber", text)
		self.assertIn("Subscription ID Required", source)


class TestBothIdShapesAreAccepted(SettingsTestCase):
	def issue(self, **kwargs):
		saved = frappe.local.response.pop("http_status_code", None)
		try:
			with patch.object(frappe.db, "commit"):
				return frappe.call(legacy_sync.issue_connector_token, **kwargs)
		finally:
			frappe.local.response.pop("http_status_code", None)
			if saved is not None:
				frappe.local.response["http_status_code"] = saved

	def test_id_pattern_accepts_sub_and_org(self):
		for value in (NEW_STYLE_ID, OLD_STYLE_ID):
			with self.subTest(value=value):
				self.assertTrue(legacy_sync.BUSINESS_ID_PATTERN.match(value))

	def test_onboarding_fills_in_either_id(self):
		for value in (NEW_STYLE_ID, OLD_STYLE_ID):
			with self.subTest(value=value):
				_configure(business_id="", token_hash=STARTING_HASH)
				result = self.issue(business_id=value)
				self.assertTrue(result.get("token"), result)
				self.assertEqual(result["business_id"], value)
				self.assertEqual(frappe.db.get_single_value(SETTINGS, "business_id", cache=False), value)

	def test_push_door_check_passes_for_either_id(self):
		for value in (NEW_STYLE_ID, OLD_STYLE_ID):
			with self.subTest(value=value):
				sync._check_business(frappe._dict(business_id=value), value)

	def test_mismatch_keeps_its_code_and_says_subscription(self):
		with self.assertRaises(sync.ConnectorError) as caught:
			sync._check_business(frappe._dict(business_id=OLD_STYLE_ID), NEW_STYLE_ID)
		self.assertEqual(caught.exception.code, "BUSINESS_MISMATCH")
		self.assertEqual(caught.exception.field, "business_id")
		self.assertIn("subscription", caught.exception.message)
		self.assertNotIn("subscriber", caught.exception.message)
		self.assertNotIn("business", caught.exception.message)

		_configure(business_id=OLD_STYLE_ID, token_hash=STARTING_HASH)
		result = self.issue(business_id=NEW_STYLE_ID)
		self.assertEqual(result["error"]["code"], "BUSINESS_MISMATCH")
		# Same opening words as central's own refusal (connector/utils._token_refusal_message).
		self.assertIn(
			"This ERPNext is already linked to another SigzenLEAD subscription", result["error"]["message"]
		)
		self.assertNotIn("subscriber", result["error"]["message"])
		self.assertNotIn("business", result["error"]["message"])

	def test_generate_token_without_an_id_explains_both_shapes(self):
		_configure(business_id="", token_hash="")
		with patch.object(frappe.db, "commit"):
			with self.assertRaises(frappe.ValidationError) as caught:
				connector_settings.generate_connector_token()
		message = str(caught.exception)
		self.assertIn("Set the Subscription ID first", message)
		self.assertIn("SUB-00001", message)
		self.assertIn("ORG-00001", message)


class TestNoSubscriberWordingLeft(SettingsTestCase):
	def test_doctype_json_labels_and_descriptions(self):
		for name in ("connector_settings", "connector_lead_link", "connector_source_link"):
			with self.subTest(doctype=name):
				meta = frappe.get_meta(name.replace("_", " ").title())
				for field in meta.fields:
					for text in (field.label or "", field.description or ""):
						self.assertNotIn("subscriber", text.lower(), (field.fieldname, text))
