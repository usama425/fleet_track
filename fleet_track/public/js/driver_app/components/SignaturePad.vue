<template>
	<div class="fd-signature">
		<canvas
			ref="canvas"
			@pointerdown="startStroke"
			@pointermove="moveStroke"
			@pointerup="endStroke"
			@pointerleave="endStroke"
			@pointercancel="endStroke"
		></canvas>
		<div class="fd-signature__bar">
			<span class="fd-muted">{{ empty ? __("Ask the recipient to sign above") : __("Signed") }}</span>
			<button type="button" class="fd-link" @click="clear">{{ __("Clear") }}</button>
		</div>
	</div>
</template>

<script>
export default {
	name: "SignaturePad",
	props: { value: String },
	data() {
		return { empty: true };
	},
	created() {
		// drawing state: never rendered, so it stays out of data()
		this.ctx = null;
		this.drawing = false;
		this.last = null;
	},
	mounted() {
		this.resize();
		window.addEventListener("resize", this.resize);
	},
	beforeDestroy() {
		window.removeEventListener("resize", this.resize);
	},
	methods: {
		resize() {
			const el = this.$refs.canvas;
			if (!el) return;
			const ratio = window.devicePixelRatio || 1;
			const rect = el.getBoundingClientRect();
			el.width = rect.width * ratio;
			el.height = rect.height * ratio;
			this.ctx = el.getContext("2d");
			this.ctx.scale(ratio, ratio);
			this.ctx.lineWidth = 2.2;
			this.ctx.lineCap = "round";
			this.ctx.lineJoin = "round";
			this.ctx.strokeStyle = "#111827";
			this.clear();
		},
		point(e) {
			const rect = this.$refs.canvas.getBoundingClientRect();
			return { x: e.clientX - rect.left, y: e.clientY - rect.top };
		},
		startStroke(e) {
			e.preventDefault();
			const el = this.$refs.canvas;
			el.setPointerCapture && el.setPointerCapture(e.pointerId);
			this.drawing = true;
			this.last = this.point(e);
		},
		moveStroke(e) {
			if (!this.drawing) return;
			e.preventDefault();
			const p = this.point(e);
			this.ctx.beginPath();
			this.ctx.moveTo(this.last.x, this.last.y);
			this.ctx.lineTo(p.x, p.y);
			this.ctx.stroke();
			this.last = p;
			this.empty = false;
		},
		endStroke() {
			if (!this.drawing) return;
			this.drawing = false;
			if (!this.empty) this.$emit("input", this.$refs.canvas.toDataURL("image/png"));
		},
		clear() {
			if (!this.ctx) return;
			const el = this.$refs.canvas;
			this.ctx.save();
			this.ctx.setTransform(1, 0, 0, 1, 0, 0);
			this.ctx.fillStyle = "#ffffff";
			this.ctx.fillRect(0, 0, el.width, el.height);
			this.ctx.restore();
			this.empty = true;
			this.$emit("input", "");
		},
	},
};
</script>
