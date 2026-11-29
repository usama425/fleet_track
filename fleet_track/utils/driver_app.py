import frappe
from frappe import _

from fleet_track.utils.notify import can_send_email


def invite_driver(driver_doc) -> str:
	"""Create (or reuse) a website user with the Driver role and link it to the Fleet Driver."""
	if driver_doc.user:
		frappe.throw(_("This driver already has a login: {0}").format(driver_doc.user))
	if not driver_doc.email:
		frappe.throw(_("Add the driver's email address first. It is used as the login."))

	email_ok = can_send_email()
	if frappe.db.exists("User", driver_doc.email):
		user = frappe.get_doc("User", driver_doc.email)
	else:
		first, _sep, last = (driver_doc.full_name or driver_doc.email).partition(" ")
		user = frappe.get_doc(
			{
				"doctype": "User",
				"email": driver_doc.email,
				"first_name": first,
				"last_name": last,
				"mobile_no": driver_doc.mobile_no,
				"user_type": "Website User",
				# Without an outgoing email account the welcome mail would make the whole invite fail.
				"send_welcome_email": int(email_ok),
			}
		)
		user.flags.ignore_permissions = True
		user.insert()
	user.add_roles("Driver")
	driver_doc.db_set("user", user.name)
	if not email_ok:
		frappe.msgprint(
			_(
				"Driver login {0} created, but no outgoing email account is set up, so no welcome email was sent. "
				"Set a password from the User record, then share the link {1}."
			).format(frappe.bold(user.name), frappe.utils.get_url("/driver")),
			indicator="orange",
		)
	return user.name


def get_session_driver() -> str:
	"""The Fleet Driver linked to the logged-in user, or a PermissionError."""
	from fleet_track.utils.permissions import get_driver_for_user

	if frappe.session.user == "Guest":
		frappe.throw(_("Please log in to continue."), frappe.PermissionError)
	driver = get_driver_for_user()
	if not driver:
		frappe.throw(
			_("Your login is not linked to a driver profile. Please contact your fleet manager."),
			frappe.PermissionError,
		)
	return driver
