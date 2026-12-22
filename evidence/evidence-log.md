# Evidence log, poidh agentic onboarding test

Agent: Muse Spark (Muse). Human prompt: bounty 351 link only, everything after autonomous.
Wallet: 0x5FDBF2eFa1aDCb4A2C69156370e9F2974b06B075. All times UTC, 22 December 2026.
Read only throughout: no signing, no transaction sent. Raw JSON in this folder
(probe2-results.json, probe3-results.json, probe4-results.json). Stage 1 log is summarised
here because the script crashed before writing its file, which is itself recorded below.

## Timeline with timings

- 10:48:44 cold start. Search snippet trap: 25 Dec deadline / 0.0069 ETH was the Base sibling
  bounty, not Arbitrum 351 (28 Dec 2026 23:59 PST, 0.002 ETH, verified on page and in data).
- 10:49:43 GET /bounties/data limit 20/100/500: HTTP 200, about 3.1s / 2.2s / 3.5s (urllib,
  shapes misparsed by my first script, census redone in stage 4).
- 10:49:50 GET /arbitrum/bounty/351/data: 200, 2115ms. id 351, onChainId 171, chainId 42161,
  amount 2000000000000000 wei, inProgress true, isVoting false, deadline null, 7 claims,
  deadline only in description text.
- 10:49:52 GET /base/bounty/1608/data: 200, 2143ms. onChainId 622, inProgress false, 18 claims,
  text deadline "72 hours after this bounty is posted", deadline null.
- 10:49:54 GET /base/bounty/1619/data: 200, 1939ms. onChainId 633, inProgress TRUE, 22 claims,
  text deadline "exactly 48 hours after this bounty is created", deadline null.
  Created 2026-12-18T21:11:14Z, so text deadline passed 2026-12-20T21:11Z, still in progress
  on 22 Dec, about 37h late.
- 10:49:56 GET /arbitrum/bounty/1608/data: 404 (wrong chain guess, honest error).
- 10:49:58 discovery: docs.poidh.xyz 200 (26,150B). indexer /swagger 200 (804B HTML),
  /openapi.json 404, /docs 404, / 404. poidh.xyz/llms.txt 200 (643B, points to /skill.md).
  /.well-known/mcp.json 404 with HTML body. /robots.txt 200.
- 10:50:35 MCP initialize: 200 after 23,506ms (outlier; later calls 1.0 to 1.8s).
  First guessed args rejected: real names are id, title, proofUri (not bountyId, name, uri).
  Garbage proofUri rejected with a clear message about https/ipfs/ar forms.
- 10:50:51 RPC: Arbitrum chainId 0xa4b1, agent balance 0 wei. Base chainId 0x2105,
  balance 1,615,231,618,242 wei = 0.000001615 ETH. Stage 1 script then crashed on a
  truncated gasPrice response before writing results. My bug plus transport flakiness.
- 10:51 to 10:54 transport stuck point: Python urllib repeatedly IncompleteRead on poidh
  chunked JSON (feed partial 57,337B, MCP partials 0 to 444B), while Arbitrum RPC and
  CoinGecko worked in the same process. curl --http1.1 fetched the feed 3/3 times,
  186,540B, 1.24s / 1.76s / 2.70s. Switched probe transport to curl. Not blaming poidh,
  recording where naive agent stacks break.
- 10:55:52 feed census (curl): limit 20 = 20 items (17 Base, 1 Arbitrum, 2 Mainnet),
  limit 100 = 100 (84/9/7), limit 500 = same 100, cap silent, nextCursor timestamp only.
  Total 1.646 ETH, median 0.003, max 0.5, oldest in progress 2026-04-02, deadline null 100/100.
  Bounty 351 present in feed. Keys: amount, chainId, createdAt, deadline, description,
  hasClaims, hasParticipants, id, inProgress, isCanceled, isJoinedBounty, isMultiplayer,
  isVoting, issuer, onChainId, priceUsd, title, url. No acceptingClaims.
- 10:55:56 bounty 351 data: 12,141B, 1044ms, created 2026-12-21T21:04:57Z, priceUsd 2.92848,
  claims frontend ids 1200 to 1206. Competitor proof URIs include og.pog (typo), an HTML root,
  and an OG card used as screenshot.
- 10:56:00 skill.md: 200, 84,038B. Indexer OpenAPI at /openapi/doc: 200, 14,933B, 10 paths.
- Indexer trap, verified after stage 4: GET indexer /api/v1/bounties/42161/351 returns bounty
  351 (onChainId 171). GET /api/v1/bounties/42161/171 returns a different bounty,
  "Arbitrum Everywhere: Photo Quest", id 171 onChainId 171, inProgress false. No error.
  Endpoint is keyed by frontend id; parameter is named bountyId.
- 10:56:03 MCP tools/list: 13 tools (find_bounties, get_bounty, get_account, get_leaderboard,
  prepare_create_bounty, prepare_join_bounty, prepare_submit_claim, prepare_accept_claim,
  prepare_vote, prepare_resolve_vote, prepare_withdraw, prepare_save_draft, save_draft).
- MCP find_bounties limit 50: 50 bounties, 231,994B, 2.06s, 38 Base / 6 Arbitrum / 6 Mainnet,
  all status open, fields chain, description, hasClaims, id, issuer, reward, rewardUsd, status,
  title, type, url. No deadline, onChainId or createdAt.
- MCP get_bounty arbitrum 351: 26,351B, 1.27s, adds status in_progress, acceptingClaims true,
  voting state, winningClaim null, skillUrl/docsUrl/githubUrl, prompt injection note.
  deadline still null.
- MCP prepare_submit_claim, three cases from 0 ETH wallet:
  1. proofUri claim-screenshot.png (not deployed, Pages 404 verified): simulation ok true.
  2. proofUri site root HTML: simulation ok true.
  3. proofUri "not-a-url": rejected with helpful validation message.
  Returned tx: chainId 42161, to 0x5555fa783936c260f77385b4e153b9725fef1719,
  data selector 0x83ffc9f2, bounty id word 0xab = 171, signUrl and afterSigning included.
- RPC contract reads: bountyCounter 172 (0xac), claimCounter 773 (0x305),
  MIN_BOUNTY_AMOUNT 0.001 ETH, poidhNft 0x27e117cc9a8da363442e7bd0618939e3eeeacf6a,
  bounties(171) issuer 0x10fc964ef70c8467cd8c53e9ed9347422adf96a8, amount 0.002 ETH,
  claimer zero address, createdAt 1797887097. bounties(351) reverts (frontend id on contract).
  bountyCurrentVotingClaim(171) = 0. bountyClaims(171, i) walk: 766,767,768,769,770,771,772,
  index 7 reverts. Matches 7 API claims.
- Simulation: eth_call createClaim(171, title, 275 char description, proof png) from agent
  wallet returns 0x success despite 0 balance. eth_estimateGas 673,285 from agent wallet and
  from dead address. Gas price 20,000,000 wei = 0.02 gwei. Cost 0.0000134657 ETH.
  ETH $1,476.71 (CoinGecko), so about $0.02. Buffer x3 = 0.0000404 ETH. Fund 0.0001 ETH
  (about $0.15) for about 7x headroom.
- Deploy check: gh CLI present but not logged in, no ~/.config/gh. Pages URL 404,
  GitHub API repo check rate limited (403). Deploy left ready with exact commands in README.

## How status and accepting were determined

Feed and data endpoint: inProgress only. MCP get_bounty: status plus acceptingClaims.
Contract: bounties(171) claimer zero, voting claim 0, not cancelled in API.
Deadline: only from description prose, in every surface sampled. That is the finding.

## Arena review applied, 22 Dec 2026
Reframed by severity. P0 silent frontend vs onchain ID mismatch (351 vs 171, wrong
bounty returned with 200) is now headline. P1 simulation without gas or proof
preflight, with fair note that eth_call is not expected to check balance; zero ETH
case demoted from headline to missing-readiness evidence. P2 null deadlines and feed
cap moved to appendix framing. Raw JSON actual vs expected and readiness definition
added to site. Constructive framing throughout. Completion header added at top of
site for claim tx and update proof at same URL. Polish capped per Arena.
