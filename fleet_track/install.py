import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

ROLES = {
	# role: desk access
	"Fleet Manager": 1,
	"Dispatcher": 1,
	"Fleet Mechanic": 1,
	"Driver": 0,
}

VEHICLE_TYPES = [
	# name, fuel, target efficiency (distance per fuel unit), payload kg
	("Car", "Petrol", 14, 400),
	("Van", "Diesel", 11, 1200),
	("Light Truck", "Diesel", 8, 3500),
	("Heavy Truck", "Diesel", 3.5, 20000),
	("Motorbike", "Petrol", 40, 50),
	("Bus", "Diesel", 4, 0),
]

SERVICE_TYPES = [
	# name, every distance, every days, description
	("Engine Oil Change", 5000, 180, "Replace engine oil and oil filter. Check for leaks."),
	("Tyre Rotation", 10000, 0, "Rotate tyres, check pressure and tread depth."),
	("Brake Inspection", 20000, 365, "Inspect pads, discs, fluid level and handbrake."),
	("Air Filter Replacement", 15000, 365, "Replace engine air filter."),
	("General Service", 10000, 365, "Full inspection: lights, belts, battery, suspension, fluids."),
	("Coolant Flush", 40000, 730, "Drain and refill coolant."),
]

VEHICLE_DOCUMENT_TYPES = [
	# name, mandatory for dispatch
	("Insurance", 1),
	("Registration", 1),
	("Road Tax", 1),
	("Fitness Certificate", 1),
	("Route Permit", 0),
	("Emission Certificate", 0),
]


def get_custom_fields() -> dict:
	"""Accounting fields added to FleetTrack's own DocTypes when ERPNext is installed."""
	ro = {"read_only": 1, "no_copy": 1}
	return {
		"Fleet Settings": [
			{
				"fieldname": "accounting_section",
				"fieldtype": "Section Break",
				"label": "Accounting (ERPNext)",
				"insert_after": "expense_approval_limit",
				"description": "Used to book maintenance, fuel and trip expenses as Journal Entries.",
			},
			{
				"fieldname": "company",
				"fieldtype": "Link",
				"label": "Company",
				"options": "Company",
				"insert_after": "accounting_section",
			},
			{
				"fieldname": "cost_center",
				"fieldtype": "Link",
				"label": "Cost Center",
				"options": "Cost Center",
				"insert_after": "company",
			},
			{
				"fieldname": "payment_account",
				"fieldtype": "Link",
				"label": "Paid From (Cash / Bank)",
				"options": "Account",
				"insert_after": "cost_center",
				"description": "Credited when an expense is not owed to a supplier, e.g. driver reimbursements.",
			},
			{
				"fieldname": "accounting_column",
				"fieldtype": "Column Break",
				"insert_after": "payment_account",
			},
			{
				"fieldname": "maintenance_expense_account",
				"fieldtype": "Link",
				"label": "Maintenance Expense Account",
				"options": "Account",
				"insert_after": "accounting_column",
			},
			{
				"fieldname": "fuel_expense_account",
				"fieldtype": "Link",
				"label": "Fuel Expense Account",
				"options": "Account",
				"insert_after": "maintenance_expense_account",
			},
			{
				"fieldname": "trip_expense_account",
				"fieldtype": "Link",
				"label": "Trip Expense Account",
				"options": "Account",
				"insert_after": "fuel_expense_account",
			},
		],
		"Service Record": [
			{
				"fieldname": "supplier",
				"fieldtype": "Link",
				"label": "Supplier",
				"options": "Supplier",
				"insert_after": "workshop",
				"description": "If set, the Journal Entry credits this supplier's payable account.",
			},
			{
				"fieldname": "journal_entry",
				"fieldtype": "Link",
				"label": "Journal Entry",
				"options": "Journal Entry",
				"insert_after": "incident",
				**ro,
			},
		],
		"Fuel Log": [
			{
				"fieldname": "journal_entry",
				"fieldtype": "Link",
				"label": "Journal Entry",
				"options": "Journal Entry",
				"insert_after": "receipt",
				**ro,
			},
		],
		"Trip Expense": [
			{
				"fieldname": "journal_entry",
				"fieldtype": "Link",
				"label": "Journal Entry",
				"options": "Journal Entry",
				"insert_after": "approved_by",
				**ro,
			},
		],
		"Fleet Driver": [
			{
				"fieldname": "employee",
				"fieldtype": "Link",
				"label": "Employee",
				"options": "Employee",
				"insert_after": "assigned_vehicle",
			},
		],
	}


def erpnext_installed() -> bool:
	return "erpnext" in frappe.get_installed_apps()


def sync_custom_fields():
	if erpnext_installed():
		create_custom_fields(get_custom_fields(), update=True)


def after_install():
	create_roles()
	create_masters()
	setup_settings()
	sync_custom_fields()
	frappe.db.commit()
	print(_("FleetTrack installed. Open /desk/fleettrack to get started."))


def after_migrate():
	# ERPNext may be installed after FleetTrack, so (re)apply the accounting fields on every migrate.
	sync_custom_fields()


def before_tests():
	frappe.clear_cache()
	after_install()


def before_uninstall():
	for doctype, fields in get_custom_fields().items():
		for field in fields:
			frappe.db.delete("Custom Field", {"dt": doctype, "fieldname": field["fieldname"]})
	frappe.db.delete("Portal Menu Item", {"route": "/driver"})


def create_roles():
	for role, desk_access in ROLES.items():
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": desk_access}).insert(
				ignore_permissions=True
			)


def create_masters():
	for name, fuel, efficiency, payload in VEHICLE_TYPES:
		if not frappe.db.exists("Vehicle Type", name):
			frappe.get_doc(
				{
					"doctype": "Vehicle Type",
					"vehicle_type_name": name,
					"default_fuel_type": fuel,
					"target_efficiency": efficiency,
					"payload_capacity": payload,
				}
			).insert(ignore_permissions=True)

	for name, distance, days, description in SERVICE_TYPES:
		if not frappe.db.exists("Service Type", name):
			frappe.get_doc(
				{
					"doctype": "Service Type",
					"service_name": name,
					"interval_distance": distance,
					"interval_days": days,
					"description": description,
				}
			).insert(ignore_permissions=True)

	for name, mandatory in VEHICLE_DOCUMENT_TYPES:
		if not frappe.db.exists("Vehicle Document Type", name):
			frappe.get_doc(
				{"doctype": "Vehicle Document Type", "document_type_name": name, "is_mandatory": mandatory}
			).insert(ignore_permissions=True)


def setup_settings():
	"""Fill Fleet Settings with the defaults declared in its DocType so the scheduler works out of the box."""
	settings = frappe.get_single("Fleet Settings")
	for df in settings.meta.fields:
		if df.default and settings.get(df.fieldname) in (None, ""):
			settings.set(df.fieldname, df.default)
	if not settings.currency:
		settings.currency = frappe.db.get_default("currency") or frappe.db.get_value(
			"Currency", {"enabled": 1}, "name"
		)
	settings.flags.ignore_mandatory = True
	settings.flags.ignore_permissions = True
	settings.save()
