const { writeFileSync } = require('node:fs');
const { GitHub, Manifest } = require('release-please');

async function main() {
  const { BRANCH, RELEASE_SHA, TAG, GITHUB_REPOSITORY, GH_TOKEN } = process.env;
  const [owner, repo] = GITHUB_REPOSITORY.split('/');
  const github = await GitHub.create({ owner, repo, token: GH_TOKEN });
  const manifest = await Manifest.fromManifest(github, BRANCH);
  const candidates = await manifest.buildReleases();
  if (candidates.length !== 1) {
    throw new Error('Expected exactly one merged release PR with a pending release.');
  }
  const [candidate] = candidates;
  if (candidate.sha !== RELEASE_SHA || candidate.tag.toString() !== TAG) {
    throw new Error('The merged release PR does not match the qualified commit and version.');
  }
  if (!candidate.draft || Boolean(candidate.prerelease) !== TAG.includes('-')) {
    throw new Error('Release Please draft or prerelease settings do not match the candidate.');
  }
  writeFileSync('release-notes.md', candidate.notes);
  writeFileSync(
    process.env.GITHUB_OUTPUT,
    `pr=${candidate.pullRequest.number}\n`,
    { flag: 'a' },
  );
}

main().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
