// Fetches the two big files as small pieces, three at a time. A dropped connection only repeats one piece.
// tools/web/build.sh fills in PIECES.
(() => {
	const plain = window.fetch;
	const pause = (ms) => new Promise((done) => setTimeout(done, ms));
	// Connections can also go quiet without failing, so give up on one that sends nothing for ten seconds.
	async function download(url) {
		const stop = new AbortController();
		let alarm;
		const heard = () => {
			clearTimeout(alarm);
			alarm = setTimeout(() => stop.abort(), 10000);
		};
		heard();
		try {
			const reply = await plain(url, { signal: stop.signal });
			if (!reply.ok) throw new Error(`${url}: ${reply.status}`);
			const chunks = [];
			const reader = reply.body.getReader();
			for (;;) {
				const { done, value } = await reader.read();
				if (done) break;
				heard();
				chunks.push(value);
			}
			return new Uint8Array(await new Blob(chunks).arrayBuffer());
		} finally {
			clearTimeout(alarm);
		}
	}
	async function piece(url) {
		for (let attempt = 1; ; attempt++) {
			try {
				return await download(url);
			} catch (problem) {
				if (attempt >= 25) throw problem;
				await pause(Math.min(600 * attempt, 4000));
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
