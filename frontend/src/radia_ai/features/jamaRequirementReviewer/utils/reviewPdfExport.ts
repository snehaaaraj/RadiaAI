/**
 * Generates exportable PDF reports for requirement reviews.
 *
 * Used by both Single Review (one requirement, one result) and Set Review
 * (many requirements, one result each - exportable individually or as a
 * single consolidated PDF covering every reviewed requirement in the set).
 *
 * Each requirement section mirrors the on-screen review result: the original
 * Title / Description / Rationale, scores, the suggested changes, and for every
 * suggestion the Skillz rule or standards document (SharePoint) it came from.
 */
import jsPDF from 'jspdf';
import autoTable, { type RowInput, type Styles } from 'jspdf-autotable';
import type {
  CategoryResult,
  FinalRecommendation,
  FindingContribution,
  ReviewFinding,
  RequirementReviewResponse,
  SkillzRuleReference,
} from '@/types/api';
import { getReviewQualityScore, getCategoryScore } from '@/utils/reviewQuality';
import { CONTRIBUTION_STATUS_LABEL, findingSourceLabel } from './recommendationEvidence';
import { formatReviewDuration } from './reviewDuration';

export interface ReviewPdfMetadataItem {
  label: string;
  value: string | number;
}

export interface ReviewPdfSection {
  /** Human-readable requirement identifier shown in the section heading. */
  requirementId: string;
  requirementTitle?: string;
  /** Text that was sent for review; used when the result does not echo it back. */
  requirementText?: string;
  result: RequirementReviewResponse;
  metadata?: ReviewPdfMetadataItem[];
}

export interface ReviewSetPdfDetails {
  setId?: string | null;
  sourceFilename?: string | null;
}

const PAGE_MARGIN = 40;
const BRAND_BLUE: [number, number, number] = [27, 79, 216];
const LABEL_FILL: [number, number, number] = [243, 246, 252];
const BODY_STYLES: Partial<Styles> = { fontSize: 9, cellPadding: 4, overflow: 'linebreak', valign: 'top' };
const HEAD_STYLES: Partial<Styles> = { fillColor: BRAND_BLUE, textColor: 255, fontStyle: 'bold' };
const TABLE_MARGIN = { left: PAGE_MARGIN, right: PAGE_MARGIN, top: PAGE_MARGIN, bottom: PAGE_MARGIN + 14 };

// ---------------------------------------------------------------------------
// Text safety
// ---------------------------------------------------------------------------

/**
 * jsPDF's built-in fonts only encode Windows-1252. Any other character makes jsPDF
 * draw the whole line letter-spaced with wrong widths, so it is not wrapped and
 * runs off the page. Map common symbols to ASCII and replace anything else.
 */
const SYMBOL_REPLACEMENTS: Record<string, string> = {
  '\u2264': '<=',
  '\u2265': '>=',
  '\u2260': '!=',
  '\u2248': '~',
  '\u2212': '-',
  '\u2010': '-',
  '\u2011': '-',
  '\u2012': '-',
  '\u2015': '-',
  '\u2043': '-',
  '\u2192': '->',
  '\u2190': '<-',
  '\u2194': '<->',
  '\u21D2': '=>',
  '\u21D0': '<=',
  '\u2713': 'OK',
  '\u2714': 'OK',
  '\u2717': 'X',
  '\u2718': 'X',
  '\u25CF': '\u2022',
  '\u25E6': '\u2022',
  '\u2023': '\u2022',
  '\u2219': '\u2022',
  '\u00AD': '',
  '\u200B': '',
  '\u200C': '',
  '\u200D': '',
  '\u2060': '',
  '\uFEFF': '',
  '\u2028': '\n',
  '\u2029': '\n',
  '\t': ' ',
};
const WIN_1252_EXTRAS = new Set(
  '\u20AC\u201A\u0192\u201E\u2026\u2020\u2021\u02C6\u2030\u0160\u2039\u0152\u017D\u2018\u2019\u201C\u201D\u2022\u2013\u2014\u02DC\u2122\u0161\u203A\u0153\u017E\u0178'
);

function isEncodable(char: string): boolean {
  const code = char.codePointAt(0) ?? 0;
  return (
    char === '\n' ||
    (code >= 0x20 && code <= 0x7e) ||
    (code >= 0xa1 && code <= 0xff) ||
    WIN_1252_EXTRAS.has(char)
  );
}

/** Makes text safe for jsPDF's standard fonts so it wraps within the page. */
export function pdfText(value: string | number | null | undefined): string {
  if (value == null) return '';
  let out = '';
  for (const char of String(value).replace(/\r\n?/g, '\n')) {
    if (char in SYMBOL_REPLACEMENTS) {
      out += SYMBOL_REPLACEMENTS[char];
    } else if (isEncodable(char)) {
      out += char;
    } else if (/\s/u.test(char)) {
      out += ' ';
    } else {
      const decomposed = char.normalize('NFKD').replace(/\p{M}/gu, '');
      out += decomposed && [...decomposed].every(isEncodable) ? decomposed : '?';
    }
  }
  return out;
}

// ---------------------------------------------------------------------------
// Requirement fields
// ---------------------------------------------------------------------------

export interface RequirementFields {
  title?: string;
  description?: string;
  rationale?: string;
}

const FIELD_LABEL_PATTERN = /(^|\n)[ \t]*(title|description|rationale)[ \t]*:[ \t]*/gi;

/** Splits normalized "Title: ... Description: ... Rationale: ..." text into its fields. */
export function splitRequirementFields(text: string | null | undefined): RequirementFields {
  const source = (text ?? '').trim();
  if (!source) return {};
  const matches = [...source.matchAll(FIELD_LABEL_PATTERN)];
  if (matches.length === 0) return { description: source };

  const fields: RequirementFields = {};
  matches.forEach((match, i) => {
    const key = match[2].toLowerCase() as keyof RequirementFields;
    const start = (match.index ?? 0) + match[0].length;
    const end = i + 1 < matches.length ? matches[i + 1].index ?? source.length : source.length;
    const value = source.slice(start, end).trim();
    if (value && !fields[key]) fields[key] = value;
  });
  const preamble = source.slice(0, matches[0].index ?? 0).trim();
  if (preamble && !fields.description) fields.description = preamble;
  return fields;
}

// ---------------------------------------------------------------------------
// Layout helpers
// ---------------------------------------------------------------------------

function contentWidth(doc: jsPDF): number {
  return doc.internal.pageSize.getWidth() - PAGE_MARGIN * 2;
}

/** jsPDF slightly underestimates text widths, so free text wraps a little short of the margin. */
function wrapWidth(doc: jsPDF): number {
  return contentWidth(doc) - 12;
}

function lastTableY(doc: jsPDF): number {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  return (doc as any).lastAutoTable.finalY;
}

function ensureSpace(doc: jsPDF, cursorY: number, needed = 70): number {
  if (cursorY > doc.internal.pageSize.getHeight() - TABLE_MARGIN.bottom - needed) {
    doc.addPage();
    return PAGE_MARGIN;
  }
  return cursorY;
}

function addHeading(doc: jsPDF, title: string, subtitle: string | undefined, cursorY: number): number {
  doc.setFont('helvetica', 'bold');
  doc.setFontSize(16);
  const titleLines = doc.splitTextToSize(pdfText(title), wrapWidth(doc));
  doc.text(titleLines, PAGE_MARGIN, cursorY);
  cursorY += titleLines.length * 20;
  if (subtitle) {
    doc.setFont('helvetica', 'normal');
    doc.setFontSize(10);
    doc.setTextColor(90);
    const subtitleLines = doc.splitTextToSize(pdfText(subtitle), wrapWidth(doc));
    doc.text(subtitleLines, PAGE_MARGIN, cursorY);
    doc.setTextColor(0);
    cursorY += subtitleLines.length * 12 + 6;
  }
  return cursorY;
}

/** Draws a wrapped section title and returns the Y where its content should start. */
function addSectionTitle(doc: jsPDF, cursorY: number, title: string): number {
  cursorY = ensureSpace(doc, cursorY);
  doc.setFont('helvetica', 'bold');
  doc.setFontSize(12);
  doc.setTextColor(...BRAND_BLUE);
  const lines = doc.splitTextToSize(pdfText(title), wrapWidth(doc));
  doc.text(lines, PAGE_MARGIN, cursorY);
  doc.setTextColor(0);
  return cursorY + (lines.length - 1) * 14 + 8;
}

function addNote(doc: jsPDF, cursorY: number, note: string): number {
  doc.setFont('helvetica', 'italic');
  doc.setFontSize(9);
  doc.setTextColor(90);
  const lines = doc.splitTextToSize(pdfText(note), wrapWidth(doc));
  cursorY = ensureSpace(doc, cursorY + 4, lines.length * 11);
  doc.text(lines, PAGE_MARGIN, cursorY + 6);
  doc.setTextColor(0);
  doc.setFont('helvetica', 'normal');
  return cursorY + lines.length * 11 + 12;
}

/** Two-column label/value table. Empty values are skipped. */
function addKeyValueTable(
  doc: jsPDF,
  cursorY: number,
  rows: [string, string | null | undefined][],
  heading?: string
): number {
  const body = rows
    .filter((row): row is [string, string] => !!row[1] && row[1].trim().length > 0)
    .map(([label, value]) => [pdfText(label), pdfText(value)]);
  if (body.length === 0) return cursorY;
  autoTable(doc, {
    startY: cursorY,
    theme: 'grid',
    head: heading ? [[{ content: pdfText(heading), colSpan: 2 }]] : undefined,
    body,
    styles: BODY_STYLES,
    headStyles: HEAD_STYLES,
    columnStyles: { 0: { fontStyle: 'bold', cellWidth: 125, fillColor: LABEL_FILL } },
    margin: TABLE_MARGIN,
  });
  return lastTableY(doc) + 12;
}

function addGridTable(
  doc: jsPDF,
  cursorY: number,
  head: string[],
  body: (string | null | undefined)[][],
  columnWidths: Record<number, number> = {}
): number {
  autoTable(doc, {
    startY: cursorY,
    theme: 'grid',
    head: [head.map(pdfText)],
    body: body.map((row) => row.map((cell) => pdfText(cell))) as RowInput[],
    styles: BODY_STYLES,
    headStyles: HEAD_STYLES,
    columnStyles: Object.fromEntries(
      Object.entries(columnWidths).map(([index, width]) => [index, { cellWidth: width }])
    ),
    margin: TABLE_MARGIN,
  });
  return lastTableY(doc) + 14;
}

// ---------------------------------------------------------------------------
// Labels
// ---------------------------------------------------------------------------

const CATEGORY_LABEL_MAP: Record<string, string> = {
  language: 'Language',
  structure: 'Structure',
  verifiability: 'Verifiability',
  certification: 'Certification',
};

function categoryLabel(category: string): string {
  const key = category.trim().toLowerCase();
  return (
    CATEGORY_LABEL_MAP[key] ??
    category
      .split(/[_\s-]+/)
      .filter(Boolean)
      .map((part) => part[0].toUpperCase() + part.slice(1))
      .join(' ')
  );
}

function categoryScoreLabel(category: CategoryResult): string {
  if (category.status === 'Not Evaluated') return 'Not scored';
  return `${getCategoryScore(category).toFixed(1)} / 10`;
}

const RECOMMENDATION_STATUS_LABEL: Record<FinalRecommendation['status'], string> = {
  ready: 'Ready to replace',
  needs_review: 'Needs review',
  no_change: 'No change needed',
  failed: 'Not generated',
};

function findingId(finding: ReviewFinding, index: number): string {
  return finding.finding_id ?? `F${index + 1}`;
}

function skillzRuleFor(finding: ReviewFinding, rulesById: Map<string, SkillzRuleReference>): SkillzRuleReference | null {
  return rulesById.get(finding.reference) ?? rulesById.get(finding.rule) ?? null;
}

function skillzRuleLabel(ruleId: string, rulesById: Map<string, SkillzRuleReference>): string {
  const rule = rulesById.get(ruleId);
  if (!rule) return `Skillz ${ruleId}`;
  return `Skillz ${rule.rule_id} - ${rule.title} (${rule.document})`;
}

function sourceKindLabel(finding: ReviewFinding, skillzRule: SkillzRuleReference | null): string {
  if (finding.source_type === 'skillz_rule' || skillzRule) return 'Skillz rule document';
  const url = finding.reference_url ?? '';
  return /sharepoint\./i.test(url) ? 'Standards document (SharePoint)' : 'Standards document';
}

function sourceDocumentLabel(finding: ReviewFinding, skillzRule: SkillzRuleReference | null): string {
  if (skillzRule) return `${skillzRule.document} - rule ${skillzRule.rule_id}: ${skillzRule.title}`;
  const location = finding.source_page
    ? `page ${finding.source_page}`
    : finding.source_section
      ? finding.source_section
      : '';
  const name = finding.reference_title ?? finding.reference;
  const reference = finding.reference_title && finding.reference !== finding.reference_title
    ? ` [${finding.reference}]`
    : '';
  return `${name}${reference}${location ? `, ${location}` : ''}`;
}

function treatmentLabel(
  contribution: FindingContribution | undefined,
  recommendation: FinalRecommendation | null | undefined,
  rulesById: Map<string, SkillzRuleReference>
): string {
  if (!contribution) {
    return recommendation ? 'Not part of the final recommendation' : 'Final recommendation not generated';
  }
  const overriddenBy = contribution.overridden_by_rule_ids
    .map((ruleId) => skillzRuleLabel(ruleId, rulesById))
    .join('; ');
  const duplicateOf = contribution.duplicate_of ? ` (duplicate of ${contribution.duplicate_of})` : '';
  return `${CONTRIBUTION_STATUS_LABEL[contribution.status]}${duplicateOf}${overriddenBy ? ` - ${overriddenBy}` : ''}`;
}

// ---------------------------------------------------------------------------
// Sections
// ---------------------------------------------------------------------------

function addReviewDetails(doc: jsPDF, cursorY: number, section: ReviewPdfSection): number {
  const { result } = section;
  const completion = result.completion.status === 'complete'
    ? 'Complete'
    : `${result.completion.status}${result.completion.message ? ` - ${result.completion.message}` : ''}`;
  cursorY = addSectionTitle(doc, cursorY, 'Review details');
  return addKeyValueTable(doc, cursorY, [
    ...(section.metadata ?? []).map((m): [string, string] => [m.label, String(m.value)]),
    ['Review ID', result.review_id ?? 'Not recorded'],
    ['Overall status', result.overall],
    ['Completion', completion],
    ['Time taken', result.duration_ms != null ? formatReviewDuration(result.duration_ms) : null],
  ]);
}

function addOriginalRequirement(doc: jsPDF, cursorY: number, section: ReviewPdfSection): number {
  const fields = splitRequirementFields(section.result.requirement_text ?? section.requirementText);
  const description = fields.description ?? section.result.final_recommendation?.original_description;
  cursorY = addSectionTitle(doc, cursorY, 'Original requirement');
  return addKeyValueTable(doc, cursorY, [
    ['Title', fields.title ?? section.requirementTitle ?? 'Not provided'],
    ['Description', description || 'Not provided'],
    ['Rationale', fields.rationale ?? 'Not provided'],
  ]);
}

function addScores(doc: jsPDF, cursorY: number, result: RequirementReviewResponse): number {
  cursorY = addSectionTitle(
    doc,
    cursorY,
    `Score - overall ${getReviewQualityScore(result.category_results).toFixed(1)} / 10`
  );
  if (result.category_results.length === 0) return addNote(doc, cursorY, 'No categories were scored.');
  return addGridTable(
    doc,
    cursorY,
    ['Category', 'Score', 'Status'],
    result.category_results.map((c) => [categoryLabel(c.category), categoryScoreLabel(c), c.status]),
    { 1: 90, 2: 140 }
  );
}

function addSuggestedChanges(
  doc: jsPDF,
  cursorY: number,
  recommendation: FinalRecommendation | null | undefined,
  rulesById: Map<string, SkillzRuleReference>
): number {
  cursorY = addSectionTitle(doc, cursorY, 'Suggested changes');
  if (!recommendation) {
    return addNote(doc, cursorY, 'No final recommendation was generated for this review. See the individual suggestions below.');
  }

  const recommended = recommendation.status === 'no_change'
    ? 'No change needed - the original description already satisfies the review rules.'
    : recommendation.recommended_description ?? recommendation.failure_message ?? 'Not generated';
  const skillzPackage = [recommendation.skillz_package, recommendation.skillz_revision && `revision ${recommendation.skillz_revision}`]
    .filter(Boolean)
    .join(', ');
  cursorY = addKeyValueTable(doc, cursorY, [
    ['Status', RECOMMENDATION_STATUS_LABEL[recommendation.status]],
    ['Recommended description', recommended],
    ['Summary of changes', recommendation.summary],
    ['Skillz', recommendation.skillz_status_message || recommendation.skillz_status],
    ['Skillz document set', skillzPackage],
    ['Skillz source', recommendation.skillz_source_url],
  ]);

  if (recommendation.skillz_changes.length > 0) {
    cursorY = addSectionTitle(doc, cursorY, 'Changes required by Skillz rules');
    cursorY = addGridTable(
      doc,
      cursorY,
      ['Skillz rule', 'Rule document', 'Change', 'Reason'],
      recommendation.skillz_changes.map((change) => {
        const rule = rulesById.get(change.rule_id);
        return [
          rule ? `${rule.rule_id} - ${rule.title}` : change.rule_id,
          rule?.document ?? 'Unknown',
          change.change,
          change.reason,
        ];
      }),
      { 0: 95, 1: 105 }
    );
  }

  const followUps: [string, string][] = [
    ...recommendation.conflicts.map((c): [string, string] => [
      `Conflict ${c.conflict_id} (${c.resolution === 'unresolved' ? 'unresolved' : 'resolved by Skillz'})`,
      `${c.description} [${c.finding_ids.join(', ')}]${
        c.governing_rule_ids.length ? ` - governed by ${c.governing_rule_ids.map((id) => skillzRuleLabel(id, rulesById)).join('; ')}` : ''
      }`,
    ]),
    ...recommendation.open_items.map((o): [string, string] => [
      o.rule_id ? `Follow-up (Skillz ${o.rule_id})` : 'Follow-up',
      o.description,
    ]),
    ...recommendation.skillz_check_issues.map((i): [string, string] => [
      `Skillz check ${i.rule_id}`,
      `${i.message}${i.term ? ` (term: "${i.term}")` : ''}`,
    ]),
  ];
  if (followUps.length > 0) {
    cursorY = addSectionTitle(doc, cursorY, 'Conflicts and follow-ups');
    cursorY = addKeyValueTable(doc, cursorY, followUps);
  }
  return cursorY;
}

function addSuggestionTrace(
  doc: jsPDF,
  cursorY: number,
  result: RequirementReviewResponse,
  rulesById: Map<string, SkillzRuleReference>
): number {
  const { findings } = result;
  const recommendation = result.final_recommendation;
  cursorY = addSectionTitle(doc, cursorY, `Why each change was suggested (${findings.length})`);
  if (findings.length === 0) {
    return addNote(
      doc,
      cursorY,
      result.completion.status === 'complete'
        ? 'No findings were detected for this review.'
        : 'This review did not complete, so no suggestions are available.'
    );
  }

  const contributionsById = new Map((recommendation?.contributions ?? []).map((c) => [c.finding_id, c]));
  findings.forEach((finding, index) => {
    const id = findingId(finding, index);
    const contribution = contributionsById.get(id);
    const skillzRule = skillzRuleFor(finding, rulesById);
    cursorY = ensureSpace(doc, cursorY, 90);
    cursorY = addKeyValueTable(
      doc,
      cursorY,
      [
        ['Treatment', treatmentLabel(contribution, recommendation, rulesById)],
        ['Effect on final text', contribution?.contribution],
        ['Reason', contribution?.reason],
        ['Why it was flagged', finding.explanation],
        ['Flagged wording', finding.evidence],
        ['What should change', finding.recommendation],
        ['Suggested rewrite', finding.suggested_rewrite],
        ['Rule applied', finding.rule],
        ['Source type', sourceKindLabel(finding, skillzRule)],
        ['Source document', sourceDocumentLabel(finding, skillzRule)],
        ['Rule text / excerpt', skillzRule?.text ?? finding.source_excerpt],
        ['Source link', finding.reference_url ?? skillzRule?.source_url],
      ],
      `Suggestion ${id} - ${categoryLabel(finding.category)} - ${finding.severity} severity - ${findingSourceLabel(finding)}`
    );
  });
  return cursorY;
}

function addSkillzRules(doc: jsPDF, cursorY: number, recommendation: FinalRecommendation | null | undefined): number {
  const rules = recommendation?.skillz_rules ?? [];
  if (rules.length === 0) return cursorY;
  cursorY = addSectionTitle(doc, cursorY, `Skillz rules referenced (${rules.length})`);
  return addGridTable(
    doc,
    cursorY,
    ['Rule', 'Title', 'Document', 'Rule text'],
    rules.map((rule) => [rule.rule_id, rule.title, rule.document, rule.text]),
    { 0: 60, 1: 105, 2: 105 }
  );
}

/** Renders one requirement's review result onto the given document, returning the new cursor Y. */
function renderSection(doc: jsPDF, section: ReviewPdfSection, cursorY: number): number {
  const heading = section.requirementTitle
    ? `${section.requirementId} - ${section.requirementTitle}`
    : section.requirementId;
  cursorY = addHeading(doc, heading, 'Requirement Review Report', cursorY);

  const recommendation = section.result.final_recommendation;
  const rulesById = new Map((recommendation?.skillz_rules ?? []).map((rule) => [rule.rule_id, rule]));

  cursorY = addReviewDetails(doc, cursorY, section);
  cursorY = addOriginalRequirement(doc, cursorY, section);
  cursorY = addScores(doc, cursorY, section.result);
  cursorY = addSuggestedChanges(doc, cursorY, recommendation, rulesById);
  cursorY = addSuggestionTrace(doc, cursorY, section.result, rulesById);
  cursorY = addSkillzRules(doc, cursorY, recommendation);
  return cursorY;
}

function addPageFooters(doc: jsPDF, label: string): void {
  const pageCount = doc.getNumberOfPages();
  const width = doc.internal.pageSize.getWidth();
  const height = doc.internal.pageSize.getHeight();
  for (let page = 1; page <= pageCount; page += 1) {
    doc.setPage(page);
    doc.setFont('helvetica', 'normal');
    doc.setFontSize(8);
    doc.setTextColor(120);
    const left = doc.splitTextToSize(pdfText(label), contentWidth(doc) - 80)[0] ?? '';
    doc.text(left, PAGE_MARGIN, height - 20);
    doc.text(`Page ${page} of ${pageCount}`, width - PAGE_MARGIN, height - 20, { align: 'right' });
    doc.setTextColor(0);
  }
}

function newDocument(): jsPDF {
  return new jsPDF({ unit: 'pt', format: 'letter' });
}

function timestampedFilename(prefix: string): string {
  const stamp = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
  const safePrefix = prefix.replace(/[^\w.-]+/g, '_').replace(/_+/g, '_') || 'review';
  return `${safePrefix}-${stamp}.pdf`;
}

// ---------------------------------------------------------------------------
// Public API
// ---------------------------------------------------------------------------

/** Builds a single requirement's review report. */
export function buildReviewPdf(section: ReviewPdfSection): jsPDF {
  const doc = newDocument();
  renderSection(doc, section, PAGE_MARGIN);
  addPageFooters(doc, `RadiaAI requirement review - ${section.requirementId}`);
  return doc;
}

/** Builds a consolidated report covering every reviewed requirement in a set. */
export function buildReviewSetPdf(sections: ReviewPdfSection[], details: ReviewSetPdfDetails = {}): jsPDF {
  const doc = newDocument();
  let cursorY = addHeading(
    doc,
    'Set Review - Consolidated Report',
    `${sections.length} requirement${sections.length === 1 ? '' : 's'} reviewed`,
    PAGE_MARGIN
  );
  cursorY = addKeyValueTable(doc, cursorY, [
    ['Set ID', details.setId],
    ['Source file', details.sourceFilename],
    ['Generated', new Date().toLocaleString()],
  ]);

  cursorY = addSectionTitle(doc, cursorY, 'Summary');
  addGridTable(
    doc,
    cursorY,
    ['#', 'Requirement', 'Overall', 'Score', 'Recommendation', 'Suggestions', 'Time taken'],
    sections.map((s, i) => [
      String(i + 1),
      s.requirementTitle ? `${s.requirementId}\n${s.requirementTitle}` : s.requirementId,
      s.result.overall,
      getReviewQualityScore(s.result.category_results).toFixed(1),
      s.result.final_recommendation
        ? RECOMMENDATION_STATUS_LABEL[s.result.final_recommendation.status]
        : 'Not generated',
      String(s.result.findings.length),
      s.result.duration_ms != null ? formatReviewDuration(s.result.duration_ms) : '-',
    ]),
    { 0: 24, 2: 62, 3: 40, 4: 80, 5: 62, 6: 58 }
  );

  sections.forEach((section) => {
    doc.addPage();
    renderSection(doc, section, PAGE_MARGIN);
  });
  addPageFooters(doc, `RadiaAI set review${details.setId ? ` - ${details.setId}` : ''}`);
  return doc;
}

/** Exports a single requirement's review result as a standalone PDF. */
export function exportReviewToPdf(section: ReviewPdfSection): void {
  buildReviewPdf(section).save(timestampedFilename(`review-${section.requirementId || 'requirement'}`));
}

/** Exports a consolidated PDF covering every reviewed requirement in a set. */
export function exportReviewSetToPdf(
  sections: ReviewPdfSection[],
  setName = 'set-review',
  details: ReviewSetPdfDetails = {}
): void {
  if (sections.length === 0) return;
  buildReviewSetPdf(sections, details).save(timestampedFilename(setName));
}
