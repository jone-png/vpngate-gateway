// Push local file changes to GitHub via Git Data API (api.github.com is reachable; github.com is not)
import { execSync } from 'node:child_process';
import fs from 'node:fs';

const token = execSync('gh auth token', { encoding: 'utf8' }).trim();
const owner = 'jone-png', repo = 'vpngate-gateway';
const api = 'https://api.github.com';
const H = { Authorization: `Bearer ${token}`, Accept: 'application/vnd.github+json', 'Content-Type': 'application/json', 'User-Agent': 'jone-push' };

async function call(method, path, body) {
  const r = await fetch(api + path, { method, headers: H, body: body ? JSON.stringify(body) : undefined });
  const t = await r.text();
  if (!r.ok) throw new Error(`${method} ${path} -> ${r.status}: ${t.slice(0, 500)}`);
  return t ? JSON.parse(t) : null;
}

const files = process.argv.slice(2);
if (!files.length) { console.error('usage: node gh_push.mjs file...'); process.exit(1); }

const ref = await call('GET', `/repos/${owner}/${repo}/git/ref/heads/main`);
const headSha = ref.object.sha;
const headCommit = await call('GET', `/repos/${owner}/${repo}/git/commits/${headSha}`);

const tree = [];
for (const f of files) {
  const content = fs.readFileSync(f);
  const blob = await call('POST', `/repos/${owner}/${repo}/git/blobs`, { content: content.toString('base64'), encoding: 'base64' });
  tree.push({ path: f.replace(/\\/g, '/'), mode: '100644', type: 'blob', sha: blob.sha });
  console.log('blob', f, content.length);
}
const newTree = await call('POST', `/repos/${owner}/${repo}/git/trees`, { base_tree: headCommit.tree.sha, tree });
const commit = await call('POST', `/repos/${owner}/${repo}/git/commits`, { message: `push via api: ${files.join(', ')}`, tree: newTree.sha, parents: [headSha] });
await call('PATCH', `/repos/${owner}/${repo}/git/refs/heads/main`, { sha: commit.sha, force: false });
console.log('new head', commit.sha);
