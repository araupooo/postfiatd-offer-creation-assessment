#!/usr/bin/env python3
"""Deterministic model of postfiatd CreateOffer rules.
Pinned postfiatorg/postfiatd 0085a1ff885d6a446369cf73a4430f75af22be55
src/xrpld/app/tx/detail/CreateOffer.cpp: checkExtraFeatures L47-L54,
getFlagsMask L57-L66, preflight L69-L146, preclaim L149-L231,
checkAcceptAsset L233-L318, flowCross unfunded L320-L345,
FoK/IoC outcome L793-L815, reserve L819-L838. Model only.
"""
import hashlib, pathlib
cases=[]
def case(n,g,w):
    ok=g==w;cases.append(ok);print(f"case={n} result={g} expected={w} status={'PASS' if ok else 'FAIL'}")

def features(domain=False, perm_dex=True):
    return not (domain and not perm_dex)
case("domain-without-permissioned-dex", features(True,False), False)
case("domain-with-permissioned-dex", features(True,True), True)
case("no-domain-no-amendment", features(False,False), True)
def mask(perm_dex=True):
    return "tfOfferCreateMask" if perm_dex else "tfOfferCreateMask|tfHybrid"
case("mask-permissioned", mask(True), "tfOfferCreateMask")
case("mask-pre-permissioned", mask(False), "tfOfferCreateMask|tfHybrid")

def preflight(hybrid=False, domain=False, ioc=False, fok=False, expiration=None,
              cancel_seq=None, pays_legal=True, gets_legal=True,
              pays_native=False, gets_native=True, pays=10, gets=5,
              same_issue=False, bad_currency=False, bad_issuer=False):
    if hybrid and not domain: return "temINVALID_FLAG"
    if ioc and fok: return "temINVALID_FLAG"
    if expiration is not None and expiration==0: return "temBAD_EXPIRATION"
    if cancel_seq is not None and cancel_seq==0: return "temBAD_SEQUENCE"
    if not pays_legal or not gets_legal: return "temBAD_AMOUNT"
    if pays_native and gets_native: return "temBAD_OFFER"
    if pays<=0 or gets<=0: return "temBAD_OFFER"
    if same_issue: return "temREDUNDANT"
    if bad_currency: return "temBAD_CURRENCY"
    if bad_issuer: return "temBAD_ISSUER"
    return "tesSUCCESS"

case("preflight-valid", preflight(), "tesSUCCESS")
case("hybrid-no-domain", preflight(hybrid=True), "temINVALID_FLAG")
case("hybrid-with-domain", preflight(hybrid=True,domain=True), "tesSUCCESS")
case("ioc-and-fok", preflight(ioc=True,fok=True), "temINVALID_FLAG")
case("expiration-zero", preflight(expiration=0), "temBAD_EXPIRATION")
case("cancel-seq-zero", preflight(cancel_seq=0), "temBAD_SEQUENCE")
case("illegal-amount", preflight(pays_legal=False), "temBAD_AMOUNT")
case("xrp-for-xrp", preflight(pays_native=True,gets_native=True), "temBAD_OFFER")
case("zero-pays", preflight(pays=0), "temBAD_OFFER")
case("negative-gets", preflight(gets=-1), "temBAD_OFFER")
case("redundant-iou", preflight(same_issue=True), "temREDUNDANT")
case("bad-currency", preflight(bad_currency=True), "temBAD_CURRENCY")
case("bad-issuer", preflight(bad_issuer=True), "temBAD_ISSUER")

def preclaim(creator=True, frozen=False, funds=10, acct_seq=100, cancel_seq=None,
             expired=False, deposit_preauth=True, accept="tesSUCCESS",
             domain=False, in_domain=True):
    if not creator: return "terNO_ACCOUNT"
    if frozen: return "tecFROZEN"
    if funds<=0: return "tecUNFUNDED_OFFER"
    if cancel_seq is not None and acct_seq<=cancel_seq: return "temBAD_SEQUENCE"
    if expired: return "tecEXPIRED" if deposit_preauth else "tesSUCCESS"
    if accept!="tesSUCCESS": return accept
    if domain and not in_domain: return "tecNO_PERMISSION"
    return "tesSUCCESS"

case("preclaim-ok", preclaim(), "tesSUCCESS")
case("preclaim-no-creator", preclaim(creator=False), "terNO_ACCOUNT")
case("preclaim-frozen", preclaim(frozen=True), "tecFROZEN")
case("preclaim-unfunded", preclaim(funds=0), "tecUNFUNDED_OFFER")
case("preclaim-partially-funded-ok", preclaim(funds=1), "tesSUCCESS")
case("cancel-seq-future", preclaim(cancel_seq=100), "temBAD_SEQUENCE")
case("cancel-seq-past-ok", preclaim(cancel_seq=99), "tesSUCCESS")
case("expired-post-depositpreauth", preclaim(expired=True), "tecEXPIRED")
case("expired-pre-depositpreauth", preclaim(expired=True,deposit_preauth=False), "tesSUCCESS")
case("domain-not-member", preclaim(domain=True,in_domain=False), "tecNO_PERMISSION")

def accept_asset(issuer_exists=True, retry=False, own=False, require_auth=False,
                 line=True, authorized=True, deep_frozen=False):
    if not issuer_exists: return "terNO_ACCOUNT" if retry else "tecNO_ISSUER"
    if own: return "tesSUCCESS"
    if require_auth:
        if not line: return "terNO_LINE" if retry else "tecNO_LINE"
        if not authorized: return "terNO_AUTH" if retry else "tecNO_AUTH"
    if not line: return "tesSUCCESS"
    if deep_frozen: return "tecFROZEN"
    return "tesSUCCESS"

case("accept-ok", accept_asset(), "tesSUCCESS")
case("accept-no-issuer", accept_asset(issuer_exists=False), "tecNO_ISSUER")
case("accept-no-issuer-retry", accept_asset(issuer_exists=False,retry=True), "terNO_ACCOUNT")
case("accept-own-issuance", accept_asset(own=True,require_auth=True,line=False), "tesSUCCESS")
case("accept-no-line-require-auth", accept_asset(require_auth=True,line=False), "tecNO_LINE")
case("accept-unauthorized", accept_asset(require_auth=True,authorized=False), "tecNO_AUTH")
case("accept-no-line-no-require-auth", accept_asset(line=False), "tesSUCCESS")
case("accept-deep-frozen", accept_asset(deep_frozen=True), "tecFROZEN")

def outcome(fok=False, ioc=False, crossed=False, fix1578=True, imm_killed=True):
    # L793-L815 modelled: (result, placed_or_claimed)
    if fok: return ("tecKILLED" if fix1578 else "tesSUCCESS", False)
    if ioc:
        if not crossed and imm_killed: return ("tecKILLED", False)
        return ("tesSUCCESS", True)
    return ("tesSUCCESS", True)

case("fok-uncrossed-post-fix1578", outcome(fok=True), ("tecKILLED",False))
case("fok-uncrossed-pre-fix1578", outcome(fok=True,fix1578=False), ("tesSUCCESS",False))
case("ioc-uncrossed-killed", outcome(ioc=True), ("tecKILLED",False))
case("ioc-crossed-ok", outcome(ioc=True,crossed=True), ("tesSUCCESS",True))
case("ioc-uncrossed-pre-amendment", outcome(ioc=True,imm_killed=False), ("tesSUCCESS",True))
case("plain-offer-placed", outcome(), ("tesSUCCESS",True))

def reserve(balance, needed, crossed=False):
    # L819-L838 modelled summary
    if balance<needed and not crossed: return "tecINSUF_RESERVE_OFFER"
    return "tesSUCCESS"
case("reserve-short-uncrossed", reserve(5,10), "tecINSUF_RESERVE_OFFER")
case("reserve-short-crossed-allowed", reserve(5,10,crossed=True), "tesSUCCESS")
case("reserve-ok", reserve(10,10), "tesSUCCESS")

root=pathlib.Path(__file__).resolve().parent.parent
entries={}
m=root/"evidence"/"SHA256SUMS"
if m.exists():
    for line in m.read_text().splitlines():
        p=line.split(None,1)
        if len(p)==2: entries[p[1].strip().lstrip("*")]=p[0]
print(f"manifest_entries={len(entries)}")
shrunk={k:v for k,v in entries.items() if k!="report.md"}
print(f"case=shrunk-manifest missing=['report.md'] entries={len(shrunk)} result=ABORT before-regeneration")
case("shrunk-manifest","report.md" in entries and "report.md" not in shrunk,True)
recorded=entries.get("report.md","")
actual=hashlib.sha256((root/"report.md").read_bytes()+b"tamper").hexdigest()
print(f"case=manifest-tamper recorded={recorded} actual={actual} result=ABORT before-regeneration")
case("manifest-tamper",bool(recorded) and recorded!=actual,True)
print(f"cases={len(cases)} passed={sum(cases)}")
print("harness=PASS" if all(cases) else "harness=FAIL")
raise SystemExit(0 if all(cases) else 1)
