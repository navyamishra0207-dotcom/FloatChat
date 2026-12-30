# Setup: GitHub Actions and AWS Amplify

GitHub Actions tests the code, builds the `floatchat-ml` image and refreshes the data. AWS Amplify Hosting
serves the web app. Nothing else runs in AWS.

## GitHub (repository owner)

1. **Actions**: Settings, Actions, General. Allow actions and reusable workflows.
2. **Token permissions**: same page, Workflow permissions. Choose "Read and write permissions" so the
   scheduled data job can commit.
3. Merge the branch that adds `.github/workflows/ci.yml`, then open the Actions tab and check the `ci` run.
4. **Image**: after a green run on `main`, open the profile's Packages tab, then `floatchat-ml`, then
   Package settings. Connect it to this repository and set its visibility.
5. **Branch protection** (optional): Settings, Branches. Require `test-ml` and `test-llm` on `main`.

This repository uses SHA-256 object ids. Workflows need `actions/checkout@v6` (6.0.3 or later); older
versions fail with `couldn't find remote ref`. Other tools may not support SHA-256 repositories either.

## How the pieces fit

- `web/` is the Next.js app. It is deployed with the Amplify Gen 3 CLI (`aws amplifygen3`) from `web/`, using
  `web/amplify.jsonc`. The CLI uploads the source, so Amplify does not need to clone this SHA-256 repository.
- `.github/workflows/data.yml` runs weekly, loads the years in the `DATA_YEARS` repository variable (default `2019` to `2025`; the first run takes a few hours, later runs only fetch new files),
  runs `floatchat-ml/export.py`, and commits `web/data/`. Redeploy to publish new data (see below).
- The language-model key (NVIDIA, OpenAI-compatible API) is an Amplify secret named `NVIDIA_API_KEY`, read from `process.env` on the server. Set it with
  `aws amplifygen3 var set NVIDIA_API_KEY --secret --env preview` (hidden prompt; never paste it into chat or Git).
  Without it the site shows the figures only.
- Access control is on for `preview` and `production`. Visitors sign in with IAM Identity Center and must be in the
  `floatchat-users` group.

### Deploy and manage (run in `web/`, region `ap-south-1`)

```text
aws amplifygen3 deploy                 # preview
aws amplifygen3 deploy --env production
aws amplifygen3 app delete --app floatchat --yes   # removes the app and all environments
```

Amplify's Next.js adapter is `@aws-amplifygen3/adapter-nextjs`; `web/` uses Next.js 15.

## AWS (account owner)

1. Use a personal account. Note the region, for example `ap-south-1`.
2. Billing, Budgets: create a zero-spend budget with an email alert.
3. Amplify Gen 3 is created from `web/` with `aws amplifygen3 create --name floatchat`. Connecting GitHub is optional.
4. Give the agent below an AWS CLI profile. Do not paste keys into a chat.

## Free tier

- Server rendering: 500,000 requests and 100 GB-hours a month at no cost.
- Accounts created from 15 July 2025 get credits instead of the older 12 month allowance, and the free plan
  ends after 6 months.
- Check current build, storage and transfer limits on https://aws.amazon.com/amplify/pricing/ first.

## Agent prompt

```text
Set up AWS Amplify Hosting for this repository so it serves a FloatChat web app. Stay inside the free tier.

Read first: README.md, docs/SETUP.md, floatchat-ml/service.py, floatchat-llm/src/argo_connector.py.

Constraints
- AWS: Amplify Hosting only. No Lambda of your own, S3, ECS, EC2, App Runner, RDS or Cognito. The one
  exception is a standard SSM Parameter Store SecureString for the Gemini key and the IAM role to read it.
- No Streamlit. No Python at request time.
- Use AWS profile <PROFILE> in region <REGION>. Never print or commit a key or token.
- Work on a branch and open a pull request. Do not merge or push to main.
- Ask me before creating any AWS resource, listing each one and whether it can cost money.
- Look up current Amplify and Next.js documentation before writing configuration.

Before building
- This repository uses SHA-256 object ids. First confirm that Amplify Hosting can clone and build it. If it
  cannot, stop and tell me; do not convert or recreate the repository.

Build
1. web/: a Next.js app with TypeScript. One chat page for anomaly, data status and statistics questions
   about the areas and years that are loaded. Refuse other questions and say why.
2. floatchat-ml/export.py: write small JSON files to web/data/ by calling the functions in service.py
   (anomalies per area and year for both detectors, monthly statistics at standard depths, data status).
   Keep the total under 5 MB. Add a test.
3. .github/workflows/data.yml: weekly and on demand. Run backfill.py, ml_interface.py, model.py and
   export.py, then commit web/data/ if it changed.
4. A server route that picks the matching data, asks Gemini to explain it, and rejects any reply with a
   number or profile id that is not in that data, as argo_connector.py does. Show the figures without prose
   when Gemini is unavailable. Read the key from Parameter Store at run time using an SSR compute role, not
   from an Amplify environment variable. Limit question length and requests per minute.
5. amplify.yml at the repository root for a monorepo with appRoot web, and set AMPLIFY_MONOREPO_APP_ROOT=web.
6. Turn on Amplify access control (password) for the branch so strangers cannot spend the Gemini quota.
7. Show anomalies as unverified flags. State that the rule detector misses almost all bad temperature
   readings.

Done when
- Tests pass, the Amplify build is green, the URL asks for a password, and three questions return numbers
  that match web/data/.
- You report what you created, what it can cost, and how to delete it.
```
