# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import add_days, cint, getdate, nowdate

from fleet_track.utils.calculations import expiry_status
from fleet_track.utils.settings import setting_int


def execute(filters=None):
	filters = frappe._dict(filters or {})
	rows = get_data(filters)
	return get_columns(), rows, None, get_chart(rows), get_summary(rows)


def get_columns():
	return [
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 110},
		{"fieldname": "days_left", "label": _("Days Left"), "fieldtype": "Int", "width": 85},
		{"fieldname": "expiry_date", "label": _("Expiry Date"), "fieldtype": "Date", "width": 105},
		{"fieldname": "category", "label": _("Category"), "fieldtype": "Data", "width": 110},
		{"fieldname": "document_type", "label": _("Document"), "fieldtype": "Data", "width": 150},
		{"fieldname": "document_number", "label": _("Number"), "fieldtype": "Data", "width": 140},
		{
			"fieldname": "subject_doctype",
			"label": _("For"),
			"fieldtype": "Link",
			"options": "DocType",
			"hidden": 1,
		},
		{
			"fieldname": "subject",
			"label": _("Vehicle / Driver"),
			"fieldtype": "Dynamic Link",
			"options": "subject_doctype",
			"width": 130,
		},
		{"fieldname": "subject_name", "label": _("Name"), "fieldtype": "Data", "width": 150},
		{
			"fieldname": "reference_doctype",
			"label": _("Record Type"),
			"fieldtype": "Link",
			"options": "DocType",
			"hidden": 1,
		},
		{
			"fieldname": "reference",
			"label": _("Record"),
			"fieldtype": "Dynamic Link",
			"options": "reference_doctype",
			"width": 120,
		},
	]


def get_data(filters):
	today = getdate(nowdate())
	horizon = add_days(today, cint(filters.within_days or 60))
	alert_days = setting_int("expiry_alert_days", 30)
	rows = []

	if filters.category in (None, "", "Vehicle Documents"):
		doc_filters = {"status": ("!=", "Renewed"), "expiry_date": ("<=", horizon)}
		if filters.vehicle:
			doc_filters["vehicle"] = filters.vehicle
		for d in frappe.get_all(
			"Vehicle Document",
			filters=doc_filters,
			fields=["name", "vehicle", "document_type", "document_number", "expiry_date"],
		):
			status, days_left = expiry_status(d.expiry_date, today, alert_days)
			rows.append(
				frappe._dict(
					status=status,
					days_left=days_left,
					expiry_date=d.expiry_date,
					category=_("Vehicle"),
					document_type=_(d.document_type),
					document_number=d.document_number,
					subject_doctype="Fleet Vehicle",
					subject=d.vehicle,
					subject_name=frappe.db.get_value("Fleet Vehicle", d.vehicle, "vehicle_name"),
					reference_doctype="Vehicle Document",
					reference=d.name,
				)
			)
		if not filters.vehicle:
			rows.extend(_missing_documents(today))

	if filters.category in (None, "", "Driver Licences") and not filters.vehicle:
		for d in frappe.get_all(
			"Fleet Driver",
			filters={"status": ("!=", "Inactive"), "license_expiry": ("<=", horizon)},
			fields=["name", "full_name", "license_number", "license_expiry"],
		):
			status, days_left = expiry_status(d.license_expiry, today, alert_days)
			rows.append(
				frappe._dict(
					status=status,
					days_left=days_left,
					expiry_date=d.license_expiry,
					category=_("Driver"),
					document_type=_("Driving Licence"),
					document_number=d.license_number,
					subject_doctype="Fleet Driver",
					subject=d.name,
					subject_name=d.full_name,
					reference_doctype="Fleet Driver",
					reference=d.name,
				)
			)
	rows.sort(key=lambda r: r.days_left if r.days_left is not None else -(10**6))
	return rows


def _missing_documents(today):
	"""Mandatory document types a vehicle has no record of at all."""
	rows = []
	mandatory = frappe.get_all("Vehicle Document Type", filters={"is_mandatory": 1}, pluck="name")
	if not mandatory:
		return rows
	have = {
		(d.vehicle, d.document_type)
		for d in frappe.get_all("Vehicle Document", fields=["vehicle", "document_type"], distinct=True)
	}
	for v in frappe.get_all(
		"Fleet Vehicle", filters={"status": ("!=", "Retired")}, fields=["name", "vehicle_name"]
	):
		for doc_type in mandatory:
			if (v.name, doc_type) not in have:
				rows.append(
					frappe._dict(
						status=_("Missing"),
						days_left=None,
						expiry_date=None,
						category=_("Vehicle"),
						document_type=_(doc_type),
						document_number="",
						subject_doctype="Fleet Vehicle",
						subject=v.name,
						subject_name=v.vehicle_name,
						reference_doctype=None,
						reference=None,
					)
				)
	return rows


def get_chart(rows):
	buckets = {_("Missing"): 0, _("Expired"): 0, _("Expiring Soon"): 0, _("Valid"): 0}
	for row in rows:
		buckets[_(row.status)] = buckets.get(_(row.status), 0) + 1
	labels = [k for k, v in buckets.items() if v]
	if not labels:
		return None
	return {
		"data": {"labels": labels, "datasets": [{"values": [buckets[k] for k in labels]}]},
		"type": "donut",
		"colors": ["#7c3aed", "#dc2626", "#ea580c", "#16a34a"][: len(labels)],
	}


def get_summary(rows):
	count = lambda status: sum(1 for r in rows if r.status == status)  # noqa: E731
	return [
		{"label": _("Expired"), "value": count("Expired"), "datatype": "Int", "indicator": "Red"},
		{
			"label": _("Expiring Soon"),
			"value": count("Expiring Soon"),
			"datatype": "Int",
			"indicator": "Orange",
		},
		{"label": _("Missing"), "value": count(_("Missing")), "datatype": "Int", "indicator": "Purple"},
	]
