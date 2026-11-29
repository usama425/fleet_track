// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Fuel Log", {
	setup(frm) {
		frm.set_query("trip", () => ({
			filters: { vehicle: frm.doc.vehicle, status: ["in", ["Dispatched", "In Progress", "Completed"]] },
		}));
	},

	refresh(frm) {
		if (frm.doc.is_anomaly) {
			frm.dashboard.set_headline_alert(
				`<div class="text-warning"><b>${__("Flagged for review")}</b><br>${frappe.utils.escape_html(frm.doc.anomaly_reason || "")}</div>`
			);
		} else if (frm.doc.efficiency) {
			frm.dashboard.add_indicator(
				__("Efficiency: {0} {1}/{2}", [
					format_number(frm.doc.efficiency, null, 2),
					fleet_track.distance_unit(),
					(frappe.boot.fleet_track && frappe.boot.fleet_track.fuel_unit) || "Litre",
				]),
				"green"
			);
		}
		if (!frm.is_new() && frm.fields_dict.journal_entry && !frm.doc.journal_entry) {
			frm.add_custom_button(__("Book Expense"), () => fleet_track.book_expense(frm, "book_expense"), __("Accounting"));
		}
	},

	vehicle(frm) {
		if (!frm.doc.vehicle) return;
		frappe.db.get_value("Fleet Vehicle", frm.doc.vehicle, ["current_odometer", "assigned_driver"]).then(({ message }) => {
			if (!message) return;
			if (!frm.doc.odometer) frm.set_value("odometer", message.current_odometer);
			if (!frm.doc.driver && message.assigned_driver) frm.set_value("driver", message.assigned_driver);
		});
	},

	quantity: calculate_total,
	price_per_unit: calculate_total,
});

function calculate_total(frm) {
	frm.set_value("total_amount", flt(frm.doc.quantity) * flt(frm.doc.price_per_unit));
}
