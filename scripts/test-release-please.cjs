// Run with Release Please 17.6.0 on NODE_PATH. All GitHub reads are fixtures.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { Manifest, setLogger } = require('release-please');

const config = JSON.parse(fs.readFileSync('release-please-config.json', 'utf8'));
const branch = 'dev';
const lastSha = 'a'.repeat(40);
const nextSha = 'b'.repeat(40);
const cutoff = config['bootstrap-sha'];
setLogger({ info() {}, warn() {}, error() {}, debug() {} });

async function scenario({
  from, message, expected, target = branch, options = {}, verifyFiles = false,
}) {
  const branchConfig = target === branch
    ? { ...config, versioning: 'prerelease', 'prerelease-type': 'beta.1', ...options }
    : { ...config, ...options };
  const branchManifest = JSON.stringify({ '.': from });
  const bootstrapping = ['0.0.0', '1.2.0-beta.2'].includes(from);
  const sha = bootstrapping ? cutoff : lastSha;
  const tagName = bootstrapping ? '1.2.0b2' : `v${from}`;
  const released = { sha, tagName, name: tagName };
  const commits = [
    { sha: nextSha, message, files: ['src/resprint/cli.py'] },
    { sha, message: 'chore: prepare development', files: [] },
    { sha: 'c'.repeat(40), message: 'feat: old history must stay outside', files: [] },
  ];
  const github = {
    repository: { owner: 'nico97118', repo: 'ReSprint' },
    async getFileJson(path, ref) {
      return JSON.parse((await this.getFileContentsOnBranch(path, ref)).parsedContent);
    },
    async findFilesByFilenameAndRef() { return []; },
    async getFileContentsOnBranch(path, ref) {
      assert.equal(ref, target);
      let content;
      if (path === 'release-please-config.json') content = JSON.stringify(branchConfig);
      else if (path === '.release-please-manifest.json') content = branchManifest;
      else content = fs.readFileSync(path, 'utf8');
      return { parsedContent: content };
    },
    async *releaseIterator() { yield released; },
    async *tagIterator() { yield { name: tagName, sha }; },
    async *mergeCommitIterator(ref) {
      assert.equal(ref, target);
      yield* commits;
    },
  };
  const manifest = await Manifest.fromManifest(github, target);
  const candidates = await manifest.buildPullRequests();
  if (!expected) {
    assert.equal(candidates.length, 0);
    return;
  }
  assert.equal(candidates.length, 1);
  const [pr] = candidates;
  assert.equal(pr.version.toString(), expected);
  assert.match(pr.headRefName.toString(), /^release-please--branches--/);
  assert.match(pr.title.toString(), /^chore(\([\w./-]+\))?: \S/);
  assert.doesNotMatch(pr.body.toString(), /old history/);
  const update = pr.updates.find(update => update.path === '.release-please-manifest.json');
  assert.deepEqual(JSON.parse(update.updater.updateContent(branchManifest)), { '.': expected });

  github.pullRequestIterator = async function* (ref) {
    assert.equal(ref, target);
    yield {
      sha: nextSha, number: 42, baseBranchName: target,
      headBranchName: pr.headRefName.toString(), title: pr.title.toString(),
      body: pr.body.toString(), labels: ['autorelease: pending'],
    };
  };
  const [release] = await manifest.buildReleases();
  assert.equal(release.sha, nextSha);
  assert.equal(release.tag.toString(), `v${expected}`);
  assert.equal(release.prerelease, expected.includes('-'));
  assert.equal(release.draft, true);

  if (verifyFiles) {
    for (const file of ['pyproject.toml', 'uv.lock']) {
      const original = fs.readFileSync(file, 'utf8');
      const updater = pr.updates.find(update => update.path === file).updater;
      const updated = updater.updateContent(original);
      assert.equal(updated, original.replace(
        /(name = "resprint"\nversion = ")[^"]+/,
        `$1${expected}`,
      ));
    }
  }
  console.log(`${target}: ${from} -> ${expected} (${pr.title})`);
}

async function main() {
  const stable = { from: '1.3.0', options: { versioning: 'default' } };
  await scenario({ from: '0.0.0', message: 'fix: fix a regression\n\nRelease-As: 1.3.0-beta.1', expected: '1.3.0-beta.1', verifyFiles: true });
  await scenario({ ...stable, message: 'fix: fix a regression', expected: '1.3.1' });
  await scenario({ ...stable, message: 'feat: add a feature', expected: '1.4.0' });
  await scenario({ ...stable, message: 'refactor!: remove an interface', expected: '2.0.0' });
  await scenario({ ...stable, message: 'docs: document usage\n\nBREAKING CHANGE: remove an interface', expected: '2.0.0' });
  await scenario({ ...stable, message: 'docs: document usage', expected: '1.3.1' });
  await scenario({ ...stable, message: 'perf: reduce latency', expected: '1.3.1' });
  await scenario({ ...stable, message: 'ci: improve automation' });
  await scenario({ from: '0.0.0', message: 'docs: begin the alpha cycle\n\nRelease-As: 1.3.0-alpha.1', expected: '1.3.0-alpha.1' });
  await scenario({ from: '1.3.0-alpha.1', message: 'fix: fix alpha regression', expected: '1.3.0-alpha.2' });
  await scenario({ from: '1.3.0-beta.1', message: 'fix: fix beta regression', expected: '1.3.0-beta.2' });
  await scenario({ from: '1.3.0-beta.2', message: 'docs: update release notes\n\nRelease-As: 1.3.0-rc.1', expected: '1.3.0-rc.1' });
  await scenario({ from: '1.3.0-rc.1', message: 'docs: update release notes\n\nRelease-As: 1.3.0', expected: '1.3.0' });
  await scenario({ from: '1.2.0-beta.2', target: 'release/1.2', message: 'docs: document 1.2 maintenance\n\nRelease-As: 1.2.0', expected: '1.2.0', verifyFiles: true });
  await scenario({ from: '1.2.0', target: 'release/1.2', message: 'fix: backport compatibility', expected: '1.2.1', verifyFiles: true });
  await scenario({ from: '1.3.0', target: 'release/1.3', options: { versioning: 'always-bump-patch' }, message: 'feat: backport compatibility', expected: '1.3.1' });
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
