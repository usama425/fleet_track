<template>
	<section>
		<button class="fd-back" @click="back(`/trip/${encodeURIComponent(tripId)}`)">‹ {{ __("Trip") }}</button>
		<h2>{{ __("Add Expense") }}</h2>
		<p class="fd-muted">{{ __("For trip {0}", [tripId]) }}</p>
		<form class="fd-card fd-form" @submit.prevent="submit">
			<label class="fd-label">{{ __("Type") }} *</label>
			<div class="fd-chips">
				<button
					v-for="t in types"
					:key="t"
					type="button"
					class="fd-chip"
					:class="{ active: form.expense_type === t }"
					@click="form.expense_type = t"
				>
					{{ __(t) }}
				</button>
			</div>
			<label class="fd-label">{{ __("Amount") }} *</label>
			<input v-model="form.amount" class="fd-input fd-input--lg" type="number" inputmode="decimal" step="any" min="0" required />
			<label class="fd-check"><input v-model="form.paid_by_driver" type="checkbox" /> {{ __("I paid this myself (reimburse me)") }}</label>
			<label class="fd-label">{{ __("Description") }}</label>
			<textarea v-model="form.description" class="fd-input" rows="2"></textarea>
			<label class="fd-label">{{ __("Receipt") }}</label>
			<PhotoInput v-model="form.receipt" :label="__('Photo of receipt')" />
			<button type="submit" class="fd-btn fd-btn--primary fd-btn--block fd-btn--lg">{{ __("Submit for Approval") }}</button>
		</form>
	</section>
</template>

<script>
import { post } from "../api";
import { back, navigate, run, state, toast } from "../store";
import PhotoInput from "../components/PhotoInput.vue";

export default {
	name: "ExpenseView",
	components: { PhotoInput },
	props: { tripId: String },
	data() {
		return { form: { expense_type: "", amount: "", paid_by_driver: true, description: "", receipt: "" } };
	},
	computed: {
		types: () => state.context.options.expense_types || [],
	},
	methods: {
		back,
		async submit() {
			if (!this.form.expense_type) return toast(__("Choose the expense type."), "error");
			const saved = await run(() => post("add_expense", { ...this.form, trip: this.tripId }));
			if (saved) {
				toast(saved.status === "Approved" ? __("Expense approved") : __("Expense sent for approval"), "success");
				navigate(`/trip/${encodeURIComponent(this.tripId)}`);
			}
		},
	},
};
</script>
