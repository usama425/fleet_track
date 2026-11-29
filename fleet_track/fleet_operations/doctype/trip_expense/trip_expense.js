// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Trip Expense", {
	setup(frm) {
		frm.set_query("trip", () => ({ filters: { status: ["!=", "Cancelled"] } }));
	},

	refresh(frm) {
		if (frm.is_new()) return;
		const can_approve = frappe.user.has_role(["Fleet Manager", "Dispatcher", "System Manager"]);
		if (can_approve && frm.doc.status === "Pending") {
			frm.add_custom_button(__("Approve"), () => frm.call("approve").then(() => frm.reload_doc())).addClass("btn-primary");
		}
		if (can_approve && ["Pending", "Approved"].includes(frm.doc.status) && !frm.doc.journal_entry) {
			frm.add_custom_button(__("Reject"), () =>
				frappe.prompt(
					{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
					({ reason }) => frm.call("reject", { reason }).then(() => frm.reload_doc()),
					__("Reject Expense"),
					__("Reject")
				)
			);
		}
		if (frm.doc.status === "Approved") {
			if (frm.fields_dict.journal_entry) {
				if (!frm.doc.journal_entry) {
					frm.add_custom_button(__("Book Reimbursement"), () => fleet_track.book_expense(frm, "book_reimbursement"), __("Accounting"));
				}
			} else if (can_approve) {
				frm.add_custom_button(__("Mark Reimbursed"), () => frm.call("mark_reimbursed").then(() => frm.reload_doc()));
			}
		}
	},
});
