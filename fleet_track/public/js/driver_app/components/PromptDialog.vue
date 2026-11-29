<template>
	<div class="fd-sheet-backdrop" @click.self="$emit('close')">
		<form class="fd-sheet" @submit.prevent="submit">
			<h3>{{ title }}</h3>
			<p v-if="message" class="fd-muted">{{ message }}</p>
			<label class="fd-label">{{ label }}</label>
			<input
				ref="input"
				v-model="value"
				class="fd-input fd-input--lg"
				type="number"
				inputmode="decimal"
				step="any"
				:min="min || 0"
				required
			/>
			<template v-if="withNotes">
				<label class="fd-label">{{ __("Notes (optional)") }}</label>
				<textarea v-model="notes" class="fd-input" rows="2"></textarea>
			</template>
			<div class="fd-sheet__actions">
				<button type="button" class="fd-btn fd-btn--ghost" @click="$emit('close')">{{ __("Cancel") }}</button>
				<button type="submit" class="fd-btn" :class="'fd-btn--' + (tone || 'primary')">{{ confirmLabel }}</button>
			</div>
		</form>
	</div>
</template>

<script>
export default {
	name: "PromptDialog",
	props: {
		title: String,
		message: String,
		label: String,
		confirmLabel: String,
		initial: [Number, String],
		min: [Number, String],
		withNotes: Boolean,
		tone: String,
	},
	data() {
		return { value: this.initial || "", notes: "" };
	},
	mounted() {
		this.$nextTick(() => this.$refs.input && this.$refs.input.focus());
	},
	methods: {
		submit() {
			this.$emit("confirm", { value: this.value, notes: this.notes });
		},
	},
};
</script>
