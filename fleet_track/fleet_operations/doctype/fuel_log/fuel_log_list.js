frappe.listview_settings["Fuel Log"] = {
	add_fields: ["is_anomaly", "efficiency"],
	get_indicator(doc) {
		if (doc.is_anomaly) return [__("Review"), "orange", "is_anomaly,=,1"];
		return doc.efficiency ? [__("OK"), "green", "is_anomaly,=,0"] : [__("Logged"), "gray", "is_anomaly,=,0"];
	},
};
