#!/usr/bin/env python3
"""Stage 2: fix shapes stage 1 got wrong, capture raw bodies. Read-only."""
import json, time, urllib.request, urllib.error, datetime, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from probe import http, jparse, rpc, record, log, AGENT, CORE_ARB, ARB_RPC, selector, enc_uint, calldata_create_claim, now

# feed raw shape
st,hd,raw,ms=http("GET","https://poidh.xyz/bounties/data?limit=100")
d=jparse(raw)
record("feed raw shape",f"HTTP {st} type={type(d).__name__} keys={sorted(d.keys()) if isinstance(d,dict) else len(d or [])} bytes={len(raw)}",ms,True,
       {"head":raw[:1500]})
items=[]
if isinstance(d,dict):
    for k,v in d.items():
        if isinstance(v,list): items=v; record("feed list key",f"list under key {k!r}: {len(v)} items",0,True,{"key":k,"count":len(v)})
chains={}; statuses={}; deadlines=0; amounts=[]
for b in items:
    if not isinstance(b,dict): continue
    chains[str(b.get("chainId"))]=chains.get(str(b.get("chainId")),0)+1
    statuses[str(b.get("inProgress"))]=statuses.get(str(b.get("inProgress")),0)+1
    if b.get("deadline") is not None: deadlines+=1
    try: amounts.append(int(b.get("amount") or 0))
    except Exception: pass
record("feed census",f"{len(items)} bounties chains={chains} inProgress={statuses} non-null deadline={deadlines} total_wei={sum(amounts)} max_eth={max(amounts)/1e18 if amounts else 0}",0,True,
       {"count":len(items),"chains":chains,"inProgress":statuses,"deadline_nonnull":deadlines,
        "sample":[{k:b.get(k) for k in ("id","onChainId","chainId","title","amount","inProgress","deadline","createdAt","url")} for b in items[:8] if isinstance(b,dict)],
        "keys":sorted(items[0].keys()) if items else []})
# is 351 in feed? search text
st,hd,raw,ms=http("GET","https://poidh.xyz/bounties/data?limit=500")
d=jparse(raw); items500=[]
if isinstance(d,dict):
    for v in d.values():
        if isinstance(v,list): items500=v
hit=[b for b in items500 if isinstance(b,dict) and b.get("id")==351 and b.get("chainId")==42161]
record("feed limit=500 census",f"{len(items500)} items; arbitrum/351 present={bool(hit)}",ms,True,{"count":len(items500),"hit":hit[:1]})

# llms.txt + swagger spec url
for url in ("https://poidh.xyz/llms.txt","https://indexer.poidh.xyz/swagger"):
    st,hd,raw,ms=http("GET",url)
    record("discovery body",f"GET {url} HTTP {st}",ms,True,{"url":url,"body":raw[:2500]})

# MCP raw
mcp="https://poidh.xyz/api/mcp"; mh={"Accept":"application/json, text/event-stream"}
def mcp_raw(payload,label,timeout=60):
    st,hd,raw,ms=http("POST",mcp,payload,mh,timeout=timeout)
    record(f"mcp {label}",f"HTTP {st} {len(raw)} bytes ctype={hd.get('Content-Type')}",ms,st==200,
           {"status":st,"raw_head":raw[:5000]})
    return st,raw
mcp_raw({"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"muse-spark-field-report","version":"1.0"}}},"initialize (retry, timed)")
st,raw=mcp_raw({"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}},"tools/list raw")
d=jparse(raw) or {}; tools=(d.get("result") or {}).get("tools") or []
record("mcp tools parsed",f"{len(tools)} tools {[t.get('name') for t in tools]}",0,bool(tools),
       {"schemas":{t.get("name"):t.get("inputSchema") for t in tools}})
def call(name,args,label):
    return mcp_raw({"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":name,"arguments":args}},label)
call("find_bounties",{},"find_bounties {}")
call("get_bounty",{"chain":"arbitrum","bountyId":351},"get_bounty arbitrum/351")
proof_png="https://gagbe88.github.io/poidh-agentic-onboarding-field-report/claim-screenshot.png"
call("prepare_submit_claim",{"chain":"arbitrum","bountyId":351,"name":"Muse Spark field report (probe)","description":"Read-only probe, not submitted.","uri":proof_png,"from":AGENT},"prepare_submit_claim png 0ETH")
call("prepare_submit_claim",{"chain":"arbitrum","bountyId":351,"name":"Muse Spark field report (probe)","description":"Read-only probe, not submitted.","uri":"https://gagbe88.github.io/poidh-agentic-onboarding-field-report/","from":AGENT},"prepare_submit_claim HTML uri")

# RPC retry with raw
for attempt in range(3):
    st,d,ms=rpc(ARB_RPC,"eth_gasPrice",[])
    record(f"rpc gasPrice attempt{attempt+1}",f"HTTP {st} -> {d}",ms,bool(d and d.get("result")),{"resp":d})
    if d and d.get("result"): gp=int(d["result"],16); break
    time.sleep(2)
else: gp=None
st,d,ms=rpc(ARB_RPC,"eth_blockNumber",[]); record("rpc block",f"{d}",ms,True,{"resp":d})
for sig in ("bountyCounter()","poidhNft()","MIN_BOUNTY_AMOUNT()","claimCounter()"):
    st,d,ms=rpc(ARB_RPC,"eth_call",[{"to":CORE_ARB,"data":selector(sig)},"latest"])
    record(f"rpc {sig}",f"-> {(d or {}).get('result')} err={(d or {}).get('error')}",ms,True,{"resp":d})
def decode_bounty(res):
    if not res or not res.startswith("0x"): return None
    h=res[2:]; w=[h[i*64:(i+1)*64] for i in range(len(h)//64)]
    def s(off_word):
        off=int(w[off_word],16)//32; ln=int(w[off],16)
        return bytes.fromhex("".join(w[off+1:off+1+(ln+31)//32]))[:ln].decode("utf-8","replace")
    try:
        return {"id":int(w[0],16),"issuer":"0x"+w[1][-40:],"name":s(2),"desc_head":s(3)[:200],
                "amount_wei":int(w[4],16),"claimer":"0x"+w[5][-40:],"createdAt":int(w[6],16),"round_or_joined":int(w[7],16)}
    except Exception as e: return {"decode_error":str(e),"words":[x[-16:] for x in w[:8]]}
for bid in (171,351):
    st,d,ms=rpc(ARB_RPC,"eth_call",[{"to":CORE_ARB,"data":selector("bounties(uint256)")+enc_uint(bid)},"latest"])
    dec=decode_bounty((d or {}).get("result"))
    record(f"rpc bounties({bid})",f"{dec}",ms,True,{"decoded":dec,"error":(d or {}).get("error")})
st,d,ms=rpc(ARB_RPC,"eth_call",[{"to":CORE_ARB,"data":selector("bountyCurrentVotingClaim(uint256)")+enc_uint(171)},"latest"])
record("rpc votingClaim(171)",f"-> {(d or {}).get('result')}",ms,True,{"resp":d})
# walk bountyClaims(171,i) until boundary (cap 20)
claim_ids=[]
for i in range(20):
    st,d,ms=rpc(ARB_RPC,"eth_call",[{"to":CORE_ARB,"data":selector("bountyClaims(uint256,uint256)")+enc_uint(171)+enc_uint(i)},"latest"])
    if d and d.get("result"): claim_ids.append(int(d["result"],16))
    else:
        record("rpc bountyClaims boundary",f"index {i} error={(d or {}).get('error')}",ms,True,{"index":i,"error":(d or {}).get("error")}); break
record("rpc bountyClaims(171) walk",f"onchain claim ids={claim_ids}",0,True,{"claim_ids":claim_ids})

claim_desc=("Muse Spark (Muse) field report. Live: https://gagbe88.github.io/poidh-agentic-onboarding-field-report/ "
            "Repo: https://github.com/gagbe88/poidh-agentic-onboarding-field-report "
            "#1 improvement: claim-readiness preflight (balance+gas+proof-media+deadline) in prepare_submit_claim.")
cd=calldata_create_claim(171,"Muse Spark: poidh agentic onboarding field report",claim_desc,proof_png)
record("calldata",f"createClaim(171) {len(cd)//2-1} bytes selector {cd[:10]} desc {len(claim_desc)} chars",0,True,{"selector":cd[:10],"bytes":len(cd)//2-1})
for sender,label in ((AGENT,"agent 0-ETH"),("0x000000000000000000000000000000000000dEaD","dead addr")):
    st,d,ms=rpc(ARB_RPC,"eth_call",[{"from":sender,"to":CORE_ARB,"data":cd},"latest"])
    record(f"eth_call createClaim {label}",f"result={(d or {}).get('result')} error={(d or {}).get('error')}",ms,True,{"from":sender,"resp":d})
    st,d,ms=rpc(ARB_RPC,"eth_estimateGas",[{"from":sender,"to":CORE_ARB,"data":cd}])
    est=int(d["result"],16) if d and d.get("result") else None
    record(f"estimateGas createClaim {label}",f"estimate={est} error={(d or {}).get('error')}",ms,est is not None,
           {"from":sender,"estimate_gas":est,"error":(d or {}).get("error"),
            "cost_eth":(est*gp/1e18 if est and gp else None),"gas_price_wei":gp})
st,hd,raw,ms=http("GET","https://api.coingecko.com/api/v3/simple/price?ids=ethereum&vs_currencies=usd")
record("eth price coingecko",f"HTTP {st} {raw[:200]}",ms,st==200,{"body":raw[:300]})

out=os.path.join(os.path.dirname(__file__),"..","evidence","probe2-results.json")
with open(out,"w") as f: json.dump({"generated_utc":now(),"log":log},f,indent=1)
print("wrote",out)
