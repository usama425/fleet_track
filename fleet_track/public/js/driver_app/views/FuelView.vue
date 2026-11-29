<template>
	<section>
		<button v-if="tripId" class="fd-back" @click="back(`/trip/${encodeURIComponent(tripId)}`)">‹ {{ __("Trip") }}</button>
		<h2>{{ __("Log Fuel") }}</h2>
		<p class="fd-muted">
			{{ tripId ? __("For trip {0}", [tripId]) : vehicle ? __("For {0}", [vehicle.name]) : __("No vehicle assigned") }}
		</p>

		<form v-if="tripId || vehicle" class="fd-card fd-form" @submit.prevent="submit">
			<label class="fd-label">{{ __("Odometer ({0})", [unit]) }} *</label>
			<input v-model="form.odometer" class="fd-input fd-input--lg" type="number" inputmode="decimal" step="any" required />

			<div class="fd-grid-2">
				<div>
					<label class="fd-label">{{ __("Quantity ({0})", [fuelUnit]) }} *</label>
					<input v-model="form.quantity" class="fd-input" type="number" inputmode="decimal" step="any" min="0" required />
				</div>
				<div>
					<label class="fd-label">{{ __("Price per {0}", [fuelUnit]) }} *</label>
					<input v-model="form.price_per_unit" class="fd-input" type="number" inputmode="decimal" step="any" min="0" required />
				</div>
			</div>
			<div class="fd-total">{{ __("Total") }}: <b>{{ formatMoney(total) }}</b></div>

			<label class="fd-check"><input v-model="form.full_tank" type="checkbox" /> {{ __("Filled the tank to full") }}</label>

			<label class="fd-label">{{ __("Paid by") }}</label>
			<select v-model="form.payment_method" class="fd-input">
				<option v-for="m in paymentMethods" :key="m" :value="m">{{ __(m) }}</option>
			</select>

			<label class="fd-label">{{ __("Fuel station") }}</label>
			<input v-model.trim="form.station" class="fd-input" />

			<label class="fd-label">{{ __("Receipt") }}</label>
			<PhotoInput v-model="form.receipt" :label="__('Photo of receipt')" />

			<button type="submit" class="fd-btn fd-btn--primary fd-btn--block fd-btn--lg">{{ __("Save") }}</button>
		</form>

		<div v-if="result" class="fd-card" :class="result.is_anomaly ? 'fd-card--warning' : 'fd-card--success'">
			<b>{{ __("Saved {0}", [result.name]) }}</b>
			<p v-if="result.efficiency">{{ __("Efficiency since last full tank: {0} {1}/{2}", [formatNumber(result.efficiency, 2), unit, fuelUnit]) }}</p>
			<p v-if="result.is_anomaly">{{ __("This fill looks unusual and was flagged for your manager to review.") }}</p>
		</div>
	</section>
</template>

<script>
import { post } from "../api";
import { back, formatMoney, formatNumber, run, setting, state } from "../store";
import PhotoInput from "../components/PhotoInput.vue";

export default {
	name: "FuelView",
	components: { PhotoInput },
	props: { tripId: String },
	data() {
		const vehicle = state.context.vehicle;
		return {
			result: null,
			form: {
				odometer: vehicle ? vehicle.current_odometer || "" : "",
				quantity: "",
				price_per_unit: "",
				full_tank: true,
				payment_method: (state.context.options.payment_methods || [])[0] || "",
				station: "",
				receipt: "",
			},
		};
	},
	computed: {
		vehicle: () => state.context.vehicle,
		unit: () => setting("distance_unit", "km"),
		fuelUnit: () => setting("fuel_unit", "Litre"),
		paymentMethods: () => state.context.options.payment_methods || [],
		total() {
			return Number(this.form.quantity || 0) * Number(this.form.price_per_unit || 0);
		},
	},
	methods: {
		back,
		formatMoney,
		formatNumber,
		async submit() {
			const saved = await run(() => post("log_fuel", { ...this.form, trip: this.tripId }), __("Fuel logged"));
			if (saved) {
				this.result = saved;
				Object.assign(this.form, { quantity: "", price_per_unit: "", station: "", receipt: "" });
			}
		},
	},
};
</script>
