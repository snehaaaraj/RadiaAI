// @vitest-environment node
import { createRequire } from 'node:module';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import * as pdfjs from 'pdfjs-dist/legacy/build/pdf.mjs';
import type { jsPDF } from 'jspdf';
import type { RequirementReviewResponse, ReviewFinding } from '@/types/api';
import { buildReviewPdf, buildReviewSetPdf, pdfText, splitRequirementFields } from './reviewPdfExport';

// Real font metrics so measured text widths match what a PDF viewer draws.
const STANDARD_FONTS = path
  .join(path.dirname(createRequire(import.meta.url).resolve('pdfjs-dist/package.json')), 'standard_fonts')
  .replace(/\\/g, '/');

const LONG_SENTENCE =
  'The flight management system shall display the computed fuel reserve to the crew within ≤ 2 seconds → after ' +
  'any change to the active flight plan, including route, altitude and speed constraints entered by the crew.';

function finding(overrides: Partial<ReviewFinding>): ReviewFinding {
  return {
    finding_id: 'F1',
    source_type: 'standard',
    category: 'Language',
    reviewer: 'language',
    severity: 'Medium',
    pass_fail: 'Fail',
    status: 'Revision Recommended',
    rule: 'Avoid vague terms',
    explanation: `The phrase "as appropriate" is ambiguous. ${LONG_SENTENCE}`,
    evidence: 'as appropriate',
    recommendation: 'Replace "as appropriate" with a measurable condition.',
    reference: 'INCOSE-R7',
    reference_title: 'INCOSE Guide for Writing Requirements',
    reference_url: 'https://contoso.sharepoint.com/sites/eng/Shared%20Documents/INCOSE_Guide_for_Writing_Requirements_v4.pdf',
    suggested_rewrite: null,
    source_page: 12,
    source_section: null,
    source_excerpt: 'Avoid vague terms such as "as appropriate".',
    source_chunk_id: null,
    ...overrides,
  } as ReviewFinding;
}

const result: RequirementReviewResponse = {
  review_id: 'rev-123',
  overall: 'Revision Recommended',
  completion: { status: 'complete', reason: null, message: '' },
  category_results: [
    { category: 'language', status: 'Revision Recommended', score: 6 },
    { category: 'certification', status: 'Acceptable', score: 10 },
  ],
  findings: [
    finding({}),
    finding({
      finding_id: 'F2',
      source_type: 'skillz_rule',
      category: 'Structure',
      rule: 'SKZ-12',
      reference: 'SKZ-12',
      reference_title: 'Use shall for requirements',
      reference_url: null,
      source_page: null,
      source_excerpt: null,
    }),
  ],
  determinism: {
    reviewer_bundle_version: '1',
    prompt_versions: {},
    standards_versions: {},
    config_hash: 'x',
    config_snapshot: { temperature: 0, max_tokens: 1, retrieval_top_k: 1 },
  },
  requirement_text:
    `Title: Fuel reserve display\n\nDescription: The system shall display fuel reserve as appropriate.\n\nRationale: ${LONG_SENTENCE}`,
  duration_ms: 42_000,
  final_recommendation: {
    status: 'ready',
    original_description: 'The system shall display fuel reserve as appropriate.',
    recommended_description: 'The system shall display the fuel reserve within 2 seconds of a flight plan change.',
    summary: 'Replaced a vague term with a measurable condition.',
    skillz_status: 'applied',
    skillz_status_message: 'Skillz rules applied',
    skillz_package: 'Avionics Skillz',
    skillz_revision: '3',
    skillz_content_hash: null,
    skillz_source_url: null,
    contributions: [
      { finding_id: 'F1', status: 'applied', contribution: 'Added a 2 second limit.', reason: 'Measurable.', overridden_by_rule_ids: [], duplicate_of: null, conflict_id: null },
      { finding_id: 'F2', status: 'overridden', contribution: 'None.', reason: 'Skillz wins.', overridden_by_rule_ids: ['SKZ-12'], duplicate_of: null, conflict_id: null },
    ],
    skillz_changes: [{ rule_id: 'SKZ-12', change: 'Kept "shall".', reason: 'Mandatory keyword.' }],
    conflicts: [],
    open_items: [],
    skillz_rules: [
      {
        rule_id: 'SKZ-12',
        title: 'Use shall for requirements',
        document: 'Requirements Writing Skillz.docx',
        text: 'Every requirement shall use "shall".',
        source_url: null,
        source_type: 'skillz_rule',
        authority_level: 1,
      },
    ],
    skillz_check_issues: [],
    failure_message: '',
    prompt_version: '1',
  },
};

async function readPdf(doc: jsPDF) {
  const pdf = await pdfjs.getDocument({
    data: new Uint8Array(doc.output('arraybuffer')),
    standardFontDataUrl: `${STANDARD_FONTS}/`,
    verbosity: 0,
  }).promise;
  const items: { str: string; right: number }[] = [];
  for (let n = 1; n <= pdf.numPages; n += 1) {
    const content = await (await pdf.getPage(n)).getTextContent();
    for (const item of content.items) {
      if ('str' in item && item.str.trim()) items.push({ str: item.str, right: item.transform[4] + item.width });
    }
  }
  return { items, text: items.map((i) => i.str).join(' ').replace(/\s+/g, ' ') };
}

function expectWithinPage(doc: jsPDF, items: { str: string; right: number }[]) {
  const limit = doc.internal.pageSize.getWidth() - 40 + 1;
  const overflowing = items.filter((item) => item.right > limit);
  expect(overflowing).toEqual([]);
}

describe('review PDF export', () => {
  it('includes the original requirement, scores, changes and their Skillz / SharePoint sources within the page', async () => {
    const doc = buildReviewPdf({ requirementId: 'REQ-1', requirementTitle: 'Fuel reserve display', result });
    const { items, text } = await readPdf(doc);

    for (const expected of [
      'Original requirement',
      'Fuel reserve display',
      'The system shall display fuel reserve as appropriate.',
      'Rationale',
      'Score - overall',
      'Language',
      '6.0 / 10',
      'Suggested changes',
      'within 2 seconds of a flight plan change',
      'Why each change was suggested (2)',
      'Standards document (SharePoint)',
      'INCOSE Guide for Writing Requirements [INCOSE-R7], page 12',
      'Skillz rule document',
      'Requirements Writing Skillz.docx',
      'Overridden by Skillz - Skillz SKZ-12',
      'Skillz rules referenced (1)',
      'Time taken',
    ]) {
      expect(text).toContain(expected);
    }
    expect(text).toContain('<= 2 seconds -> after');
    expectWithinPage(doc, items);
  });

  it('builds a set report with a summary and a full section for every review', async () => {
    const doc = buildReviewSetPdf(
      [
        { requirementId: 'REQ-1', requirementTitle: 'Fuel reserve display', result },
        { requirementId: 'REQ-2', requirementTitle: LONG_SENTENCE, result: { ...result, review_id: 'rev-456' } },
      ],
      { setId: 'set-abc', sourceFilename: 'spec.pdf' }
    );
    const { items, text } = await readPdf(doc);
    expect(text).toContain('Set ID set-abc');
    expect(text).toContain('rev-123');
    expect(text).toContain('rev-456');
    expect(text.match(/Original requirement/g)).toHaveLength(2);
    expectWithinPage(doc, items);
  });
});

describe('pdfText', () => {
  it('keeps Windows-1252 punctuation and replaces symbols the PDF font cannot draw', () => {
    expect(pdfText('“a” – b… ≥ c → d\u2011e\u200Bf')).toBe('“a” – b… >= c -> d-ef');
    expect(pdfText('漢')).toBe('?');
  });
});

describe('splitRequirementFields', () => {
  it('splits labelled text and treats unlabelled text as the description', () => {
    expect(splitRequirementFields('Title: T\n\nDescription: D\nline 2\n\nRationale: R')).toEqual({
      title: 'T',
      description: 'D\nline 2',
      rationale: 'R',
    });
    expect(splitRequirementFields('Just a pasted requirement.')).toEqual({ description: 'Just a pasted requirement.' });
  });
});
