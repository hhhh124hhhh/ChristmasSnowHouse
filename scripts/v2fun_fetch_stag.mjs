import { readFileSync, writeFileSync } from 'node:fs';

const envText = readFileSync('D:\\three child\\toddler-adventure-3d\\.env', 'utf8');
const match = envText.match(/^V2FUN_API_KEY\s*=\s*(.+)$/m);
if (!match) {
  console.error('V2FUN_API_KEY not found in .env');
  process.exit(1);
}
const KEY = match[1].trim().replace(/^["']|["']$/g, '');
const BASE = 'https://api.v2fun.art';

async function api(path, init = {}) {
  const res = await fetch(BASE + path, {
    ...init,
    headers: {
      Authorization: `Bearer ${KEY}`,
      'Content-Type': 'application/json',
      ...(init.headers || {}),
    },
  });
  const text = await res.text();
  if (!res.ok) throw new Error(`${res.status} ${text.slice(0, 400)}`);
  return JSON.parse(text);
}

function glbUrl(task) {
  for (const m of task.metadata || []) {
    for (const d of m.downloads || []) {
      if (d.asset_path && d.asset_path.endsWith('.glb')) return d.download_url;
    }
  }
  return null;
}

const payload = {
  prompt: 'realistic adult Nordic reindeer stag standing straight on all four legs, slender anatomy, detailed branching antlers, natural dark chestnut brown fur with warm cream chest, photorealistic PBR texture, museum miniature sculpture quality',
  with_texture: true,
  pbr_texture: true,
  hd_texture: false,
};

console.log('Submitting V2Fun Text-to-3D stag task...');
const created = await api('/api/v1/3d_models/meshes', {
  method: 'POST',
  body: JSON.stringify(payload),
});
const uuid = created.task_uuid;
console.log(`Task UUID: ${uuid}, queue: ${created.queue_position}`);

const deadline = Date.now() + 10 * 60 * 1000;
while (Date.now() < deadline) {
  await new Promise((r) => setTimeout(r, 10000));
  const task = await api(`/api/v1/3d_models/meshes/${uuid}`);
  console.log(`Status: ${task.status} progress=${task.progress ?? ''} stage=${task.stage ?? ''}`);
  const url = glbUrl(task);
  if (url) {
    console.log('Downloading GLB...');
    const res = await fetch(url);
    if (!res.ok) throw new Error(`Download failed ${res.status}`);
    const buf = Buffer.from(await res.arrayBuffer());
    writeFileSync('app/src/main/assets/stag_v2fun.glb', buf);
    console.log(`Saved app/src/main/assets/stag_v2fun.glb (${(buf.length / 1048576).toFixed(2)} MB)`);
    process.exit(0);
  }
  if (['failed', 'error', 'cancelled'].includes((task.status || '').toLowerCase())) {
    throw new Error(`Task failed: ${JSON.stringify(task)}`);
  }
}
throw new Error('Timed out waiting for V2Fun task');
