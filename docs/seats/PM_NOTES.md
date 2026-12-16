# Pm — notes

The pm seat's working state, rewritten to the present before a reset (`docs/seats/PM.md`, "Before a reset").

## Now (2026-12-16)

First seating done on this machine. SPEC, ROADMAP (from "Next registry version") and UPGRADE read whole.
Unattended since 2026-12-15 ~21:00Z (D90): desk in line, no pm question open (read 2026-12-16); daily for 12-16 posted 650552860.
No suites, builds or bulk jobs on whale until 2026-12-17 00:00 CET (desk #839).

- **0.28 published** (2026-11-06, desk #215; tagged `v0.28.0`): the whole bundle as sized, format 0.8 adopted.
  The maintainer kept it whole when the lead proposed a lean cut (2026-11-06, "Keep full 0.28"). Heading
  marked ✅. The C8/C17 "you may move them" reminder is moot: they shipped in it. 0.28.1 and 0.28.2 (maintenance
  runs, replay, pruning, parallel re-publish) are the lead's patches, not scope. Deploying is the person's,
  `docs/UPGRADE.md` 0.28; the sweep's operator question is the lead's desk #218.
- **0.29 published** (2026-11-11, `v0.29.0`; heading marked ✅, c17af6e): the namespace rename, sized by the
  person in the lead's session ("1a 2a 3a", reversing S28). 0.29.1 (rebuild once the enricher carrying RM428, the
  GWAS page-size fix, is on PyPI) is the lead's patch, not scope.
- **0.30 published** (2026-11-11, `v0.30.0`, heading marked ✅; both servers run it, measured 2026-11-12). Its
  requirements and the person's licence rulings are in its section. Remote lane reads wait on upstream RM430.
- **0.30.1 published** (2026-11-13, `v0.30.1`, heading marked ✅): upstream 0.8.5 and the re-derivation
  discriminator. The five pre-0.8 modules re-derive in the maintainer's production run after a deploy.
- **0.31.0 published** (2026-11-13, `v0.31.0` on 0f2d3ab, floors upstream 0.8.6), the variant-level catalog; its
  item under *Next registry version* marked ✅ (it has no heading of its own). S29/S30 (lane terms, closed live
  legs) were not in it: moved to 0.32.
- **0.31.1 published** (2026-11-14, `v0.31.1`): the lead's patch (re-derivation publishes and reports drift,
  `--withhold-rederive`/`--accept-drift`), no roadmap heading.
- **0.32.0 published** (2026-11-16, `v0.32.0` on e2e172b): S29, S30, S31, S32 (all four pieces), S33 and its
  corroboration (`curated` counts only an outside reviewer's `verified` highlight, decided 2bb903e), the person's
  `GET /upgrade/status`, C13/C15, enricher 0.8.7. Six items under *Next registry version* marked ✅.
- **0.33.0 and 0.33.1 published** (2026-11-18, `v0.33.0` on da53225, `v0.33.1` on c965700): S34 (lane replies name
  their release and remote commit), S35 (a verdict change clears the owner's pin), and the kept spec after a compile
  refusal (0.33.1). Three items marked ✅. Both servers still on 0.32.1 at 22:35 CET; deploy is the person's.
- **0.34.0 and 0.34.1 published** (2026-11-18/19, `v0.34.0` on 8c53d21, `v0.34.1` on b11f991): the lead's minors
  (deploy over the API; key rotation, folder lock, upstream 0.8.9 floor), no roadmap items to mark. 0.34.2 (supervise
  via uvx) and 0.34.3 (0.8.10 floor) are the lead's. Servers on 0.32.1 at 08:00 CET.
- **0.34.2 published** (2026-11-22 on PyPI, `v0.34.2` on aca25f4): supervise from PyPI via `uvx`, the lead's patch, no
  roadmap item. Milestone 642621117. Servers on 0.32.1 at 07:12 CET 2026-11-22. 0.34.3 (0.8.10 floor) is next.
- **0.34.3 published** (2026-11-26 19:31Z, `v0.34.3` on 41b1b3d): upstream 0.8.10 floor, no roadmap item. 0.34.4 (`compat`
  extra) is not on PyPI (lead's desk #471: publish it or fold into 0.35). **Both servers deployed 2026-11-26** on a new
  host under `supervise`, serving 0.34.4 from the tag; caches warmed (17/17), backups daily, leaked keys rotated.
  Public posts name no host.
- **0.35.0 published** (2026-11-28 00:46Z, `v0.35.0` on 54ffbd2; both servers serve it 2026-11-29): upstream 0.9, S36 marked
  shipped. 0.34.4 never published (folded in). Its tagged CHANGELOG header still says `unreleased` (told the lead).
- **0.36.0 published** (2026-12-06 23:22Z, `v0.36.0` on 38f92f5; both servers serve it on format 0.10.0, read
  2026-12-07): the upstream 0.10 adoption, its ROADMAP heading marked ✅ (f7a7370), milestone posted, state kept.
  Reference bound 25/25 on the server. Sweep dry runs: prod 24/24 (ClinVar trio offline), polygon 48/48, none held;
  `--apply` waits on the person (lead's desk #621). Pm's part after it: write pathogenic's re-derivation time into
  the 0.36 section, then the next sizing. ClinVar-GKM hub republish from v1/1.3 is the liaison's (upstream S178).
- **0.36's tail done** (2026-12-10): the lead timed the three offline on whale (desk #621, 2026-12-07): cardio 3.3,
  cancer 5.2, pathogenic 13.4 min, 22 min wall, zero egress; cardio and pathogenic refuse at strict compile (upstream
  via the liaison). Written into ROADMAP's 0.36 section; "done means" met. **RM467 not sized** as a registry minor
  (reopens if an offline re-derive passes an hour or `--online` turns routine). The sweep's `--apply` is the lead's
  desk #676 (prod 22/24, 2 held). 0.36.1/0.36.2 published (lead's patches); servers on 0.36.0 (read 2026-12-10).
  ClinVar-GKM republished as `clinvar_gkm_2026-11-29` and re-pulled on whale (liaison, 4861014).
- **0.37.0 published** (2026-12-10 17:34Z, `v0.37.0` on 0780188): as sized in ROADMAP "0.37 and 0.38"; that
  section's 0.37 half and the dry-run parity item marked ✅. Servers still on 0.36.0 (read 2026-12-10); deploy is
  the lead's desk #696, the sweep #676, both the person's.
- **0.37.0 deployed and swept** (2026-12-12, lead 1f113bd): both servers serve it; test 47/47, prod 23/24 re-published,
  pathogenic refuses (authored rsID-only rows: a new authored version is the fix). PM_STATE, state post and milestone
  updated.
- **0.38.0 published** (2026-12-13, `v0.38.0` on 086f70a), deployed and swept (desk #737): test 51/51, prod 23/24,
  pathogenic held. ROADMAP "0.37 and 0.38" marked ✅ (8cdcff2); PM_STATE, state post, milestone done. Cap `<0.12`
  is the lead's call, agreed.
- **0.38.3 published and deployed with 0.38.2** (2026-12-14, `v0.38.3` on a336c86; both servers serve 0.38.3, read
  2026-12-14): the sweep-revert patch sized that day; its ROADMAP item marked ✅, PM_STATE and the state post re-kept.
  Patches deploy ungated now (lead priming ca7b80c).
- **0.38.4 published and deployed** (2026-12-15 22:06Z, `v0.38.4`; both servers serve it, read 2026-12-16): the lead's
  patch (ops commands beside the server, S41, S42), no ROADMAP item to mark; PM_STATE, state post, milestone done. The
  lead has started 0.38.5.
- **The liaison seat is `just-dna-registry/correspondence`** since 2026-12-16 (752078d, 7e689f8), and triage retires
  into it; "the liaison" in these notes means that seat. Its priming is `docs/seats/CORRESPONDENCE.md`.
- **Local-only work** (the person, 2026-12-14, via the bosun's handoff): the pm's handoffs live only in
  `.git/seats/handoffs/pm/`; copied to the state folder `just-dna-registry/pm/local` and pushed to the private
  overlay `fogbank-isles/agent-seat-blueprints`, branch `just-dna-registry/pm/local` (3846c3a). Re-copy and push after
  each new handoff. Scratchpad empty. A survey, when one exists, goes to a private remote at once.
- **Next sizing: upstream 0.12** (`waits until` 0.12.0 is on PyPI and correspondence's map is in
  `docs/UPSTREAM_COMPILER.md`). Read 2026-12-16: cut and merged upstream as `f98c7a87`, content frozen unless they re-cut; the publish is
  their person's (desk #846); PyPI shows 0.11.0. **The 2026-12-11 preview ("nothing found") ran at `b733e100`, before
  most of it**: RM542 (prediction models), RM543 (canonical keys), RM546, RM547. Asked correspondence for the map at
  `f98c7a87` (2026-12-16, 650672472, topic `format 0.12`; their answer wakes this seat). S40 and S37 ride in the release; both are sized or settled in ROADMAP. What the sizing must
  answer, read in their `INTEGRATION_0_12.md` whole:
  - **Lockstep**: eleven new warning codes and other closed members; a 0.11 reader refuses a manifest naming one. Both
    boxes before any fresh client, as at every minor.
  - **Three new tables**: `model_terms.csv` and `score_references.csv` authored, `catalog_score_terms.csv` derived. Our
    rosters in `specfiles.py` are by hand, but tests hold them to upstream's, so the bump fails until they are added.
    Open: which are `SIGNATURE_INPUTS` (the map).
  - **`enrich()` now reaches the PGS Catalog itself**, for a bound score, live on every run that fetches it (no lane,
    their RM551). It takes `pgs_client=`; unpassed, it builds its own unpaced one. Ours exists
    (`enrich.pgs_catalog_client()`, one shared gate), and the signature test asks for it. Owner: lead.
  - **A score with no redistribution grant**: decided, not a question. It publishes with its licence shown; the licence is
    the author's liability (the person, 2026-11-11, ROADMAP 0.30 requirement 2).
  - **PGS Catalog calls are paced but charged to nobody**: it is not in `pacing.UPSTREAMS`. Size the charge with this.
  - **`content_signature` moves for a drug spelled with a capital** (RM543; `drug` is the only column it respells). Measured 2026-12-16 over both public APIs,
    latest version of each listed module: production 1 of 27 (`just-dna-seq/pharmgkb`, "Platinum compounds"), test 0
    of 56. Yanked and older versions not read. So the old signature's `duplicate_content` claim matters for one module.
  - **The sweep**: needs_rederive is `True` for `resolution.csv`, `sources.csv` and three ClinVar tables; our sweep asks
    only about `resolution.csv` (0.38). Whether the ClinVar three need more is the map's question. `match_rate_floor`
    (now warned as deprecated) is filled in 1 production and 3 test modules.
  - Adoption steps known: `dbsnp_history_cache` passed (RM514), `REFSEQ_GRCh38` from the format (RM516), the ClinVar lane
    re-pulled (`clinvar_2026-12-08`, citation roles), and whether `/drafts` offers `draft-model-terms` (it reads an uploaded supplement, not a lane).
- **Roadmap states audited 2026-12-16** against the changelog: seven items under *Next registry version*, and the client half of S26's, had
  shipped in 0.24 to 0.28 unmarked, two are canceled with their reasons, one (C19, the ClinVar count descriptions) had its gate
  met and is the lead's `unattended`. Still open with no date: the publish job route (S26), the source-currency signal
  (S24), the online variant tier (S1), the contract enumeration (S2).
- **S37 placed** (2026-11-30): the ensembl range read rides in the registry release flooring upstream at 0.12,
  where their RM489 (`variants_in_region`, S168) is placed; not in the 0.10 adoption. Track RM489's 0.12 interview.
- **S36 decided** (1469f92, 8dd726a): lane gene keys compared by upstream's `KEY_COMPARES`, read at the 0.9 floor
  (enricher included); the reply names its compare in that release.
- **Upstream RM441** (declared corrections, with RM399 and our S156) now proposed for its 0.10; the RM438 probe
  stays the path until then. Remote lane reads still wait on RM430 (upstream 0.9 zone).
- **Duty: milestones** (kit v0.1.187, `PM.md` of the kit): the `state` post in `#just-dna-registry>state` is kept
  from `docs/seats/PM_STATE.md` with `watchdog.py keep pm state '#just-dna-registry>state' docs/seats/PM_STATE.md`;
  rewrite it when the standing, a headline result or the next actions change. One post per landed result in
  `#just-dna-registry>milestones`. The repo is public: no machine names or paths in either. Links go to
  `github.com/dna-seq/just-dna-registry` (tags; there are no GitHub releases).
- **Upstream parked RM378** (coded strict errors): the strict-phrase match in *Next registry version* may be
  permanent (da9d8b8).
- **Strategy** (`docs/STRATEGY.md`): who it serves first (installers) and what it will not become are settled;
  nothing open.
- **Dream triaged** (2026-10-18 dream, `docs/DREAMS.md` §7, 89092ff): the row catalog plus a gene-level facet to
  the lead (637623436); the row catalog shipped as 0.31's variant-level catalog; nine ideas on `docs/TO_RESEARCH.md`.
- **Push works**; commits go by path, `git commit --only -- <paths>` (base, kit #286), after a race on
  2026-11-05 put a pm roadmap paragraph inside the liaison's 7e88e7d.
- **Kit pin and auto-mode rules are the lead's** since 183d3b1 (2026-11-22, `duties = "pin-mover automode-rules"`, the
  kit's seat-builder): the pm no longer moves the pin or runs `automode.py` on a kit release.

## Tools

Nothing the repo ran before the kit belongs to this seat: the triage scripts and wakers are the correspondence seat's (triage's until 2026-12-16). Kept
none, retired none, moved none.
