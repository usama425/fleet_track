// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Fleet Settings", {
	refresh(frm) {
		frm.set_intro(
			fleet_track.erpnext_installed()
				? __("ERPNext is installed: fill in the Accounting section to book fleet expenses as Journal Entries.")
				: __("Running without ERPNext. Costs are tracked inside FleetTrack; install ERPNext to post them to accounts."),
			"blue"
		);
		const account_query = (types) => () => ({
			filters: { company: frm.doc.company, is_group: 0, ...(types ? { account_type: ["in", types] } : {}) },
		});
		if (frm.fields_dict.payment_account) {
			frm.set_query("payment_account", account_query(["Cash", "Bank"]));
			["maintenance_expense_account", "fuel_expense_account", "trip_expense_account"].forEach((f) =>
				frm.set_query(f, () => ({ filters: { company: frm.doc.company, is_group: 0, root_type: "Expense" } }))
			);
			frm.set_query("cost_center", () => ({ filters: { company: frm.doc.company, is_group: 0 } }));
		}
	},
});
