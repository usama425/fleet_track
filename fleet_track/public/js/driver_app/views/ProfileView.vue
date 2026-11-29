<template>
	<section>
		<div class="fd-card fd-profile">
			<img v-if="driver.image" :src="driver.image" alt="" class="fd-avatar" />
			<div v-else class="fd-avatar fd-avatar--initials">{{ initials }}</div>
			<div>
				<h2>{{ driver.full_name }}</h2>
				<p class="fd-muted">{{ driver.name }} · {{ driver.mobile_no }}</p>
			</div>
		</div>

		<div class="fd-stats">
			<div><b>{{ formatNumber(driver.safety_score, 0) }}</b><span>{{ __("Safety score") }}</span></div>
			<div><b>{{ formatNumber(driver.on_time_percent, 0) }}%</b><span>{{ __("On time") }}</span></div>
			<div><b>{{ formatNumber(driver.total_trips) }}</b><span>{{ __("Trips") }}</span></div>
			<div><b>{{ formatNumber(driver.total_distance) }}</b><span>{{ unit }}</span></div>
		</div>

		<h3 class="fd-section">{{ __("Licence") }}</h3>
		<div class="fd-card">
			<div class="fd-row"><span>{{ __("Number") }}</span><b>{{ driver.license_number }}</b></div>
			<div class="fd-row">
				<span>{{ __("Expires") }}</span>
				<span>{{ driver.license_expiry }} <small class="fd-pill" :class="'fd-pill--' + slug(driver.license_status)">{{ __(driver.license_status) }}</small></span>
			</div>
		</div>

		<template v-if="vehicle">
			<h3 class="fd-section">{{ __("My Vehicle") }}</h3>
			<div class="fd-card">
				<div class="fd-row"><span>{{ vehicle.make }} {{ vehicle.model }}</span><b>{{ vehicle.name }}</b></div>
				<div class="fd-row"><span>{{ __("Odometer") }}</span><span>{{ formatNumber(vehicle.current_odometer) }} {{ unit }}</span></div>
				<div class="fd-row"><span>{{ __("Status") }}</span><span>{{ __(vehicle.status) }}</span></div>
				<div v-for="d in vehicle.documents" :key="d.document_type + d.expiry_date" class="fd-row">
					<span>{{ __(d.document_type) }}</span>
					<span>{{ d.expiry_date }} <small class="fd-pill" :class="'fd-pill--' + slug(d.status)">{{ __(d.status) }}</small></span>
				</div>
			</div>
		</template>

		<button class="fd-btn fd-btn--ghost fd-btn--block" @click="logout">{{ __("Log out") }}</button>
	</section>
</template>

<script>
import { logout } from "../api";
import { formatNumber, setting, state } from "../store";

export default {
	name: "ProfileView",
	computed: {
		driver: () => state.context.driver,
		vehicle: () => state.context.vehicle,
		unit: () => setting("distance_unit", "km"),
		initials() {
			return (this.driver.full_name || "?")
				.split(" ")
				.map((p) => p[0])
				.slice(0, 2)
				.join("")
				.toUpperCase();
		},
	},
	methods: {
		formatNumber,
		logout,
		slug: (s) => String(s || "").toLowerCase().replace(/\s+/g, "-"),
	},
};
</script>
