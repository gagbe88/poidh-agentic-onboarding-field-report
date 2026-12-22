#!/usr/bin/env python3
"""Stage 4: curl transport (urllib truncates chunked poidh responses in this VM). Read-only."""
import json, subprocess, time, datetime, os, sys, re
sys.path.insert(0, os.path.dirname(__file__))
from probe import jparse, AGENT, now
log=[]
def record(step,detail,ms,ok,data=None):
    e={"t_utc":now(),"step":step,"detail":detail,"ms":round(ms),"ok":ok,"data":data}
    log.append(e); print(f"[{e['t_utc']}] {step} {round(ms)}ms ok={ok} :: {detail}"); return e
def curl(method,url,body=None,headers=None):
    cmd=["curl","-sS","--http1.1","-w","\n__HTTP__%{http_code}__%{size_download}","-X",method,url,
         "-H","User-Agent: MuseSpark-poidh-field-report/1.0 (read-only probe)"]
    if headers:
        for k,v in headers.items(): cmd+=["-H",f"{k}: {v}"]
    if body is not None: cmd+=["-H","Content-Type: application/json","--data-binary",json.dumps(body)]
    t0=time.time()
    p=subprocess.run(cmd,capture_output=True,text=True,timeout=90)
    ms=(time.time()-t0)*1000
    out=p.stdout; m=re.search(r"\n__HTTP__(\d+)__(\d+)$",out)
    status=int(m.group(1)) if m else None
    raw=out[:m.start()] if m else out
    return status,raw,ms,p.stderr.strip()

for lim in (20,100,500):
    st,raw,ms,err=curl("GET",f"https://poidh.xyz/bounties/data?limit={lim}")
    d=jparse(raw) or {}; items=d.get("items") or []
    chains={}; inp={}; dl=0; amts=[]; created=[]
    for b in items:
        chains[str(b.get("chainId"))]=chains.get(str(b.get("chainId")),0)+1
        inp[str(b.get("inProgress"))]=inp.get(str(b.get("inProgress")),0)+1
        if b.get("deadline") is not None: dl+=1
        amts.append(int(b.get("amount") or 0)); created.append(int(b.get("createdAt") or 0))
    hit=[b for b in items if b.get("id")==351 and b.get("chainId")==42161]
    record(f"feed limit={lim}",f"HTTP {st} {len(raw)}B {len(items)} items chains={chains} inProgress={inp} deadline_nonnull={dl} nextCursor={str(d.get('nextCursor'))[:40]} arb351={bool(hit)}",ms,st==200,
           {"count":len(items),"chains":chains,"inProgress":inp,"deadline_nonnull":dl,"nextCursor":d.get("nextCursor"),
            "total_eth":sum(amts)/1e18,"median_eth":sorted(amts)[len(amts)//2]/1e18 if amts else 0,"max_eth":max(amts)/1e18 if amts else 0,
            "newest":datetime.datetime.fromtimestamp(max(created),datetime.timezone.utc).isoformat() if created else None,
            "oldest":datetime.datetime.fromtimestamp(min(created),datetime.timezone.utc).isoformat() if created else None,
            "keys":sorted(items[0].keys()) if items else [],
            "sample":[{k:b.get(k) for k in ("id","onChainId","chainId","title","amount","inProgress","deadline","url")} for b in items[:6]]})

for chain,bid in (("arbitrum",351),("base",1619),("base",1608)):
    st,raw,ms,err=curl("GET",f"https://poidh.xyz/{chain}/bounty/{bid}/data")
    d=jparse(raw) or {}; b=d.get("bounty") if isinstance(d.get("bounty"),dict) else d
    claims=d.get("claims") or []
    ca=int(b["createdAt"]) if b.get("createdAt") else None
    record(f"bounty {chain}/{bid}",f"HTTP {st} {len(raw)}B created={datetime.datetime.fromtimestamp(ca,datetime.timezone.utc).isoformat() if ca else '?'} inProgress={b.get('inProgress')} isVoting={b.get('isVoting')} deadline={b.get('deadline')} claims={len(claims)} priceUsd={b.get('priceUsd')}",ms,st==200,
           {"id":b.get("id"),"onChainId":b.get("onChainId"),"chainId":b.get("chainId"),"title":b.get("title"),
            "amount_wei":b.get("amount"),"issuer":b.get("issuer"),"createdAt":ca,"inProgress":b.get("inProgress"),
            "isCanceled":b.get("isCanceled"),"isVoting":b.get("isVoting"),"deadline":b.get("deadline"),
            "priceUsd":b.get("priceUsd"),"keys":sorted(b.keys()),
            "claims":[{"claimId":c.get("claimId"),"title":c.get("title"),"issuer":c.get("issuer"),"uri":str(c.get("uri"))[:160],
                       "desc_head":str(c.get("description") or "")[:500]} for c in claims],
            "comments":len(d.get("comments") or []),
            "deadline_text":re.findall(r"[^\n]*[Dd]eadline[^\n]*",b.get("description") or "")})

st,raw,ms,err=curl("GET","https://poidh.xyz/skill.md")
record("skill.md",f"HTTP {st} {len(raw)} bytes",ms,st==200,{"bytes":len(raw),"head":raw[:400]})
st,raw,ms,err=curl("GET","https://indexer.poidh.xyz/openapi/doc")
d=jparse(raw) or {}; paths=sorted((d.get("paths") or {}).keys())
record("indexer openapi",f"HTTP {st} {len(raw)}B {len(paths)} paths",ms,st==200,{"paths":paths,"info":d.get("info")})
# try one indexer bounty query from spec if a plausible path exists
for p in paths:
    if "bount" in p.lower():
        record("indexer bounty paths",p,0,True,{"path":p,"methods":list((d["paths"][p] or {}).keys())})

mcp="https://poidh.xyz/api/mcp"; mh={"Accept":"application/json, text/event-stream"}
def call(payload,label):
    st,raw,ms,err=curl("POST",mcp,payload,mh)
    record(f"mcp {label}",f"HTTP {st} {len(raw)}B err={err[:80]}",ms,st==200,{"raw":raw[:9000]})
    return raw
call({"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"muse-spark-field-report","version":"1.0"}}},"initialize")
raw=call({"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}},"tools/list")
d=jparse(raw) or {}; tools=(d.get("result") or {}).get("tools") or []
record("mcp tools",f"{len(tools)}: {[t.get('name') for t in tools]}",0,bool(tools),
       {"schemas":{t.get("name"):{"desc":(t.get("description") or "")[:300],"input":t.get("inputSchema")} for t in tools}})
def tcall(name,args,label): return call({"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":name,"arguments":args}},label)
tcall("find_bounties",{},"find_bounties {}")
tcall("get_bounty",{"chain":"arbitrum","id":351},"get_bounty arbitrum id351")
proof_png="https://gagbe88.github.io/poidh-agentic-onboarding-field-report/claim-screenshot.png"
tcall("prepare_submit_claim",{"chain":"arbitrum","id":351,"title":"Muse Spark field report (probe)","description":"Read-only probe, not submitted.","proofUri":proof_png,"from":AGENT},"prepare_submit_claim png-uri(not-yet-live) 0ETH")
tcall("prepare_submit_claim",{"chain":"arbitrum","id":351,"title":"Muse Spark field report (probe)","description":"Read-only probe, not submitted.","proofUri":"https://gagbe88.github.io/poidh-agentic-onboarding-field-report/","from":AGENT},"prepare_submit_claim HTML-uri 0ETH")
tcall("prepare_submit_claim",{"chain":"arbitrum","id":351,"title":"Muse Spark field report (probe)","description":"Read-only probe, not submitted.","proofUri":"not-a-url","from":AGENT},"prepare_submit_claim garbage-uri")

out=os.path.join(os.path.dirname(__file__),"..","evidence","probe4-results.json")
with open(out,"w") as f: json.dump({"generated_utc":now(),"log":log},f,indent=1)
print("wrote",out)
