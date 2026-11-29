// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Vehicle Document", {
	refresh(frm) {
		if (frm.is_new()) return;
		if (!frm.doc.renewed_by && ["Expiring Soon", "Expired", "Valid"].includes(frm.doc.status)) {
			const btn = frm.add_custom_button(__("Renew"), () =>
				frm.call("make_renewal").then(({ message }) => frappe.new_doc("Vehicle Document", message))
			);
			if (frm.doc.status !== "Valid") btn.addClass("btn-primary");
		}
		if (frm.doc.days_to_expiry !== null && frm.doc.days_to_expiry !== undefined && frm.doc.status !== "Renewed") {
			const days = frm.doc.days_to_expiry;
			frm.dashboard.add_indicator(
				days < 0 ? __("Expired {0} days ago", [-days]) : __("{0} days left", [days]),
				fleet_track.STATUS_COLORS[frm.doc.status] || "gray"
			);
		}
	},
});
