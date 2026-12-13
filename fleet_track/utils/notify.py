"""In-app and email alerts for fleet managers and drivers.

Email is only attempted when an outgoing Email Account exists, so a fresh site never errors on alerts.
"""

import frappe
from frappe.utils import get_url_to_form

from fleet_track.utils.settings import setting


def can_send_email() -> bool:
	return bool(frappe.db.exists("Email Account", {"enable_outgoing": 1, "default_outgoing": 1}))


def fleet_manager_users() -> list[str]:
	users = frappe.get_all(
		"Has Role",
		filters={
			"role": "Fleet Manager",
			"parenttype": "User",
			"parent": ("not in", ("Administrator", "Guest")),
		},
		pluck="parent",
		distinct=True,
	)
	return [u for u in users if frappe.db.get_value("User", u, "enabled")]


def notify_managers(subject: str, message: str, doctype: str | None = None, name: str | None = None):
	"""Desk notification for every Fleet Manager plus an email to the address in Fleet Settings."""
	users = fleet_manager_users()
	if users:
		try:
			from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification

			enqueue_create_notification(
				users,
				{
					"type": "Alert",
					"subject": subject,
					"email_content": message,
					"document_type": doctype,
					"document_name": name,
					"from_user": "Administrator",
				},
			)
		except Exception:
			frappe.log_error(title="FleetTrack: notification failed")

	recipient = setting("fleet_manager_email")
	if recipient:
		link = get_url_to_form(doctype, name) if doctype and name else None
		send_email([recipient], subject, message, link=link, reference=(doctype, name))


def send_email(recipients, subject, message, link=None, reference=(None, None), template="fleet_alert"):
	recipients = [r for r in recipients or [] if r]
	if not recipients or not can_send_email():
		return False
	try:
		frappe.sendmail(
			recipients=recipients,
			subject=subject,
			template=template,
			args={"subject": subject, "message": message, "link": link},
			reference_doctype=reference[0],
			reference_name=reference[1],
		)
	except Exception:
		frappe.log_error(title="FleetTrack: email failed")
		return False
	else:
		return True


def notify_driver(driver: str, subject: str, message: str, doctype=None, name=None):
	user, email = frappe.db.get_value("Fleet Driver", driver, ["user", "email"]) or (None, None)
	if user:
		try:
			from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification

			enqueue_create_notification(
				[user],
				{
					"type": "Alert",
					"subject": subject,
					"email_content": message,
					"document_type": doctype,
					"document_name": name,
					"from_user": frappe.session.user,
				},
			)
		except Exception:
			frappe.log_error(title="FleetTrack: driver notification failed")
	if email:
		send_email([email], subject, message, link=frappe.utils.get_url("/driver"), reference=(doctype, name))
