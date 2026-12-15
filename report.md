# Postfiatd offer creation safety assessment

Pinned upstream: postfiatorg/postfiatd `0085a1ff885d6a446369cf73a4430f75af22be55`. All file:line citations are at this commit, verified in a local checkout of the pinned commit.

Labels: [source-derived] = read directly from pinned source; [modelled] = deterministic harness model of that source, not a live node run; [unsupported] = not established by this pack.

## Source inventory [source-derived]
- `src/xrpld/app/tx/detail/CreateOffer.cpp#L47-L66` DomainID requires featurePermissionedDEX; flag mask adds tfHybrid (disallowed) when PermissionedDEX is off.
- `CreateOffer.cpp#L69-L146` preflight: tfHybrid without DomainID temINVALID_FLAG; IoC+FoK together temINVALID_FLAG; Expiration 0 temBAD_EXPIRATION; OfferSequence 0 temBAD_SEQUENCE; illegal amounts temBAD_AMOUNT; XRP-for-XRP or non-positive amounts temBAD_OFFER; same currency+issuer temREDUNDANT; XRP currency code on IOU temBAD_CURRENCY; native/issuer mismatch temBAD_ISSUER.
- `CreateOffer.cpp#L149-L231` preclaim: missing creator terNO_ACCOUNT; globally frozen asset tecFROZEN; zero funds for TakerGets tecUNFUNDED_OFFER (partial funding allowed); cancel sequence not in past temBAD_SEQUENCE; expired offer tecEXPIRED under featureDepositPreauth else tesSUCCESS; accept-asset check; DomainID membership tecNO_PERMISSION.
- `CreateOffer.cpp#L233-L318` checkAcceptAsset: missing issuer tecNO_ISSUER (terNO_ACCOUNT on retry); own issuance always accepted; RequireAuth issuer needs trustline (tecNO_LINE/terNO_LINE) and authorization (tecNO_AUTH/terNO_AUTH); no trustline otherwise OK; deep-frozen line tecFROZEN.
- `CreateOffer.cpp#L320-L345` flowCross rechecks funding (fee/reserve can unfund XRP sellers) tecUNFUNDED_OFFER.
- `CreateOffer.cpp#L793-L815` FillOrKill uncrossed: tecKILLED under fix1578 else tesSUCCESS with nothing placed; ImmediateOrCancel uncrossed: tecKILLED under featureImmediateOfferKilled else tesSUCCESS.
- `CreateOffer.cpp#L816-L838` placing remainder needs reserve for ownerCount+1; short prior balance and nothing crossed tecINSUF_RESERVE_OFFER; crossed offers allowed despite short prior reserve.

## Harness cases [modelled]
Deterministic model in `harness/createoffer.py`, unedited output in `evidence/harness.log`, fresh-clone transcript in `evidence/transcript.txt`. Cases cover amendment gating and flag mask, preflight shape bounds, preclaim funding/freeze/expiry/domain gates, accept-asset authorization matrix, FoK/IoC outcomes across amendments, reserve-on-place, and manifest guards (full SHA-256 digests printed).

## Findings
1. **HIGH** [modelled] Partially funded offers are valid: preclaim only requires funds > 0, so displayed book size can vastly exceed deliverable size. Remediation: takers/indexers weight offers by owner funds, not face amount.
2. **MEDIUM** [source-derived] FoK/IoC failure semantics changed across amendments (fix1578, featureImmediateOfferKilled): the same uncrossed offer returns tesSUCCESS pre-amendment and tecKILLED post-amendment. Remediation: clients key success detection on balance/offer state, not result code alone, across amendment boundaries.
3. **MEDIUM** [source-derived] Expired-offer handling is amendment-dependent (tecEXPIRED only under featureDepositPreauth in preclaim). Remediation: do not infer offer liveness from submission success.
4. **LOW** [source-derived] Shape checks fail closed: redundant pairs, bad currency/issuer, hybrid-without-domain, IoC+FoK. Remediation: none.
5. **INFO** [unsupported] Live amendment activation (featurePermissionedDEX, featureDepositPreauth, fix1578, featureImmediateOfferKilled), crossing/transfer-rate arithmetic, and book directory limits are not measured here.

## Claim-to-evidence index
- Amendments: [source-derived] CreateOffer.cpp#L47-L66, L196-L205, L793-L815; cases domain-without-permissioned-dex, mask-pre-permissioned, expired-post-depositpreauth, expired-pre-depositpreauth, fok-uncrossed-post-fix1578, ioc-uncrossed-killed.
- Preflight bounds: [source-derived] CreateOffer.cpp#L69-L146; cases preflight-valid, hybrid-no-domain, ioc-and-fok, expiration-zero, cancel-seq-zero, illegal-amount, xrp-for-xrp, zero-pays, redundant-iou, bad-currency, bad-issuer.
- Preclaim gates: [source-derived] CreateOffer.cpp#L149-L231; cases preclaim-ok, preclaim-no-creator, preclaim-frozen, preclaim-unfunded, preclaim-partially-funded-ok, cancel-seq-future, domain-not-member.
- Accept-asset: [source-derived] CreateOffer.cpp#L233-L318; cases accept-ok, accept-no-issuer, accept-no-issuer-retry, accept-own-issuance, accept-no-line-require-auth, accept-unauthorized, accept-deep-frozen.
- FoK/IoC outcomes: [source-derived] CreateOffer.cpp#L793-L815; cases fok-uncrossed-pre-fix1578, ioc-crossed-ok, ioc-uncrossed-pre-amendment, plain-offer-placed.
- Reserve / account-deletion interaction: [source-derived] CreateOffer.cpp#L816-L838; cases reserve-short-uncrossed, reserve-short-crossed-allowed, reserve-ok.
- Resource exhaustion: [modelled] one offer object plus directory entries per placement; reserve gate bounds owner-count growth; case reserve-short-uncrossed.
- Manifest guards: [modelled] cases shrunk-manifest, manifest-tamper, full digests in evidence/harness.log. Live CI tamper-abort: the `tamper-abort` job in `.github/workflows/ci.yml` tampers report.md, expects `sha256sum -c evidence/SHA256SUMS` to fail with output "ABORT before regeneration: manifest verification failed as expected", then restores and re-verifies; the `verify` job step "Verify committed manifest before regeneration" gates harness/regeneration the same way.

## Reproduction
`git clone <repo> && cd <repo> && sha256sum -c evidence/SHA256SUMS && bash run_all.sh; echo exit=$?` — see `evidence/transcript.txt`. CI verifies the committed manifest before regeneration and runs a live tamper-abort job. Exit 0, `harness=PASS`.
