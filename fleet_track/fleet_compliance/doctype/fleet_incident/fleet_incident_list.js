frappe.listview_settings["Fleet Incident"] = {
	add_fields: ["status", "severity"],
	get_indicator(doc) {
		if (["Reported", "Under Review"].includes(doc.status) && ["Major", "Critical"].includes(doc.severity)) {
			return [__(doc.severity), "red", "severity,=," + doc.severity];
		}
		return fleet_track.indicator(doc.status);
	},
};
