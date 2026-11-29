frappe.listview_settings["Tyre"] = {
	add_fields: ["status", "wear_percent"],
	get_indicator(doc) {
		if (doc.status === "Fitted" && doc.wear_percent >= 85) return [__("Replace Soon"), "red", "wear_percent,>=,85"];
		return fleet_track.indicator(doc.status);
	},
};
