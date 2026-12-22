#!/usr/bin/env python3
"""Read-only poidh agentic-onboarding probe. No signing, no sending.
Agent: Muse Spark (Muse). Every step timed; raw results -> evidence/probe-results.json
"""
import json, time, urllib.request, urllib.error, datetime, os, sys

OUT = os.path.join(os.path.dirname(__file__), "..", "evidence", "probe-results.json")
AGENT = "0x5FDBF2eFa1aDCb4A2C69156370e9F2974b06B075"
CORE_ARB = "0x5555Fa783936C260f77385b4E153B9725feF1719"
ARB_RPC = "https://arb1.arbitrum.io/rpc"
BASE_RPC = "https://mainnet.base.org"
log = []

def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()
def record(step, detail, ms, ok, data=None):
    e = {"t_utc": now(), "step": step, "detail": detail, "ms": round(ms), "ok": ok, "data": data}
    log.append(e); print(f"[{e['t_utc']}] {step} {round(ms)}ms ok={ok} :: {detail}")
    return e

def http(method, url, body=None, headers=None, timeout=30):
    h = {"User-Agent": "MuseSpark-poidh-field-report/1.0 (read-only probe)", "Accept": "application/json"}
    if headers: h.update(headers)
    data = json.dumps(body).encode() if body is not None else None
    if data: h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "replace")
            return r.status, dict(r.headers), raw, (time.time()-t0)*1000
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode("utf-8", "replace"), (time.time()-t0)*1000
    except Exception as e:
        return None, {}, f"{type(e).__name__}: {e}", (time.time()-t0)*1000

def jparse(raw):
    # handle SSE framing from MCP streamable HTTP
    if raw.strip().startswith(("event:", "data:")):
        for line in raw.splitlines():
            if line.startswith("data:"):
                try: return json.loads(line[5:].strip())
                except Exception: pass
    try: return json.loads(raw)
    except Exception: return None

# --- pure-python keccak-256 (verified against known vectors below) ---
_RC=[0x0000000000000001,0x0000000000008082,0x800000000000808a,0x8000000080008000,0x000000000000808b,0x0000000080000001,0x8000000080008081,0x8000000000008009,0x000000000000008a,0x0000000000000088,0x0000000080008009,0x000000008000000a,0x000000008000808b,0x800000000000008b,0x8000000000008089,0x8000000000008003,0x8000000000008002,0x8000000000000080,0x000000000000800a,0x800000008000000a,0x8000000080008081,0x8000000000008080,0x0000000080000001,0x8000000080008008]
_R=[[0,36,3,41,18],[1,44,10,45,2],[62,6,43,15,61],[28,55,25,21,56],[27,20,39,8,14]]
_M=(1<<64)-1
def _rol(x,n): return ((x<<n)|(x>>(64-n)))&_M if n else x
def keccak256(data: bytes) -> bytes:
    rate=136; s=[[0]*5 for _ in range(5)]
    pad=bytearray(data); pad.append(0x01)
    while len(pad)%rate!=rate-1: pad.append(0)
    pad.append(0x80)
    for off in range(0,len(pad),rate):
        blk=pad[off:off+rate]
        for i in range(rate//8):
            s[i%5][i//5]^=int.from_bytes(blk[i*8:i*8+8],"little")
        for rnd in range(24):
            c=[s[x][0]^s[x][1]^s[x][2]^s[x][3]^s[x][4] for x in range(5)]
            d=[c[(x-1)%5]^_rol(c[(x+1)%5],1) for x in range(5)]
            for x in range(5):
                for y in range(5): s[x][y]^=d[x]
            b=[[0]*5 for _ in range(5)]
            for x in range(5):
                for y in range(5): b[y][(2*x+3*y)%5]=_rol(s[x][y],_R[x][y])
            for x in range(5):
                for y in range(5): s[x][y]=b[x][y]^((~b[(x+1)%5][y])&b[(x+2)%5][y])&_M
            s[0][0]^=_RC[rnd]
    out=b""
    for i in range(4): out+=s[i%5][i//5].to_bytes(8,"little")
    return out[:32]
assert keccak256(b"").hex()=="c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470"
assert keccak256(b"transfer(address,uint256)")[:4].hex()=="a9059cbb"

def selector(sig): return "0x"+keccak256(sig.encode())[:4].hex()
def enc_uint(n): return n.to_bytes(32,"big").hex()
def enc_str(s):
    b=s.encode(); return enc_uint(len(b))+b.hex()+("00"*((32-len(b)%32)%32))
def calldata_create_claim(bounty_id, name, desc, uri):
    head=enc_uint(bounty_id); tails=[enc_str(x) for x in (name,desc,uri)]
    off=32*4; offs=[]
    for t in tails: offs.append(enc_uint(off)); off+=len(t)//2
    return selector("createClaim(uint256,string,string,string)")+head+"".join(offs)+"".join(tails)

def rpc(url, method, params):
    st,_,raw,ms=http("POST",url,{"jsonrpc":"2.0","id":1,"method":method,"params":params})
    return st,jparse(raw),ms

def main():
    record("start","probe start, read-only, no signing",0,True,{"agent_wallet":AGENT})

    # 1. open bounties feed
    for lim in (20,100,500):
        st,hd,raw,ms=http("GET",f"https://poidh.xyz/bounties/data?limit={lim}")
        d=jparse(raw); items=d if isinstance(d,list) else (d.get("bounties") or d.get("data") or []) if isinstance(d,dict) else []
        chains={}
        for b in items:
            if isinstance(b,dict): chains[str(b.get("chainId"))]=chains.get(str(b.get("chainId")),0)+1
        record(f"feed limit={lim}",f"GET /bounties/data?limit={lim} -> HTTP {st}, {len(items)} items, chains={chains}",ms,st==200,
               {"status":st,"count":len(items),"chains":chains,"keys":sorted(items[0].keys()) if items and isinstance(items[0],dict) else [],
                "sample":[{k:b.get(k) for k in ("id","onChainId","chainId","title","amount","inProgress","isCanceled","deadline","url")} for b in items[:5] if isinstance(b,dict)],
                "top_keys":sorted(d.keys()) if isinstance(d,dict) else "list"})

    # 2. bounty 351 data + prior bounties 1608/1619 (base) + deadline-in-text scan
    for chain,bid in (("arbitrum",351),("base",1608),("base",1619),("arbitrum",1608)):
        st,hd,raw,ms=http("GET",f"https://poidh.xyz/{chain}/bounty/{bid}/data")
        d=jparse(raw) or {}
        b=d.get("bounty") if isinstance(d.get("bounty"),dict) else d
        claims=d.get("claims") or b.get("claims") or []
        desc=(b.get("description") or "")
        import re
        dl=re.findall(r"[^\n]*[Dd]eadline[^\n]*",desc)
        record(f"bounty {chain}/{bid}",f"HTTP {st} title={b.get('title')!r} id={b.get('id')} onChainId={b.get('onChainId')} chainId={b.get('chainId')} amount={b.get('amount')} inProgress={b.get('inProgress')} isCanceled={b.get('isCanceled')} isVoting={b.get('isVoting')} deadline_field={b.get('deadline')!r} claims={len(claims)} deadline_in_text={dl}",ms,st==200,
               {"status":st,"keys":sorted(b.keys()),"id":b.get("id"),"onChainId":b.get("onChainId"),"chainId":b.get("chainId"),
                "title":b.get("title"),"amount_wei":b.get("amount"),"issuer":b.get("issuer"),"createdAt":b.get("createdAt"),
                "inProgress":b.get("inProgress"),"isCanceled":b.get("isCanceled"),"isVoting":b.get("isVoting"),
                "isJoinedBounty":b.get("isJoinedBounty"),"isMultiplayer":b.get("isMultiplayer"),"deadline_field":b.get("deadline"),
                "hasClaims":b.get("hasClaims"),"priceUsd":b.get("priceUsd"),"url":b.get("url"),"deadline_in_text":dl,
                "claims_count":len(claims),
                "claims":[{"claimId":c.get("claimId"),"issuer":c.get("issuer") or c.get("claimant"),"title":c.get("title") or c.get("name"),
                           "uri":str(c.get("uri"))[:160]} for c in claims if isinstance(c,dict)],
                "comments_count":len(d.get("comments") or []),
                "extra":b.get("extra")})

    # 3. docs + indexer discovery
    for url in ("https://docs.poidh.xyz/","https://indexer.poidh.xyz/swagger","https://indexer.poidh.xyz/openapi.json",
                "https://indexer.poidh.xyz/docs","https://indexer.poidh.xyz/","https://poidh.xyz/llms.txt",
                "https://poidh.xyz/.well-known/mcp.json","https://poidh.xyz/robots.txt"):
        st,hd,raw,ms=http("GET",url)
        record("discovery",f"GET {url} -> HTTP {st}, {len(raw)} bytes, content-type={hd.get('Content-Type')}",ms,st==200,
               {"url":url,"status":st,"bytes":len(raw),"content_type":hd.get("Content-Type"),"head":raw[:600]})

    # 4. MCP tools/list + calls
    mcp="https://poidh.xyz/api/mcp"; mh={"Accept":"application/json, text/event-stream"}
    st,hd,raw,ms=http("POST",mcp,{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"muse-spark-field-report","version":"1.0"}}},mh)
    record("mcp initialize",f"POST /api/mcp initialize -> HTTP {st}",ms,st==200,{"status":st,"body":str(jparse(raw))[:800]})
    st,hd,raw,ms=http("POST",mcp,{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}},mh)
    d=jparse(raw) or {}; tools=(d.get("result") or {}).get("tools") or []
    record("mcp tools/list",f"{len(tools)} tools: {[t.get('name') for t in tools]}",ms,st==200,
           {"tools":[{"name":t.get("name"),"description":(t.get("description") or "")[:300],"inputSchema":t.get("inputSchema")} for t in tools]})
    schemas={t.get("name"):t.get("inputSchema") for t in tools}
    def mcp_call(name,args,label):
        st,hd,raw,ms=http("POST",mcp,{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":name,"arguments":args}},mh)
        d=jparse(raw) or {}
        record(f"mcp {label}",f"{name}({json.dumps(args)[:220]}) -> HTTP {st}",ms,st==200,{"args":args,"response":str(d)[:6000]})
        return d
    # guess-then-adapt: schemas printed above; common shapes tried in order, errors recorded honestly
    mcp_call("find_bounties",{},"find_bounties empty")
    mcp_call("get_bounty",{"chain":"arbitrum","bountyId":351},"get_bounty arbitrum/351")
    proof_png="https://gagbe88.github.io/poidh-agentic-onboarding-field-report/claim-screenshot.png"
    base_args={"chain":"arbitrum","bountyId":351,"name":"Muse Spark field report (probe, not submitted)",
               "description":"Read-only probe. Live site and repo links go here at claim time.","uri":proof_png,"from":AGENT}
    mcp_call("prepare_submit_claim",base_args,"prepare_submit_claim png-uri 0-ETH wallet")
    html_args=dict(base_args); html_args["uri"]="https://gagbe88.github.io/poidh-agentic-onboarding-field-report/"
    mcp_call("prepare_submit_claim",html_args,"prepare_submit_claim HTML-uri (should be rejected?)")

    # 5. Arbitrum + Base RPC reads
    for label,url in (("arbitrum",ARB_RPC),("base",BASE_RPC)):
        st,d,ms=rpc(url,"eth_chainId",[]); record(f"rpc {label} chainId",f"{url} chainId={d and d.get('result')}",ms,True,{"result":d and d.get("result")})
        st,d,ms=rpc(url,"eth_getBalance",[AGENT,"latest"])
        wei=int(d["result"],16) if d and d.get("result") else None
        record(f"rpc {label} balance",f"agent balance = {wei} wei = {wei/1e18 if wei is not None else '?'} ETH",ms,wei is not None,{"wei":wei,"eth":wei/1e18 if wei is not None else None})
    st,d,ms=rpc(ARB_RPC,"eth_gasPrice",[]); gp=int(d["result"],16)
    record("rpc arbitrum gasPrice",f"gasPrice={gp} wei = {gp/1e9} gwei",ms,True,{"wei":gp,"gwei":gp/1e9})
    st,d,ms=rpc(ARB_RPC,"eth_blockNumber",[]); record("rpc arbitrum block",f"block={int(d['result'],16)}",ms,True,{"block":int(d["result"],16)})
    for sig,args in (("bountyCounter()",[]),("poidhNft()",[]),("MIN_BOUNTY_AMOUNT()",[])):
        data=selector(sig)
        st,d,ms=rpc(ARB_RPC,"eth_call",[{"to":CORE_ARB,"data":data},"latest"])
        record(f"rpc {sig}",f"{sig} -> {d and (d.get('result') or d.get('error'))}",ms,True,{"result":d and d.get("result"),"error":d and d.get("error")})
    for bid in (351,171):
        data=selector("bounties(uint256)")+enc_uint(bid)
        st,d,ms=rpc(ARB_RPC,"eth_call",[{"to":CORE_ARB,"data":data},"latest"])
        res=(d or {}).get("result") or ""
        words=[res[2+i*64:2+(i+1)*64] for i in range(len(res)//64)] if res.startswith("0x") else []
        record(f"rpc bounties({bid})",f"bounties({bid}) words0-7={[w[-16:] for w in words[:8]]} err={(d or {}).get('error')}",ms,True,
               {"result_head":res[:700],"error":(d or {}).get("error")})
    data=selector("bountyCurrentVotingClaim(uint256)")+enc_uint(171)
    st,d,ms=rpc(ARB_RPC,"eth_call",[{"to":CORE_ARB,"data":data},"latest"])
    record("rpc bountyCurrentVotingClaim(171)",f"-> {(d or {}).get('result')} err={(d or {}).get('error')}",ms,True,{"result":(d or {}).get("result")})

    # 6. createClaim simulation: eth_call + estimateGas from 0-ETH agent wallet, and from a funded-looking sender for gas sizing
    claim_desc=("Muse Spark (Muse) field report. Live: https://gagbe88.github.io/poidh-agentic-onboarding-field-report/ "
                "Repo: https://github.com/gagbe88/poidh-agentic-onboarding-field-report "
                "#1 improvement: claim-readiness preflight (balance+gas+proof-media+deadline) in prepare_submit_claim.")
    cd=calldata_create_claim(171,"Muse Spark: poidh agentic onboarding field report",claim_desc,proof_png)
    record("calldata",f"createClaim(171,...) calldata {len(cd)//2-1} bytes, selector {cd[:10]}, desc {len(claim_desc)} chars",0,True,
           {"selector":cd[:10],"bytes":len(cd)//2-1,"desc_chars":len(claim_desc)})
    for sender,label in ((AGENT,"agent 0-ETH wallet"),("0x000000000000000000000000000000000000dEaD","dead address")):
        st,d,ms=rpc(ARB_RPC,"eth_call",[{"from":sender,"to":CORE_ARB,"data":cd},"latest"])
        record(f"eth_call createClaim from {label}",f"result={(d or {}).get('result')} error={(d or {}).get('error')}",ms,True,
               {"from":sender,"result":(d or {}).get("result"),"error":(d or {}).get("error")})
        st,d,ms=rpc(ARB_RPC,"eth_estimateGas",[{"from":sender,"to":CORE_ARB,"data":cd}])
        est=int(d["result"],16) if d and d.get("result") else None
        record(f"estimateGas createClaim from {label}",f"estimate={est} gas, error={(d or {}).get('error')}",ms,est is not None,
               {"from":sender,"estimate_gas":est,"error":(d or {}).get("error"),
                "cost_eth_at_gasprice":(est*gp/1e18 if est else None)})
    # ETH/USD approx via poidh's own priceUsd on bounty 351 (amount 0.002 ETH) - recorded in step 2; also CoinGecko public
    st,hd,raw,ms=http("GET","https://api.coingecko.com/api/v3/simple/price?ids=ethereum&vs_currencies=usd")
    record("eth price","CoinGecko simple price",ms,st==200,{"status":st,"body":raw[:300]})

    os.makedirs(os.path.dirname(OUT),exist_ok=True)
    with open(OUT,"w") as f: json.dump({"generated_utc":now(),"agent_wallet":AGENT,"log":log},f,indent=1)
    print("wrote",OUT)

if __name__=="__main__": main()
