/* Rendering the dry-run reports. The rule: every count sits beside the sibling that says whether it
 * was measured. An empty `clin_sig_conflicts` next to `clin_sig_not_checked` is a different report
 * from an empty one next to nothing, and the terminal renderer once printed a green run over an
 * outage because a field reached only the JSON. `tests/test_ui.py` names the fields this must read. */

import { badge, chipList, copyText, fmtInt, h, kv, shortHash, tile, yesNo, type Child } from "./dom";
import type { CheckReport, EnrichmentReport, ErrorDetail, ValidationReport, VersionRef } from "./types";

// `carried` (format 0.7) is the subset of `warnings` no edit to the spec directory can clear — a
// limit of the tier, or a fact of a source. Marked rather than hidden, and by set membership rather
// than by matching prose, which is upstream's to reword. A publisher shown a wall of yellow with no
// way to tell which lines are theirs goes looking for a mistake that is not there; this is the check
// renderer's own "unchecked is not clean" rule pointed at the other half of a finding.
export function findings(
  report: Pick<ErrorDetail, "errors" | "errors_summary" | "warnings" | "info"> & { carried?: string[] },
): HTMLDivElement {
  const out = h("div");
  const carried = new Set(report.carried ?? []);
  for (const e of report.errors ?? []) out.append(h("div", { class: "finding err" }, h("span", { class: "mark" }, "✗"), h("span", {}, e)));
  const codes = Object.entries(report.errors_summary ?? {});
  if (codes.length) out.append(h("div", { class: "faint small" }, `error codes: ${codes.map(([code, n]) => `${code} ${n}`).join(", ")}`));
  for (const w of report.warnings ?? []) out.append(carried.has(w)
    ? h("div", { class: "finding info", title: "carried: no edit to the spec clears this" }, h("span", { class: "mark" }, "·"), h("span", {}, w))
    : h("div", { class: "finding warn" }, h("span", { class: "mark" }, "!"), h("span", {}, w)));
  for (const i of report.info ?? []) out.append(h("div", { class: "finding info" }, h("span", { class: "mark" }, "·"), h("span", {}, i)));
  if (!out.childElementCount) out.append(h("div", { class: "faint small" }, "no findings"));
  return out;
}

export function refList(refs: VersionRef[] | undefined): HTMLSpanElement {
  if (!refs || !refs.length) return h("span", { class: "faint" }, "none");
  return h("span", {}, refs.map((r, i) => [i ? ", " : "",
    h("a", { href: `#/m/${encodeURIComponent(r.namespace)}/${encodeURIComponent(r.name)}` }, `${r.namespace}/${r.name}@${r.version}${r.yanked ? " (yanked)" : ""}`)]));
}

export function validationView(report: ValidationReport, title = "Validation"): HTMLDivElement {
  const s = report.stats;
  const rows = Object.entries(s.table_rows);
  const signature = report.content_signature;
  return h("div", { class: "stack" },
    h("div", { class: "verdict" }, report.valid ? badge("good", "valid") : badge("bad", "invalid"),
      h("span", {}, title), badge("outline", report.strict ? "strict" : "lenient"),
      report.format_version ? badge("outline", `format ${report.format_version}`, "the just-dna-format these findings were graded against") : null),
    // Never conditioned on the verdict: a note that only appears beside a failure makes its own absence ambiguous.
    report.format_advisory ? h("div", { class: "warn-box small" }, report.format_advisory) : null,
    findings(report),
    h("div", { class: "tiles" }, tile(s.variant_count, "variants"), tile(s.unique_rsids, "unique rsIDs"), tile(s.study_count, "studies"), tile(s.gene_count, "genes")),
    rows.length ? h("div", { class: "chips" }, rows.map(([t, n]) => h("span", { class: "chip static" }, `${t}: ${fmtInt(n)}`))) : null,
    kv([
      ["spec name matches path", yesNo(report.name_matches_path)],
      ["content signature", signature
        ? h("span", { class: "mono", title: signature }, shortHash(signature, 28), h("button", { class: "small", style: "margin-left:6px", onclick: () => copyText(signature) }, "copy"))
        : h("span", { class: "faint" }, "not computed")],
      ["already published as", refList(report.published_as)],
      ["same data blocking a publish here", report.published_elsewhere.length
        ? h("span", {}, refList(report.published_elsewhere), " ", badge("bad", "409 duplicate_content on publish"))
        : h("span", { class: "faint" }, "none")],
      ["would publish (module level)", yesNo(report.would_publish_module_level)],
      ["genes", chipList(s.genes)], ["categories", chipList(s.categories)],
    ]));
}

type Field = [label: string, value: Child, flag?: boolean];

interface PassOptions { warnings?: string[]; unreachable?: string[]; retired?: string[]; skipped?: string | null; }

/** Every pass: the counts, and beside them the sibling that says whether the count was measured. */
function passBox(title: string, fields: Field[], opts: PassOptions = {}): HTMLDivElement {
  const unreachable = opts.unreachable ?? [];
  // Format 0.8 (RM361): a retired endpoint is not an outage. Its remedy is an enricher upgrade, not a re-run.
  const retired = opts.retired ?? [];
  const box = h("div", { class: "pass" });
  box.append(h("h4", {}, title,
    unreachable.length ? badge("bad", `${unreachable.length} source${unreachable.length === 1 ? "" : "s"} unreachable`, unreachable.join("\n")) : null,
    retired.length ? badge("warn", `${retired.length} source${retired.length === 1 ? "" : "s"} retired: upgrade the enricher`, retired.join("\n")) : null,
    opts.skipped ? badge("warn", opts.skipped) : null));
  const grid = h("div", { class: "fields" });
  for (const [k, v, flag] of fields) grid.append(h("div", { class: `f${flag ? " flag" : ""}` }, h("span", { class: "muted" }, k), h("b", {}, v)));
  box.append(grid);
  if (unreachable.length) box.append(h("div", { class: "small", style: "color:var(--bad);margin-top:6px" }, "unreachable: ", unreachable.join("; ")));
  if (opts.warnings?.length) box.append(h("div", { style: "margin-top:6px" }, opts.warnings.map((w) => h("div", { class: "finding warn" }, h("span", { class: "mark" }, "!"), h("span", {}, w)))));
  return box;
}

const n = (list: unknown[]): number => list.length;
function listOrNone(list: string[]): Child {
  return list.length ? h("span", { title: list.join("\n") }, `${list.length}: ${list.slice(0, 6).join(", ")}${list.length > 6 ? "…" : ""}`) : "0";
}
const notChecked = (reason: string | null): [Child, boolean] => (reason ? [badge("warn", reason), true] : ["— (checked)", false]);

// 0.40: dbSNP was out and the history lane gave the state, which may be older. Absent from an older server.
const byHistory = (s: { live_asked?: boolean | null; replayed?: boolean | null }): string =>
  s.live_asked === false ? " (from the history: live dbSNP did not answer)" : s.replayed ? " (stored earlier, for the dbSNP build in force)" : "";

export function enrichmentView(e: EnrichmentReport): HTMLDivElement {
  const out = h("div", { class: "stack" });
  out.append(h("div", { class: "row" }, badge("outline", `mode ${e.mode}`), badge(e.offline ? "muted" : "info", e.offline ? "offline (snapshots only)" : "online"),
    e.sources.length ? h("span", { class: "muted small" }, "sources: ", e.sources.join(", ")) : null));
  if (e.notes.length) out.append(h("div", {}, e.notes.map((x) => h("div", { class: "finding info" }, h("span", { class: "mark" }, "·"), h("span", {}, x)))));

  out.append(passBox("Resolution", [
    // 0.44: another organism. None of these sources was asked, so every zero below means not checked.
    ...(e.declined ? [["not checked", `species ${e.declined.species}: ${e.declined.source} cover human only`, true] as [string, Child, boolean]] : []),
    // Beside it, never instead: whether Ensembl's own species was asked where the rsIDs sit (upstream RM683).
    ...(e.species_link ? [["Ensembl, own species", `${e.species_link.species} on ${e.species_link.genome_build}: ${e.species_link.outcome}${e.species_link.served ? ` (serves ${e.species_link.served})` : ""}`, e.species_link.outcome !== "asked"] as [string, Child, boolean]] : []),
    // 0.45: zero variants makes the zero below mean nothing to resolve. Absent from an older server.
    ["unresolved", e.subjects === 0 ? "0 (no variant needed a position)" : listOrNone(e.unresolved), n(e.unresolved) > 0],
    // A key with no position says nothing about whether anybody asked: an unanswered request is not an absence.
    ["unreachable (never answered)", listOrNone(e.unreachable_rsids), n(e.unreachable_rsids) > 0],
    // Format 0.8: answered, but withheld. Only the first is transient; the other two are answers a re-run repeats.
    // The source has the rsID; the authored genotype cannot sit on what it offers (S85/RM382).
    ["genotype does not fit", listOrNone(e.allele_mismatches.map((m) => `${m.rsid} ${m.genotype} vs ${m.offered.join("|")}${m.strand_flip ? " (fits on the other strand)" : ""}`)), n(e.allele_mismatches) > 0],
    ["anchor base not read (re-run)", listOrNone(e.unanchored_rsids), n(e.unanchored_rsids) > 0],
    ["no variation at that rsID", listOrNone(e.non_nucleotide_rsids), n(e.non_nucleotide_rsids) > 0],
    // 0.46: another organism's rsIDs, by upstream's reason. Absent from an older server.
    ...([["no usable position", e.withheld_rsids], ["placed, with one left out", e.partially_withheld_rsids]] as [string, Record<string, string[]> | undefined][])
      .filter(([, by]) => Object.keys(by ?? {}).length > 0)
      .map(([label, by]) => [label, listOrNone(Object.entries(by ?? {}).map(([why, ids]) => `${why}: ${ids.join(", ")}`)), true] as [string, Child, boolean]),
    ["rejected by the reference", listOrNone(e.reference_rejected_loci), n(e.reference_rejected_loci) > 0],
    ["stale rsIDs", listOrNone(e.stale_rsids.map((s) => `${s.rsid} ${s.state}${s.current ? "→" + s.current : ""}${byHistory(s)}`)), n(e.stale_rsids) > 0],
    // 0.39 (format 0.12): a warning that does not refuse; `?? []` for a server before 0.39.
    ["rsID warnings", listOrNone((e.rsid_warnings ?? []).map((w) => `${w.rsid} (${w.state}): ${w.warning}${byHistory(w)}`)), n(e.rsid_warnings ?? []) > 0],
    ["PAR twins dropped", listOrNone(e.par_twins_dropped)],
    ["ref mismatches", listOrNone(e.ref_mismatches.map((r) => `${r.variant_key} claimed ${r.claimed} actual ${r.actual}`)), n(e.ref_mismatches) > 0],
  ]));

  const pl = e.placement;
  if (pl) {
    const [plCell, plFlag] = notChecked(pl.not_checked);
    out.append(passBox("Indel placement (second authority)", [
      ["witnesses", pl.witnesses.join(", ") || h("span", { class: "faint" }, "none loaded")],
      ["compared", `${fmtInt(pl.compared)} of ${fmtInt(pl.placed)}`, pl.placed > 0 && pl.compared === 0],
      ["contested", listOrNone(pl.contested), n(pl.contested) > 0],
      ["withheld (not written)", listOrNone(pl.withheld), n(pl.withheld) > 0],
      ["undecided", listOrNone(pl.undecided), n(pl.undecided) > 0],
      ["one witness only", listOrNone(pl.single_witness)],
      ["not asked", listOrNone(pl.not_asked), n(pl.not_asked) > 0],
      ["not checked", plCell, plFlag],
    ], { warnings: pl.notes }));
  }
  const sp = e.spelling;
  if (sp) out.append(passBox("Indel spelling", [
    ["judged", fmtInt(sp.checked)], ["could not settle", fmtInt(sp.unknown), sp.unknown > 0],
    ["fills left-aligned", listOrNone(sp.respelled)], ["authored spelling differs", listOrNone(sp.findings), n(sp.findings) > 0],
  ]));
  // 0.44: absent from an older server. A reason beside the list means the list is partial, not that it is empty.
  const del = e.spellable_deletions ?? [];
  const delUnread = e.spellable_deletions_not_checked ?? null;
  if (del.length || delUnread) out.append(passBox("Symbolic deletions the reference spells", [
    ["author as plain alleles", listOrNone(del.map((d) => `${d.chrom}:${d.start} ${d.token} is ${d.ref}>${d.alt}`)), n(del) > 0],
    ["not all checked", delUnread ?? "—", delUnread !== null],
  ]));

  const vrs = e.vrs;
  const unmintable = Object.entries(vrs.unmintable_reasons);
  out.append(passBox("VRS", [["alleles", fmtInt(vrs.alleles)], ["identified", fmtInt(vrs.identified)], ["complete", yesNo(vrs.complete, "not minted")],
    ["unmintable", unmintable.length ? unmintable.map(([k, v]) => `${k}: ${v}`).join(", ") : "0"]]));

  const cs = e.clin_sig_comparison;
  const [clinSigCell, clinSigFlag] = notChecked(e.clin_sig_not_checked);
  out.append(passBox("ClinVar clinical significance", [
    ["conflicts", listOrNone(e.clin_sig_conflicts.map((c) => `${c.variant_key} authored ${c.authored} vs clinvar ${c.clinvar}${c.opposed ? " (opposed)" : ""}`)), n(e.clin_sig_conflicts) > 0],
    ["not checked", clinSigCell, clinSigFlag],
    // 0.40: a check that ran can have asked nothing. Absent from an older server.
    ...(cs ? [["compared", `${fmtInt(cs.compared)} (no ClinVar record: ${fmtInt(cs.no_record)})`], ["never asked",
      cs.not_asked ? `${fmtInt(cs.not_asked)}: ${Object.entries(cs.not_asked_reasons).map(([k, v]) => `${v} ${k}`).join(", ")}` : "0", cs.not_asked > 0]] as Field[] : []),
  ]));

  // 0.40: every module naming an HLA allele is asked about; `findings: null` means nothing was compared.
  const hla = e.hla_assignment;
  if (hla) out.append(passBox("HLA allele names", [["names", fmtInt(hla.subjects)],
    ["not assigned", hla.findings === null ? "not compared" : fmtInt(hla.findings), hla.findings !== 0], ["release", hla.release ?? "—"],
    ["detail", hla.detail || "—"], ...(hla.notice ? [["source notice", hla.notice]] as Field[] : [])],
    { skipped: hla.skipped ? `not checked: ${hla.skipped}` : null }));

  const used = e.answer_usage ?? [];
  if (used.length) out.append(passBox("Stored and live answers", used.map((u) => [`${u.source} ${u.release ?? "(release not stated)"}`,
    u.store_enabled ? `${fmtInt(u.stored)} stored, ${fmtInt(u.live)} live` : `${fmtInt(u.live)} live (store off)`] as Field)));

  const f = e.frequencies;
  if (f) out.append(passBox("Frequencies (gnomAD)", [["covered", fmtInt(f.covered)], ["missing", listOrNone(f.missing), n(f.missing) > 0], ["uncovered", listOrNone(f.uncovered)],
    ["answered with an error (re-run)", listOrNone(f.unanswered ?? []), n(f.unanswered ?? []) > 0], ["sources", f.sources.join(", ") || "—"]],
    { warnings: f.warnings, unreachable: f.unreachable, retired: f.retired, skipped: f.skipped_offline ? "skipped: offline" : null }));

  const l = e.literature;
  if (l) out.append(passBox("Literature", [
    ["missing PMIDs", listOrNone(l.missing_pmids), n(l.missing_pmids) > 0], ["missing DOIs", listOrNone(l.missing_dois), n(l.missing_dois) > 0],
    ["DOI conflicts", listOrNone(l.doi_conflicts), n(l.doi_conflicts) > 0],
    // 0.40: found out of *checked*; a server before it sends no `quotes_checked`, so the old pair stands.
    ["quotes found", l.quotes_checked === undefined ? `${fmtInt(l.quotes_found)} of ${fmtInt(l.quotes_authored)} authored` : `${fmtInt(l.quotes_found)} of ${fmtInt(l.quotes_checked)} checked (${fmtInt(l.quotes_authored)} authored)`],
    ["quotes unchecked", `${fmtInt(l.quotes_unchecked)}${l.quotes_unexamined ? ` (${fmtInt(l.quotes_unexamined)} never read by any run)` : ""}`, l.quotes_unchecked > 0],
    // 0.46: looked for in the text and every supplementary file. The row after it is the misses a file could still answer.
    ["quote not in the article", listOrNone(l.quotes_not_found ?? []), n(l.quotes_not_found ?? []) > 0],
    ["not in the text, files not all searched", listOrNone(l.fulltext_misses ?? []), n(l.fulltext_misses ?? []) > 0],
    // 0.44: a quote not found on an article with unread files is unchecked. No names is upstream's "not even the list".
    ["supplementary files unread", listOrNone(Object.entries(l.unread_supplements ?? {}).flatMap(([cite, why]) =>
      Object.entries(why).map(([reason, files]) => `${cite}: ${reason}${files.length ? ` (${fmtInt(files.length)})` : ""}`))), Object.keys(l.unread_supplements ?? {}).length > 0],
    ["cited by DOI alone", `${fmtInt(l.citations_without_pmid ?? 0)} (${fmtInt(l.quotes_without_pmid ?? 0)} with a quote)`],
    ["DOIs no agency knows", listOrNone((l.doi_citations ?? []).filter((c) => c.exists === false).map((c) => c.doi)), (l.doi_citations ?? []).some((c) => c.exists === false)],
    // A title appears in its own fulltext, so the quote check cannot fail on one: found == authored and nothing was grounded.
    ["titles used as quotes", listOrNone(l.titles_as_quotes), n(l.titles_as_quotes) > 0]],
    { warnings: l.warnings, unreachable: l.unreachable, retired: l.retired, skipped: l.skipped_offline ? "skipped: offline" : null }));

  const id = e.identifiers;
  if (id) {
    const [lociCell, lociFlag] = notChecked(id.gene_loci_not_checked);
    out.append(passBox("Identifiers (EFO / HGNC)", [
      ["traits checked", fmtInt(id.checked_traits)], ["genes checked", fmtInt(id.checked_genes)],
      ["stale traits", listOrNone(id.stale_traits), n(id.stale_traits) > 0], ["stale genes", listOrNone(id.stale_genes), n(id.stale_genes) > 0],
      ["unchecked", listOrNone(id.unchecked), n(id.unchecked) > 0], ["gene loci off", listOrNone(id.gene_loci), n(id.gene_loci) > 0],
      ["gene loci not checked", lociCell, lociFlag],
      // C8: which tables were not read (absence is normal), and the PGS accessions this server cannot check yet.
      ["tables that would not parse", listOrNone(Object.entries(id.unreadable_tables).map(([t, why]) => `${t}: ${why}`)), Object.keys(id.unreadable_tables).length > 0],
      ["PGS accessions", id.pgs_ids.length ? `${id.pgs_ids.length}${id.pgs_not_checked ? ` (not checked: ${id.pgs_not_checked})` : ""}` : "none", !!id.pgs_not_checked],
      ["stale PGS accessions", listOrNone(id.stale_pgs), n(id.stale_pgs) > 0],
      ["clean", yesNo(id.clean, "cannot say")]],
      { warnings: id.warnings, unreachable: id.unreachable, retired: id.retired, skipped: id.skipped_offline ? "skipped: offline" : null }));
  }

  // 0.40: one authority's snapshot beside the module's claims. `compared: 0` with no difference found nothing out.
  for (const [title, leg] of [["Repeat bands (STRchive)", e.repeat_bands], ["Drug labels", e.drug_labels], ["Variant impact (AlphaGenome AVI)", e.variant_impact]] as const) {
    if (leg) out.append(passBox(title, [["compared", fmtInt(leg.compared), leg.compared === 0], ["differences", listOrNone(leg.findings), n(leg.findings) > 0],
      ["not comparable", leg.withheld_count > leg.withheld.length ? h("span", {}, `${fmtInt(leg.withheld_count)}, the first `, listOrNone(leg.withheld)) : listOrNone(leg.withheld), leg.withheld_count > 0], ...(Object.keys(leg.side_counts ?? {}).length ? [["threshold", listOrNone(Object.entries(leg.side_counts).map(([side, count]) => `${side} ${fmtInt(count)}`)), (leg.side_counts.straddles ?? 0) > 0] as Field] : []), ["release", leg.release ?? "—"]],
      { warnings: leg.warnings, unreachable: leg.unreachable, retired: leg.retired, skipped: leg.not_checked ? `not checked: ${leg.not_checked}` : null }));
  }
  const lv = e.litvar;
  if (lv) out.append(passBox("Papers per locus (LitVar)", [
    ...["allele", "position", "absent", "unchecked"].map((tier): Field => {
      const at = lv.loci.filter((x) => x.tier === tier);
      return [tier, listOrNone(at.map((x) => `${x.rsid}: ${x.detail}`)), tier === "unchecked" && at.length > 0];
    }), ["no rsID, not asked", listOrNone(lv.without_rsid), n(lv.without_rsid) > 0]],
    { warnings: lv.warnings, unreachable: lv.unreachable, retired: lv.retired, skipped: lv.skipped_offline ? "skipped: offline" : null }));

  const a = e.acmg;
  if (a) out.append(passBox("ACMG secondary findings", [
    ["list version", a.list_version ?? h("span", { class: "faint" }, "no list read")], ["checked", fmtInt(a.checked), a.checked === 0],
    ["mismatches", listOrNone(a.mismatches), n(a.mismatches) > 0], ["unverifiable", listOrNone(a.unverifiable), n(a.unverifiable) > 0], ["clean", yesNo(a.clean)]],
    { warnings: a.warnings, unreachable: a.unreachable, retired: a.retired }));

  const p = e.pgx;
  if (p) out.append(passBox("PGx function status", [
    ["conflicts", listOrNone(p.conflicts.map((c) => `${c.gene} ${c.allele}: authored ${c.authored ?? "?"} vs ${c.source} ${c.reported ?? "?"}`)), n(p.conflicts) > 0],
    ["sources consulted", p.sources.join(", ") || h("span", { class: "faint" }, "none")], ["skipped", listOrNone(p.skipped), n(p.skipped) > 0],
    ["routes", Object.entries(p.routes).map(([k, v]) => `${k}: ${v}`).join(", ") || "—"], ["declared use", p.declared_use + (Object.keys(p.recorded_use).length ? ` (recorded in the module: ${Object.entries(p.recorded_use).map(([k, v]) => `${k}=${v}`).join(", ")})` : "")],
    ["PharmVar", p.pharmvar_enabled ? "enabled" : "off"], ["offline", p.offline ? "yes" : "no"]],
    { warnings: p.warnings, unreachable: p.unreachable, retired: p.retired }));
  return out;
}

export function checkView(report: CheckReport): HTMLDivElement {
  const out = h("div", { class: "stack" });
  out.append(h("div", { class: "verdict" },
    report.would_publish ? h("span", { class: "badge good", style: "font-size:14px" }, "✓ would publish") : h("span", { class: "badge bad", style: "font-size:14px" }, "✗ would be refused"),
    h("span", { class: "muted small" }, `${report.elapsed_seconds.toFixed(1)}s`)));
  out.append(validationView(report.validation));
  out.append(h("hr"));
  if (report.enrichment) out.append(h("h3", {}, "Enrichment"), enrichmentView(report.enrichment));
  else out.append(h("div", { class: "warn-box" }, "Enrichment did not run", report.skipped_reason ? `: ${report.skipped_reason}` : "", ". Nothing below the validation line was checked."));
  return out;
}
