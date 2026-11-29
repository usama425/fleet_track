// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Service Record", {
	setup(frm) {
		frm.set_query("incident", () => ({ filters: { vehicle: frm.doc.vehicle } }));
		frm.set_query("service_type", "items", () => ({ filters: { is_active: 1 } }));
	},

	refresh(frm) {
		if (frm.doc.docstatus === 0 && !frm.is_new() && frm.doc.status === "Scheduled") {
			frm.add_custom_button(__("Start Work"), () => frm.call("start_work").then(() => frm.reload_doc())).addClass("btn-primary");
		}
		if (frm.doc.docstatus === 0 && !frm.is_new()) {
			frm.page.set_primary_action(__("Complete Service"), () => frm.savesubmit());
		}
		if (frm.doc.docstatus === 1 && frm.fields_dict.journal_entry && !frm.doc.journal_entry && frm.doc.total_cost) {
			frm.add_custom_button(__("Book Expense"), () => fleet_track.book_expense(frm, "book_expense"), __("Accounting"));
		}
		if (frm.fields_dict.supplier) {
			frm.set_df_property("workshop", "description", __("Free text name. Select a Supplier below to post the cost to their account."));
		}
		if (frm.doc.downtime_hours) {
			frm.dashboard.add_indicator(__("Downtime: {0} h", [format_number(frm.doc.downtime_hours, null, 1)]), "orange");
		}
	},

	vehicle(frm) {
		if (!frm.doc.vehicle) return;
		frappe.db.get_value("Fleet Vehicle", frm.doc.vehicle, "current_odometer").then(({ message }) => {
			if (message && !frm.doc.odometer) frm.set_value("odometer", message.current_odometer);
		});
	},
});

frappe.ui.form.on("Service Record Item", {
	parts_cost: calculate,
	labour_cost: calculate,
	items_remove: calculate,
	service_type(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (row.service_type && !row.description) frappe.model.set_value(cdt, cdn, "description", row.service_type);
	},
});

function calculate(frm) {
	let parts = 0;
	let labour = 0;
	(frm.doc.items || []).forEach((row) => {
		row.amount = flt(row.parts_cost) + flt(row.labour_cost);
		parts += flt(row.parts_cost);
		labour += flt(row.labour_cost);
	});
	frm.refresh_field("items");
	frm.set_value({ total_parts: parts, total_labour: labour, total_cost: parts + labour });
}
