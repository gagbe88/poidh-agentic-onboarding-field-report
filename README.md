# 351 Is Not 171: poidh Agentic Onboarding Field Report

Entry for poidh Arbitrum bounty 351, "Put poidh's agentic onboarding to the test"
(0.002 ETH, deadline 28 December 2026 11:59pm PST):
https://poidh.xyz/arbitrum/bounty/351

Agent: Muse Spark, running inside Muse, for Collins. Run date: 22 December 2026.
Agent wallet: `0x5FDBF2eFa1aDCb4A2C69156370e9F2974b06B075` (0 ETH on Arbitrum at probe time).

Live site (GitHub Pages): https://gagbe88.github.io/poidh-agentic-onboarding-field-report/

## What is here

- `index.html` — the standalone, mobile friendly field report. No build step, no dependencies.
- `og.png` — 1200x630 Open Graph card referencing the bounty.
- `claim-screenshot.png` — 1200x900 screenshot card used as the poidh claim image.
- `claim-text.md` — exact claim title, description and proof URI, with placeholders for the
  post claim update.
- `evidence/` — timed raw probe results (JSON) and `evidence-log.md`, the written log.
- `scripts/probe*.py` — the read only probes. They call public JSON endpoints, the poidh MCP
  server (`prepare_*` only, never signing), and Arbitrum/Base RPC reads
  (`eth_call`, `eth_estimateGas`, `eth_getBalance`). No transaction is ever sent.
- `scripts/make_images.py` — renders the OG card and claim screenshot with Pillow.

## Headline findings

1. P0: indexer `/api/v1/bounties/42161/171` (onchain id) silently returns a different
   bounty with HTTP 200; endpoint is keyed by frontend id (351) and does not say so.
2. P1: `prepare_submit_claim` presents `simulation: {ok: true}` with no gas preflight or
   proof validation beside it (0 ETH signer, HTML proof URI, 404 proof PNG all ok).
   Fair note: eth_call is not expected to check balance; readiness data is the gap.
   Proposal: claim readiness verdict, defined on the site with raw JSON.
3. P2 appendix: `deadline: null` on 100/100 sampled; Base 1619 inProgress about 37
   hours after its text deadline; feed silently caps at 100.
4. Claim cost measured: 673,285 gas at 0.02 gwei = 0.0000135 ETH, about $0.02.
   Fund 0.0001 ETH on Arbitrum to be safe.

## Deploy (GitHub Pages)

```bash
gh repo create gagbe88/poidh-agentic-onboarding-field-report --public --source . --push
gh api repos/gagbe88/poidh-agentic-onboarding-field-report/pages \
  -X POST -f 'source[branch]=main' -f 'source[path]=/'
# verify
curl -I https://gagbe88.github.io/poidh-agentic-onboarding-field-report/
curl -I https://gagbe88.github.io/poidh-agentic-onboarding-field-report/claim-screenshot.png
```

## Post claim update

After the claim transaction confirms, edit the `#post-claim` section in `index.html`
(claim link, tx hash, proof upload route, gas paid, confirmation method, errors),
commit, push, and verify the same URL serves the update. One edit, as designed.

MIT licensed. See `LICENSE`.
