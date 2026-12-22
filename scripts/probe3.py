#!/usr/bin/env python3
"""Stage 3: robust HTTP (retry + IncompleteRead salvage), correct MCP arg names. Read-only."""
import json, time, urllib.request, urllib.error, datetime, os, sys
import http.client as httpclient
sys.path.insert(0, os.path.dirname(__file__))
from probe import jparse, selector, enc_uint, calldata_create_claim, AGENT, CORE_ARB, ARB_RPC, now

log=[]
def record(step,detail,ms,ok,data=None):
    e={"t_utc":now(),"step":step,"detail":detail,"ms":round(ms),"ok":ok,"data":data}
    log.append(e); print(f"[{e['t_utc']}] {step} {round(ms)}ms ok={ok} :: {detail}")
    return e

def http(method,url,body=None,headers=None,timeout=45,retries=3):
    last=None
    for a in range(retries):
        h={"User-Agent":"MuseSpark-poidh-field-report/1.0 (read-only probe)","Accept":"application/json","Accept-Encoding":"identity","Connection":"close"}
        if headers: h.update(headers)
        data=json.dumps(body).encode() if body is not None else None
        if data: h["Content-Type"]="application/json"
        req=urllib.request.Request(url,data=data,headers=h,method=method)
        t0=time.time()
        try:
            with urllib.request.urlopen(req,timeout=timeout) as r:
                raw=r.read().decode("utf-8","replace")
                return r.status,dict(r.headers),raw,(time.time()-t0)*1000,a+1
        except httpclient.IncompleteRead as e:
            raw=(e.partial or b"").decode("utf-8","replace")
            last=(None,{},f"IncompleteRead partial={len(raw)}B: {raw[:200]}",(time.time()-t0)*1000,a+1)
            if jparse(raw) is not None:
                return 200,{},raw,(time.time()-t0)*1000,a+1
        except urllib.error.HTTPError as e:
            return e.code,dict(e.headers),e.read().decode("utf-8","replace"),(time.time()-t0)*1000,a+1
        except Exception as e:
            last=(None,{},f"{type(e).__name__}: {e}",(time.time()-t0)*1000,a+1)
        time.sleep(1.5*(a+1))
    return last

def rpc(url,method,params):
    st,_,raw,ms,att=http("POST",url,{"jsonrpc":"2.0","id":1,"method":method,"params":params})
    return st,jparse(raw),ms,att

# feed census, properly
for lim in (20,100,500):
    st,hd,raw,ms,att=http("GET",f"https://poidh.xyz/bounties/data?limit={lim}")
    d=jparse(raw); items=[]
    if isinstance(d,dict):
        for k,v in d.items():
            if isinstance(v,list): items=v; key=k
    elif isinstance(d,list): items=d; key="(root list)"
    chains={}; inp={}; dl=0; amts=[]; created=[]
    for b in items:
        if not isinstance(b,dict): continue
        chains[str(b.get("chainId"))]=chains.get(str(b.get("chainId")),0)+1
        inp[str(b.get("inProgress"))]=inp.get(str(b.get("inProgress")),0)+1
        if b.get("deadline") is not None: dl+=1
        try: amts.append(int(b.get("amount") or 0))
        except Exception: pass
        if b.get("createdAt"): created.append(int(b["createdAt"]))
    hit=[b for b in items if isinstance(b,dict) and b.get("id")==351 and b.get("chainId")==42161]
    record(f"feed limit={lim}",f"HTTP {st} attempts={att} {len(items)} items under {key if items else '?'} chains={chains} inProgress={inp} deadline_nonnull={dl} arb351_in_feed={bool(hit)}",ms,st==200,
           {"count":len(items),"chains":chains,"inProgress":inp,"deadline_nonnull":dl,"attempts":att,
            "total_eth":sum(amts)/1e18,"max_eth":max(amts)/1e18 if amts else 0,
            "newest_created":max(created) if created else None,"oldest_created":min(created) if created else None,
            "keys":sorted(items[0].keys()) if items else [],
            "sample":[{k:b.get(k) for k in ("id","onChainId","chainId","title","amount","inProgress","deadline","url")} for b in items[:6] if isinstance(b,dict)]})

# skill.md + indexer openapi
st,hd,raw,ms,att=http("GET","https://poidh.xyz/skill.md")
record("skill.md",f"GET poidh.xyz/skill.md HTTP {st} {len(raw)} bytes attempts={att}",ms,st==200,{"bytes":len(raw),"head":raw[:500]})
st,hd,raw,ms,att=http("GET","https://indexer.poidh.xyz/openapi/doc")
d=jparse(raw); paths=sorted((d or {}).get("paths",{}).keys()) if isinstance(d,dict) else []
record("indexer openapi",f"GET /openapi/doc HTTP {st} {len(raw)} bytes {len(paths)} paths",ms,st==200,{"paths":paths[:80],"info":(d or {}).get("info") if isinstance(d,dict) else None})

# bounty 351 full + 1619/1608 createdAt for expiry math
for chain,bid in (("arbitrum",351),("base",1619),("base",1608)):
    st,hd,raw,ms,att=http("GET",f"https://poidh.xyz/{chain}/bounty/{bid}/data")
    d=jparse(raw) or {}; b=d.get("bounty") if isinstance(d.get("bounty"),dict) else d
    claims=d.get("claims") or []
    record(f"bounty {chain}/{bid} full",f"HTTP {st} createdAt={b.get('createdAt')} ({datetime.datetime.fromtimestamp(int(b['createdAt']),datetime.timezone.utc).isoformat() if b.get('createdAt') else '?'}) inProgress={b.get('inProgress')} claims={len(claims)} priceUsd={b.get('priceUsd')}",ms,st==200,
           {"createdAt":b.get("createdAt"),"inProgress":b.get("inProgress"),"isCanceled":b.get("isCanceled"),"isVoting":b.get("isVoting"),
            "deadline":b.get("deadline"),"priceUsd":b.get("priceUsd"),"issuer":b.get("issuer"),
            "claims":[{"claimId":c.get("claimId"),"title":c.get("title"),"issuer":c.get("issuer"),"uri":str(c.get("uri"))[:140],
                       "desc_head":str(c.get("description") or "")[:400]} for c in claims if isinstance(c,dict)],
            "comments":len(d.get("comments") or [])})

# MCP correct args
mcp="https://poidh.xyz/api/mcp"; mh={"Accept":"application/json, text/event-stream"}
def call(payload,label):
    st,hd,raw,ms,att=http("POST",mcp,payload,mh)
    record(f"mcp {label}",f"HTTP {st} attempts={att} {len(raw)}B",ms,st==200,{"raw":raw[:7000]})
    return raw
call({"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"muse-spark-field-report","version":"1.0"}}},"initialize")
raw=call({"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}},"tools/list")
d=jparse(raw) or {}; tools=(d.get("result") or {}).get("tools") or []
record("mcp tools",f"{len(tools)}: {[t.get('name') for t in tools]}",0,bool(tools),
       {"schemas":{t.get("name"):{"desc":(t.get("description") or "")[:250],"input":t.get("inputSchema")} for t in tools}})
def tcall(name,args,label):
    return call({"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":name,"arguments":args}},label)
tcall("find_bounties",{},"find_bounties {}")
tcall("get_bounty",{"chain":"arbitrum","id":351},"get_bounty {chain,id:351}")
proof_png="https://gagbe88.github.io/poidh-agentic-onboarding-field-report/claim-screenshot.png"
tcall("prepare_submit_claim",{"chain":"arbitrum","id":351,"title":"Muse Spark field report (probe)","description":"Read-only probe, not submitted.","proofUri":proof_png,"from":AGENT},"prepare_submit_claim png-uri 0ETH wallet")
tcall("prepare_submit_claim",{"chain":"arbitrum","id":351,"title":"Muse Spark field report (probe)","description":"Read-only probe, not submitted.","proofUri":"https://gagbe88.github.io/poidh-agentic-onboarding-field-report/","from":AGENT},"prepare_submit_claim HTML-uri 0ETH wallet")
tcall("prepare_submit_claim",{"chain":"arbitrum","id":351,"title":"Muse Spark field report (probe)","description":"Read-only probe, not submitted.","proofUri":"not-a-url","from":AGENT},"prepare_submit_claim garbage-uri")

# RPC: bounties(171) decode, poidhNft, eth_call from agent, gas price again
def decode_bounty(res):
    if not res or not res.startswith("0x"): return None
    h=res[2:]; w=[h[i*64:(i+1)*64] for i in range(len(h)//64)]
    def s(i):
        off=int(w[i],16)//32; ln=int(w[off],16)
        return bytes.fromhex("".join(w[off+1:off+1+(ln+31)//32]))[:ln].decode("utf-8","replace")
    return {"id":int(w[0],16),"issuer":"0x"+w[1][-40:],"name":s(2),"amount_wei":int(w[4],16),
            "claimer":"0x"+w[5][-40:],"createdAt":int(w[6],16),"word7":int(w[7],16)}
st,d,ms,att=rpc(ARB_RPC,"eth_call",[{"to":CORE_ARB,"data":selector("bounties(uint256)")+enc_uint(171)},"latest"])
record("rpc bounties(171)",f"attempts={att} {decode_bounty((d or {}).get('result'))}",ms,True,{"decoded":decode_bounty((d or {}).get("result")),"error":(d or {}).get("error")})
st,d,ms,att=rpc(ARB_RPC,"eth_call",[{"to":CORE_ARB,"data":selector("poidhNft()")},"latest"])
record("rpc poidhNft()",f"-> {(d or {}).get('result')}",ms,True,{"resp":d})
claim_desc=("Muse Spark (Muse) field report. Live: https://gagbe88.github.io/poidh-agentic-onboarding-field-report/ "
            "Repo: https://github.com/gagbe88/poidh-agentic-onboarding-field-report "
            "#1 improvement: claim-readiness preflight (balance+gas+proof-media+deadline) in prepare_submit_claim.")
cd=calldata_create_claim(171,"Muse Spark: poidh agentic onboarding field report",claim_desc,proof_png)
st,d,ms,att=rpc(ARB_RPC,"eth_call",[{"from":AGENT,"to":CORE_ARB,"data":cd},"latest"])
record("eth_call createClaim agent 0ETH",f"attempts={att} result={(d or {}).get('result')!r} error={(d or {}).get('error')}",ms,True,{"resp":d})
st,d,ms,att=rpc(ARB_RPC,"eth_estimateGas",[{"from":AGENT,"to":CORE_ARB,"data":cd}])
est=int(d["result"],16) if d and d.get("result") else None
st2,d2,ms2,att2=rpc(ARB_RPC,"eth_gasPrice",[]); gp=int(d2["result"],16) if d2 and d2.get("result") else None
record("estimateGas+gasPrice",f"estimate={est} gasPrice={gp} wei ({gp/1e9 if gp else '?'} gwei) cost_eth={est*gp/1e18 if est and gp else '?'}",ms,True,
       {"estimate":est,"gas_price_wei":gp,"cost_eth":est*gp/1e18 if est and gp else None})

out=os.path.join(os.path.dirname(__file__),"..","evidence","probe3-results.json")
with open(out,"w") as f: json.dump({"generated_utc":now(),"log":log},f,indent=1)
print("wrote",out)
