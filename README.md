# STU Demo Hub

A static collection of community demos. Serve this directory
over HTTP and open `index.html`; there is no package installation or build step.
The collection is loaded from `catalog/demos.json`.

The visual direction is inspired by the public [FormSG landing page](https://form.gov.sg/):
pale blue surfaces, indigo actions, generous spacing, and clear typography.
STU branding, copy, and artwork are original; the hub is not affiliated with FormSG
or the Singapore Government.

## Add or edit a project

Select **Add project** to register an existing GitHub repository, or **Edit project**
on a card to propose changes using its current details. Neither action uploads
source files, creates a repository, or immediately changes the collection.

Enter the name, description, repository URL, optional HTTPS video URL, solution
area, comma-separated tags, and owner or team. Review the proposal, then select
**Continue on GitHub**. Sign in if necessary, check the prefilled issue, and submit
it on GitHub. Opening the link alone does not submit anything. A maintainer must
review and approve the issue before it is applied to the catalog.

The shared form checks required fields, URL syntax, supported solution areas,
field limits, and duplicate names/repositories. It does not verify repository
existence, ownership, or a contributor's identity. Drafts are held only in this
page's memory, separately for additions and each edited project; Cancel or Escape
preserves them until a reload. Do not enter credentials or secrets.

Edits carry the original catalog `id` even when the name or repository changes.
The approval processor updates that exact entry in place instead of adding a
duplicate, preserving other entries and existing extra properties. Missing,
unknown, or ambiguous IDs and collisions with another project are rejected.
Existing seven-field new-project issues remain supported.

The handoff uses GitHub's documented [custom issue-form text-field prefills](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/creating-an-issue#creating-an-issue-from-a-url-query):
query keys match the YAML field IDs in
`.github/ISSUE_TEMPLATE/submit-demo.yml`, including `submission-type` and
`original-demo-id`. It does not use `body=` to fill a YAML form or depend on a
contributor having permission to set labels through a URL. The template supplies
the `demo-submission` label. The solution area is deliberately a text input in
GitHub's template so it can be prefilled using this supported mechanism.

### Maintainer setup and approval

Enable GitHub Issues and Actions and create the `demo-submission` and `approved`
labels. Publish `index.html`, the issue template, the approval workflow, and
`.github/scripts/update_demo_catalog.py` together to the repository's default
branch. The template and workflow declare website submission contract version 2;
keep their field IDs/headings aligned with the website and processor.

On opening the form, a read-only public GitHub API check verifies Issues,
the matching template/workflow, and both labels. A missing deployment or setup
item, network failure, timeout, or rate limit is shown explicitly; the GitHub
handoff stays disabled rather than sending an edit through an incompatible flow.
You can still prepare, review, and copy details. Use **Recheck GitHub setup**
after configuration changes. This check shares the unauthenticated API allowance
described below and does not prove that an approval workflow has run successfully.

Review the issue and its original ID, ensure `demo-submission` is present, then
apply `approved`. Applying `approved` triggers
`.github/workflows/add-approved-demo.yml`, which validates the issue body and
commits the catalog change. The workflow token and branch protection must permit
that commit. Invalid submissions fail explicitly in the Actions logs without
writing a catalog change. Correct the issue and remove/reapply `approved` to
retry. Deploy the changed catalog through the site's usual hosting process;
a static local checkout does not automatically pull changes from GitHub.

### Approval processor tests

With Python 3 available, run `python3 -B -m unittest discover -s tests -v`.
The standard-library tests cover compatible additions, stable-ID updates,
duplicate checks, invalid targets/fields, and safe catalog writes.

## Repository dates

Each card retrieves the linked public GitHub repository's `updated_at` value from
`https://api.github.com/repos/{owner}/{repo}` and displays it in Singapore time.
This is the repository's metadata update timestamp, not necessarily its latest
commit or push, and never the catalogue file's modification date.

Successful lookups are cached in the browser for one hour and deduplicated by
repository. No GitHub token is embedded or required. GitHub's unauthenticated API
normally allows 60 requests per hour per IP address; a shared network can exhaust
that allowance. Rate limits are shown explicitly. Private, removed, inaccessible,
non-GitHub repositories and failed lookups show an unavailable date rather than
a substitute timestamp. Repository and video links remain usable independently
of date lookups. The date tooltip identifies the source and last check time.