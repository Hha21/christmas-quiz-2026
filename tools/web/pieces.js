// Fetches the two big files as small pieces, three at a time. A dropped connection only repeats one piece.
// tools/web/build.sh fills in PIECES.
(() => {
	const plain = window.fetch;
	const pause = (ms) => new Promise((done) => setTimeout(done, ms));
	async function piece(url) {
		for (let attempt = 1; ; attempt++) {
			try {
				const reply = await plain(url);
				if (!reply.ok) throw new Error(`${url}: ${reply.status}`);
				return new Uint8Array(await reply.arrayBuffer());
			} catch (problem) {
				if (attempt >= 8) throw problem;
				await pause(600 * attempt);
			}
		}
	}
	window.fetch = (what, options) => {
		const name = String(what.url || what).split('/').pop();
		if (!PIECES[name]) return plain(what, options);
		const parts = PIECES[name];
		const jobs = [];
		let at = 0;
		return Promise.resolve(new Response(new ReadableStream({
			async pull(out) {
				if (at >= parts.length) return out.close();
				for (let i = at; i < Math.min(at + 3, parts.length); i++) {
					if (!jobs[i]) (jobs[i] = piece(parts[i])).catch(() => {});
				}
				out.enqueue(await jobs[at]);
				jobs[at++] = null;
			},
		}), { headers: { 'Content-Type': name.endsWith('.wasm') ? 'application/wasm' : 'application/octet-stream' } }));
	};
})();
