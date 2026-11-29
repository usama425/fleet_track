// FleetTrack driver app. Built by Frappe's own asset pipeline (esbuild + Vue SFC plugin),
// so `bench build` compiles it with no extra npm install.
import { createApp } from "vue";
import App from "./driver_app/App.vue";

// Frappe's translate function; a fallback keeps the app usable if it is missing.
if (typeof window.__ !== "function") {
	window.__ = (text, args) =>
		String(text).replace(/\{(\d+)\}/g, (match, i) => (args && args[i] !== undefined ? args[i] : match));
}

const mount = () => {
	const el = document.getElementById("fleet-driver-app");
	if (!el) return;
	const app = createApp(App);
	// Vue templates cannot see window globals, so expose the translator explicitly.
	app.config.globalProperties.__ = window.__;
	app.mount(el);
};

if (document.readyState === "loading") {
	document.addEventListener("DOMContentLoaded", mount);
} else {
	mount();
}
