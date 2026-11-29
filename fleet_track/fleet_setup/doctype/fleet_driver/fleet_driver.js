// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Fleet Driver", {
	refresh(frm) {
		if (frm.is_new()) return;

		if (!frm.doc.user) {
			frm.add_custom_button(__("Invite to Driver App"), () => {
				if (!frm.doc.email) {
					frappe.msgprint(__("Add the driver's email address first. It becomes their login."));
					return;
				}
				frappe.confirm(__("Create a driver app login for {0}?", [frm.doc.email]), () =>
					frm.call("invite_to_driver_app").then(() => frm.reload_doc())
				);
			});
		} else {
			frm.add_custom_button(__("Open Driver App"), () => window.open("/driver", "_blank"));
		}

		frm.add_custom_button(__("New Trip"), () =>
			frappe.new_doc("Fleet Trip", { driver: frm.doc.name, vehicle: frm.doc.assigned_vehicle })
		, __("Create"));
		frm.add_custom_button(__("Incident"), () =>
			frappe.new_doc("Fleet Incident", { driver: frm.doc.name, vehicle: frm.doc.assigned_vehicle })
		, __("Create"));

		const colors = { Valid: "green", "Expiring Soon": "orange", Expired: "red" };
		const score = frm.doc.safety_score;
		frm.dashboard.add_indicator(__("Licence: {0}", [__(frm.doc.license_status || "Valid")]), colors[frm.doc.license_status] || "gray");
		if (score || score === 0) {
			frm.dashboard.add_indicator(
				__("Safety Score: {0}", [format_number(score, null, 0)]),
				score >= 85 ? "green" : score >= 70 ? "orange" : "red"
			);
		}
		if (frm.doc.on_time_percent) {
			frm.dashboard.add_indicator(__("On Time: {0}%", [format_number(frm.doc.on_time_percent, null, 0)]), "blue");
		}
	},
});
