"""Optional ERPNext accounting.

When ERPNext is installed, maintenance costs, fuel and approved trip expenses can be booked as draft
Journal Entries for an accountant to review and submit. Nothing here runs on a site without ERPNext:
the buttons are hidden and the Journal Entry hooks never fire.
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate

from fleet_track.utils.settings import get_settings, require_setting

# FleetTrack doctypes that store a link to the Journal Entry booked for them
LINKED_DOCTYPES = ("Service Record", "Fuel Log", "Trip Expense")


def erpnext_installed() -> bool:
	return "erpnext" in frappe.get_installed_apps()


def ensure_erpnext():
	if not erpnext_installed():
		frappe.throw(_("Install ERPNext to book fleet expenses in accounts."))


def _account_row(account, debit=0.0, credit=0.0, party_type=None, party=None, cost_center=None):
	row = {
		"account": account,
		"debit_in_account_currency": flt(debit),
		"credit_in_account_currency": flt(credit),
		"cost_center": cost_center,
	}
	if party_type and party:
		row.update({"party_type": party_type, "party": party})
	return row


def make_expense_journal_entry(
	source_doc, expense_account_field: str, amount: float, posting_date=None, remark="", supplier=None
):
	"""Create (but do not submit) a Journal Entry: debit the expense, credit the supplier or cash / bank."""
	ensure_erpnext()
	if not source_doc.meta.has_field("journal_entry"):
		frappe.throw(
			_("Run bench migrate to add the accounting fields to {0}.").format(_(source_doc.doctype))
		)
	if source_doc.get("journal_entry") and frappe.db.exists(
		"Journal Entry", {"name": source_doc.journal_entry, "docstatus": ("<", 2)}
	):
		frappe.throw(_("Journal Entry {0} already exists for this record.").format(source_doc.journal_entry))
	if flt(amount) <= 0:
		frappe.throw(_("Nothing to book: the amount is zero."))

	settings = get_settings()
	company = require_setting("company", "Company")
	expense_account = require_setting(expense_account_field, frappe.unscrub(expense_account_field))
	cost_center = settings.get("cost_center") or frappe.get_cached_value("Company", company, "cost_center")

	if supplier:
		from erpnext.accounts.party import get_party_account

		credit_account = get_party_account("Supplier", supplier, company)
		credit_row = _account_row(
			credit_account, credit=amount, party_type="Supplier", party=supplier, cost_center=cost_center
		)
	else:
		credit_account = require_setting("payment_account", "Paid From (Cash / Bank)")
		credit_row = _account_row(credit_account, credit=amount, cost_center=cost_center)

	posting_date = getdate(posting_date or nowdate())
	je = frappe.new_doc("Journal Entry")
	je.update(
		{
			"voucher_type": "Journal Entry",
			"company": company,
			"posting_date": posting_date,
			"user_remark": remark or _("{0} {1}").format(_(source_doc.doctype), source_doc.name),
		}
	)
	if frappe.get_cached_value("Account", credit_account, "account_type") == "Bank":
		je.cheque_no = source_doc.name
		je.cheque_date = posting_date
	je.append("accounts", _account_row(expense_account, debit=amount, cost_center=cost_center))
	je.append("accounts", credit_row)
	je.flags.ignore_permissions = True
	je.insert()

	source_doc.db_set("journal_entry", je.name)
	return je.name


def _linked_records(journal_entry):
	for doctype in LINKED_DOCTYPES:
		if not frappe.get_meta(doctype).has_field("journal_entry"):
			continue
		for name in frappe.get_all(doctype, filters={"journal_entry": journal_entry}, pluck="name"):
			yield doctype, name


def on_journal_entry_submit(doc, method=None):
	for doctype, name in _linked_records(doc.name):
		if doctype == "Trip Expense":
			frappe.db.set_value("Trip Expense", name, "status", "Reimbursed")


def on_journal_entry_cancel(doc, method=None):
	# ERPNext resets ignore_linked_doctypes in its own on_cancel; extend it so a submitted Service Record
	# that points at this entry does not block the cancellation.
	doc.ignore_linked_doctypes = (*tuple(doc.get("ignore_linked_doctypes") or ()), *LINKED_DOCTYPES)
	_unlink(doc.name)


def on_journal_entry_trash(doc, method=None):
	_unlink(doc.name)


def _unlink(journal_entry):
	for doctype, name in _linked_records(journal_entry):
		frappe.db.set_value(doctype, name, "journal_entry", None)
		if doctype == "Trip Expense" and frappe.db.get_value(doctype, name, "status") == "Reimbursed":
			frappe.db.set_value(doctype, name, "status", "Approved")
