async function decode(response) {
  return new Response(response.body.pipeThrough(new DecompressionStream('gzip'))).json();
}

// The complete public snapshot is still used for saved comparisons, direct
// archive links, older browsers and sites that only have the original files.
export async function loadSnapshot(full) {
  if (typeof DecompressionStream === 'function') {
    if (!full && globalThis.crypto?.subtle) {
      const response = await fetch('./current.json.gz');
      if (response.ok && response.body) {
        const snapshot = await decode(response);
        if (snapshot.rows.filter(item => item === null).length !== snapshot.archive.count)
          throw Error('Current notice count mismatch');
        return snapshot;
      }
    }
    const response = await fetch('./notices.json.gz');
    if (response.ok && response.body) return decode(response);
  }
  const response = await fetch('./notices.json');
  if (!response.ok) throw Error('Snapshot unavailable');
  return response.json();
}

export async function loadArchive({sha256, count}) {
  const response = await fetch('./archived.json.gz?v=' + sha256);
  if (!response.ok) throw Error('Archive unavailable');
  const bytes = await response.arrayBuffer();
  const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
  if (Array.from(hash, n => n.toString(16).padStart(2, '0')).join('') !== sha256)
    throw Error('Archive belongs to another snapshot');
  const rows = await decode(new Response(bytes));
  if (rows.length !== count || !rows.every(row => row.archived))
    throw Error('Invalid archive');
  return rows;
}
