<template>
	<div class="fd-photo">
		<label class="fd-photo__button" :class="{ 'fd-photo__button--done': value }">
			<input type="file" accept="image/*" capture="environment" @change="pick" hidden />
			<img v-if="preview" :src="preview" alt="" />
			<span v-else>📷 {{ label || __("Take photo") }}</span>
		</label>
		<button v-if="value" type="button" class="fd-link" @click="remove">{{ __("Remove") }}</button>
		<span v-if="uploading" class="fd-muted">{{ __("Uploading…") }}</span>
	</div>
</template>

<script>
import { upload } from "../api";
import { toast } from "../store";

export default {
	name: "PhotoInput",
	props: { value: String, label: String },
	data() {
		return { preview: null, uploading: false };
	},
	methods: {
		async pick(event) {
			const input = event.target;
			const file = input.files && input.files[0];
			if (!file) return;
			this.preview = URL.createObjectURL(file);
			this.uploading = true;
			try {
				this.$emit("input", await upload(file));
			} catch (e) {
				this.preview = null;
				toast(e.message, "error");
			} finally {
				this.uploading = false;
				input.value = "";
			}
		},
		remove() {
			this.preview = null;
			this.$emit("input", "");
		},
	},
};
</script>
