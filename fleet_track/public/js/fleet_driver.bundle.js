// FleetTrack driver app. Built by Frappe's own asset pipeline (esbuild + Vue SFC plugin),
// so `bench build` compiles it with no extra npm install. Frappe 14 ships Vue 2.
import Vue from "vue";
import App from "./driver_app/App.vue";

// Frappe's translate function; a fallback keeps the app usable if it is missing.
if (typeof window.__ !== "function") {
	window.__ = (text, args) =>
		String(text).replace(/\{(\d+)\}/g, (match, i) => (args && args[i] !== undefined ? args[i] : match));
}

Vue.config.productionTip = false;
// Vue templates cannot see window globals, so expose the translator explicitly.
Vue.prototype.__ = window.__;

const mount = () => {
	const el = document.getElementById("fleet-driver-app");
	if (!el) return;
	// Vue 2 replaces the element it mounts on: keep the container and mount inside it
	el.innerHTML = "<div></div>";
	new Vue({ render: (h) => h(App) }).$mount(el.firstElementChild);
};

if (document.readyState === "loading") {
	document.addEventListener("DOMContentLoaded", mount);
} else {
	mount();
}
