/* Response and request shapes, mirroring `src/just_dna_registry/models/api.py` (and `GroupInfo` from
 * `groups.py`). Field names are a contract: `tests/test_ui.py` reads each interface below and asserts
 * its field set equals the pydantic model's, so a field the server adds or drops fails the suite
 * until this file knows about it. Types are hand-kept and follow the annotations one-to-one.
 *
 * `ModuleManifest` is the format package's document; the page only walks it, so it stays opaque. */

export type ModuleManifest = Record<string, unknown>;

export interface CardStats {
  variant_count: number;
  study_count: number;
  gene_count: number;
  genes: string[];
  categories: string[];
  clinvar_count: number;
  pathogenic_count: number;
  benign_count: number;
  clin_sig_variant_counts: Record<string, number> | null;
}

export interface ResolutionInfo {
  mode: string | null;
  fully_resolved: boolean;
  trusted: boolean | null;
  vrs_alleles: number;
  vrs_alleles_identified: number;
  vrs_complete: boolean | null;
  resolution_subjects: number | null;
  positional_rows: number | null;
  positional_rows_placed: number | null;
  expanded_keys: number | null;
  expanded_rows: number | null;
  sources: string[];
  signature: string | null;
}

export interface LicensingInfo {
  commercial_use: boolean | null;
  redistribution: boolean | null;
  share_alike_layers: string[];
  noncommercial_layers: string[];
  nonredistributable_layers: string[];
  unknown_terms_sources: string[];
  licenses: string[];
  attributions: string[];
  declared_uses: string[];
}

export interface DraftedSource {
  source: string;
  dataset: string | null;
}

export interface WeightingInfo {
  scale: string | null;
  method: string | null;
  note: string | null;
}

export interface GwasEffectsInfo {
  row_count: number;
  variant_count: number;
  with_effect_allele: number;
  without_effect_allele: number;
  measures: string[];
  units: string[];
  traits: string[];
  sources: string[];
  datasets: string[];
}

export interface VerificationCheck {
  check: string;
  subjects: number;
  findings: number;
  skipped: string | null;
  detail: string | null;
  source: string | null;
  release: string | null;
  checked_at: string | null;
  checked_source: string | null;
  witness_source: string | null;
  independence: string | null;
  undecided: number | null;
  drafted_copies: number | null;
  missing_ref_count: number | null;
  agreement_is_evidence: boolean | null;
  written_here: boolean | null;
}

export interface VerificationInfo {
  closed: boolean;
  closed_at: string | null;
  closed_by: string | null;
  producer: string | null;
  produced_at: string | null;
  checks: VerificationCheck[];
}

export interface ClinSigConcordanceInfo {
  row_count: number;
  call_count: number;
  opposed_count: number;
  unchecked_count: number;
  authorities: string[];
  datasets: string[];
  concordance_states: string[];
  authored_positions: string[];
}

export interface FactTablesInfo {
  gene_validity: boolean;
  clinical_assertions: boolean;
  gwas_effects: boolean;
  frequencies: boolean;
  weighting_declared: boolean;
  heritability: boolean;
  condition_facts: boolean;
  ancestry_panel: boolean;
}

export interface ModuleCard {
  namespace: string;
  name: string;
  title: string;
  description: string;
  // The registry-held override; render `short_description ?? description`. `null` is *no override*
  // and `""` is a deliberately blank one — two states, and a `||` here would collapse them.
  short_description: string | null;
  icon: string;
  icon_set: string;
  color: string;
  logo_url: string | null;
  latest_version: string | null;
  genome_build: string;
  species: SpeciesInfo;
  license: string | null;
  owner: string | null;
  stats: CardStats;
  downloads: number;
  stars: number;
  views: number;
  created_at: string;
  updated_at: string;
  starred_by_me: boolean;
  featured: boolean;
  review_count: number;
  avg_rating: number | null;
  curated: boolean;
  author_funding_url: string | null;
  org_funding_url: string | null;
  resolution: ResolutionInfo;
  licensing: LicensingInfo;
  facts: FactTablesInfo;
}

export interface SpeciesInfo {
  species: number | null;
  name: string | null;
  source: string;
}

export interface VersionSummary {
  version: string;
  artifact_digest: string;
  content_signature: string | null;
  genome_build: string | null;
  species: SpeciesInfo;
  compile_success: boolean;
  yanked: boolean;
  signed: boolean;
  needs_upgrade: boolean;
  resolution: ResolutionInfo;
  downloads: number;
  created_at: string;
  changelog: string;
  manifest_url: string;
  toolchain: Record<string, string> | null;
  digest_moved_by_toolchain: boolean | null;
}

export interface ModuleDetail extends ModuleCard {
  readme: string;
  versions: VersionSummary[];
  latest_manifest: ModuleManifest | null;
  verification: VerificationInfo | null;
  weighting: WeightingInfo | null;
  gwas_effects: GwasEffectsInfo | null;
  clin_sig_concordance: ClinSigConcordanceInfo | null;
  authority_precedence: string[];
  drafted_from: DraftedSource[] | null;
}

export interface NamespaceMembership {
  namespace: string;
  role: string;
  via: string;
}

export interface OrgMembership {
  org: string;
  role: string;
}

export interface WhoAmI {
  account: string;
  namespaces: string[];
  type: string;
  display_name: string | null;
  avatar_url: string | null;
  funding_url: string | null;
  email: string | null;
  site_admin: boolean;
  member_of: NamespaceMembership[];
  orgs: OrgMembership[];
}

export interface ProfileUpdate {
  email: string | null;
  display_name: string | null;
  avatar_url: string | null;
  funding_url: string | null;
}

export interface MemberEntry {
  account: string;
  role: string;
}

export interface MemberList {
  namespace: string;
  members: MemberEntry[];
}

export interface StarStatus {
  namespace: string;
  name: string;
  stars: number;
  starred_by_me: boolean;
}

export interface ReviewRequest {
  rating: number;
  verdict: string | null;
  notes: string | null;
}

export interface Review {
  reviewer: string;
  version: string;
  rating: number;
  verdict: string | null;
  notes: string | null;
  highlighted: boolean;
  created_at: string;
  updated_at: string;
}

export interface VersionRef {
  namespace: string;
  name: string;
  version: string;
  yanked: boolean;
}

export interface SpecStats extends CardStats {
  unique_rsids: number;
  module_name: string | null;
  table_rows: Record<string, number>;
}

export interface ValidationReport {
  valid: boolean;
  strict: boolean;
  errors: string[];
  errors_summary: Record<string, number>;
  warnings: string[];
  carried: string[];
  warnings_summary: Record<string, number>;
  info: string[];
  stats: SpecStats;
  format_version: string | null;
  format_advisory: string | null;
  content_signature: string | null;
  name_matches_path: boolean;
  published_as: VersionRef[];
  published_elsewhere: VersionRef[];
  would_publish_module_level: boolean;
}

export interface RefMismatchEntry {
  variant_key: string;
  chrom: string;
  start: number;
  claimed: string;
  actual: string;
  genome_build: string;
  shift: number | null;
}

export interface ClinSigConflictEntry {
  variant_key: string;
  chrom: string;
  start: number;
  authored: string;
  clinvar: string;
  condition: string | null;
  opposed: boolean;
  confidence: string;
}

export interface StaleRsidEntry {
  rsid: string;
  state: string;
  current: string | null;
  fatal: boolean;
  live_asked: boolean | null;
  replayed: boolean | null;
}

export interface RsidWarningEntry {
  rsid: string;
  state: string;
  code: string | null;
  warning: string;
  live_asked: boolean | null;
  replayed: boolean | null;
}

export interface HlaAssignmentSummary {
  subjects: number;
  findings: number | null;
  skipped: string | null;
  detail: string;
  release: string | null;
  notice: string | null;
}

export interface AnswerUsageEntry {
  source: string;
  release: string | null;
  stored: number;
  live: number;
  store_enabled: boolean;
}

export interface DoiCitationEntry {
  doi: string;
  exists: boolean | null;
  asked: boolean;
  title: string | null;
  agency: string | null;
}

export interface VrsCoverage {
  alleles: number;
  identified: number;
  complete: boolean | null;
  unmintable_reasons: Record<string, number>;
}

export interface FrequencyCheck {
  covered: number;
  missing: string[];
  uncovered: string[];
  unanswered: string[];
  sources: string[];
  skipped_offline: boolean;
  unreachable: string[];
  retired: string[];
  warnings: string[];
}

export interface LiteratureCheck {
  missing_pmids: string[];
  missing_dois: string[];
  doi_conflicts: string[];
  quotes_authored: number;
  quotes_found: number;
  quotes_unchecked: number;
  quotes_checked: number;
  quotes_unexamined: number;
  quotes_without_pmid: number;
  citations_without_pmid: number;
  doi_citations: DoiCitationEntry[];
  fulltext_misses: string[];
  quotes_not_found: string[];
  unread_supplements: Record<string, Record<string, string[]>>;
  titles_as_quotes: string[];
  skipped_offline: boolean;
  unreachable: string[];
  retired: string[];
  warnings: string[];
}

export interface ThresholdSideEntry {
  variant: string;
  side: string;
  tier: string;
  phred_lo: number;
  phred_hi: number;
  phred: number | null;
}

export interface LaneAgreementCheck {
  release: string | null;
  compared: number;
  not_checked: string | null;
  findings: string[];
  withheld: string[];
  withheld_count: number;
  sides: ThresholdSideEntry[];
  side_counts: Record<string, number>;
  unreachable: string[];
  retired: string[];
  warnings: string[];
}

export interface LitvarLocus {
  rsid: string;
  asked_tier: string;
  tier: string;
  reason: string;
  detail: string;
  position_pmids: number | null;
  allele_pmids: number | null;
  position_only_pmids: number | null;
}

export interface LitvarCheck {
  loci: LitvarLocus[];
  without_rsid: string[];
  skipped_offline: boolean;
  unreachable: string[];
  retired: string[];
  warnings: string[];
}

export interface AcmgCheck {
  list_version: string | null;
  checked: number;
  mismatches: string[];
  unverifiable: string[];
  clean: boolean;
  unreachable: string[];
  retired: string[];
  warnings: string[];
}

export interface FunctionConflictEntry {
  gene: string;
  allele: string;
  authored: string | null;
  reported: string | null;
  source: string;
}

export interface PgxCheck {
  conflicts: FunctionConflictEntry[];
  skipped: string[];
  warnings: string[];
  sources: string[];
  routes: Record<string, string>;
  unreachable: string[];
  retired: string[];
  offline: boolean;
  declared_use: string;
  recorded_use: Record<string, string>;
  pharmvar_enabled: boolean;
}

export interface IdentifierCheck {
  checked_traits: number;
  checked_genes: number;
  stale_traits: string[];
  stale_genes: string[];
  unchecked: string[];
  gene_loci: string[];
  gene_loci_not_checked: string | null;
  unreachable: string[];
  retired: string[];
  clean: boolean | null;
  trait_tables_not_read: Record<string, string>;
  gene_tables_not_read: Record<string, string>;
  unreadable_tables: Record<string, string>;
  pgs_ids: string[];
  stale_pgs: string[];
  pgs_not_checked: string | null;
  skipped_offline: boolean;
  warnings: string[];
}

export interface AlleleMismatchEntry {
  rsid: string;
  genotype: string;
  loci: string[];
  offered: string[];
  strand_flip: boolean;
}

export interface ClinSigComparisonSummary {
  compared: number;
  no_record: number;
  not_asked: number;
  not_asked_reasons: Record<string, number>;
}

export interface PlacementSummary {
  witnesses: string[];
  compared: number;
  placed: number;
  contested: string[];
  withheld: string[];
  undecided: string[];
  single_witness: string[];
  not_asked: string[];
  not_checked: string | null;
  notes: string[];
}

export interface SpellableDeletionEntry {
  chrom: string;
  start: number;
  token: string;
  ref: string;
  alt: string;
}

export interface SpellingSummary {
  checked: number;
  unknown: number;
  respelled: string[];
  findings: string[];
}

export interface SpeciesDeclined {
  pass_name: string;
  source: string;
  species: number;
}

export interface SpeciesLinkReport {
  species: string;
  genome_build: string;
  served: string | null;
  outcome: string;
}

export interface EnrichmentReport {
  mode: string;
  offline: boolean;
  declined: SpeciesDeclined | null;
  species_link: SpeciesLinkReport | null;
  subjects: number | null;
  unresolved: string[];
  unreachable_rsids: string[];
  allele_mismatches: AlleleMismatchEntry[];
  unanchored_rsids: string[];
  non_nucleotide_rsids: string[];
  reference_rejected_loci: string[];
  withheld_rsids: Record<string, string[]>;
  partially_withheld_rsids: Record<string, string[]>;
  placement: PlacementSummary | null;
  spelling: SpellingSummary | null;
  spellable_deletions: SpellableDeletionEntry[];
  spellable_deletions_not_checked: string | null;
  ref_mismatches: RefMismatchEntry[];
  clin_sig_conflicts: ClinSigConflictEntry[];
  clin_sig_not_checked: string | null;
  clin_sig_comparison: ClinSigComparisonSummary | null;
  stale_rsids: StaleRsidEntry[];
  rsid_warnings: RsidWarningEntry[];
  hla_assignment: HlaAssignmentSummary | null;
  answer_usage: AnswerUsageEntry[];
  par_twins_dropped: string[];
  vrs: VrsCoverage;
  sources: string[];
  notes: string[];
  frequencies: FrequencyCheck | null;
  literature: LiteratureCheck | null;
  identifiers: IdentifierCheck | null;
  acmg: AcmgCheck | null;
  pgx: PgxCheck | null;
  repeat_bands: LaneAgreementCheck | null;
  drug_labels: LaneAgreementCheck | null;
  variant_impact: LaneAgreementCheck | null;
  litvar: LitvarCheck | null;
}

export interface CheckReport {
  validation: ValidationReport;
  enrichment: EnrichmentReport | null;
  skipped_reason: string | null;
  would_publish: boolean;
  elapsed_seconds: number;
}

export interface LookupBatch {
  digests: string[];
  signatures: string[];
}

export interface LookupMatch {
  digest: string | null;
  signature: string | null;
  matches: VersionRef[];
}

export interface LookupBatchResponse {
  results: LookupMatch[];
}

export interface GroupInfo {
  key: string;
  label: string;
  description: string;
}

export interface CacheLaneStatus {
  name: string;
  serves: string;
  state: string;
  release: string | null;
  release_unreadable: boolean;
  unreadable_reason: string | null;
  stale_reason: string | null;
  partial_reason: string | null;
  route: string;
  route_reason: string | null;
  build_command: string | null;
  licence_gated: boolean;
  licence: Record<string, string | boolean | null>[] | null;
  licence_reason: string | null;
  table_terms: Record<string, Record<string, string | boolean | null>> | null;
  licence_skip: string | null;
  read_here: boolean;
  readers: string[] | null;
  proxied: string | null;
  group: string | null;
  configured: boolean;
  parents: string[];
  approx_mb: number | null;
  provision_lanes: string[];
  provision_mb: number | null;
}

export interface ProxyLiveLeg {
  upstream: string;
  open: boolean;
  closed_because: string | null;
  setting: string;
  passes: string[];
  hint_flags: string[];
}

export interface CacheStatusReport {
  enricher_available: boolean;
  declared_use: string;
  lanes: CacheLaneStatus[];
  proxy_live_legs: ProxyLiveLeg[] | null;
}

// ── Shapes with no pydantic model (plain dict responses and the two ops endpoints) ─────────────

export interface Page<T> { items: T[]; total: number; page: number; per_page: number; }

export interface HealthBody {
  status: string;
  version: string;
  storage: string;
  mode: string;
  uptime_seconds: number;
  enrichment: { active: number; queued: number; limit: number };
  catalog: { modules: number; versions: number; yanked: number; namespaces: number } | null;
  degraded_reason?: string;
}

export interface VersionInfo { registry: string; format: string | null; api: string; mode?: string; }

export interface FileDescriptor { name: string; url: string; sha256: string; size: number; }
export interface FilesListing { digest: string; files: FileDescriptor[]; }
export interface LogsListing { items: FileDescriptor[]; }

export interface NamespaceAvailability {
  namespace: string;
  valid: boolean;
  available: boolean;
  requires_allow_test_data: boolean;
  warnings: string[];
  /** Names this namespace renamed away from (0.29); they resolve here. */
  aliases: string[];
}
export interface ClaimResult { namespace: string; owner: string; already_owned: boolean; warnings: string[]; }
export interface RegisterResult { token: string; account: string; namespaces: string[]; member_of?: NamespaceMembership[]; orgs?: OrgMembership[]; warnings?: string[]; }
export interface ChangelogResult { namespace: string; name: string; version: string; changelog: string; }
export interface YankResult { namespace: string; name: string; version: string; yanked: boolean; }
export interface ReadmeResult { namespace: string; name: string; version: string; readme: string; }

/** The structured `detail` publish and the dry runs put on a 4xx (see API-REFERENCE *Errors*). */
export interface ErrorDetail {
  error?: string;
  errors?: string[];
  errors_summary?: Record<string, number>;
  warnings?: string[];
  info?: string[];
  format_advisory?: string | null;
  missing?: string[];
  [extra: string]: unknown;
}
