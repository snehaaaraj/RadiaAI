import { beforeEach, describe, expect, it, vi } from 'vitest';

const { getDocumentMock } = vi.hoisted(() => ({
  getDocumentMock: vi.fn(),
}));

vi.mock('pdfjs-dist', () => ({
  GlobalWorkerOptions: {},
  getDocument: getDocumentMock,
}));

import { parseRequirementsFromPdf } from './pdfRequirementParser';

describe('parseRequirementsFromPdf', () => {
  beforeEach(() => {
    getDocumentMock.mockReset();
  });

  it('parses WR-SYSR requirements from Jama exports with Title before Rationale', async () => {
    const extractedText = [
      '2.1.1 WR-SYSR-9182 EPS: Main Electrical Power Generation, Oil Level Indicator',
      'The main electrical power generation shall have means to visually inspect oil level.',
      'ID WR-SYSR-9182 Relationship Missing Downstream Status Status Draft Release Rev --',
      'Assigned To Title EPS: Main Electrical Power Generation, Oil Level Indicator',
      'Rationale Maintenance crew need to check oil quantity.',
      '3.1 WR-SYSR-9037 EPS: Main Electrical Power Generation, Number of Channels',
      'The main electrical power generation shall have four channels.',
      'ID WR-SYSR-9037 Relationship Missing Downstream Status Status Draft Release Rev --',
      'Assigned To Title EPS: Main Electrical Power Generation, Number of Channels',
      'Rationale Independent generation sources from each main engine.',
    ].join(' ');

    getDocumentMock.mockReturnValue({
      promise: Promise.resolve({
        numPages: 1,
        getPage: async () => ({
          getTextContent: async () => ({
            items: [{ str: extractedText }],
          }),
        }),
      }),
    });

    const file = new File(['%PDF'], 'system-requirements.pdf');
    Object.defineProperty(file, 'arrayBuffer', { value: async () => new ArrayBuffer(0) });
    const requirements = await parseRequirementsFromPdf(file);

    expect(requirements.map(({ id, title }) => ({ id, title }))).toEqual([
      {
        id: 'WR-SYSR-9182',
        title: 'EPS: Main Electrical Power Generation, Oil Level Indicator',
      },
      {
        id: 'WR-SYSR-9037',
        title: 'EPS: Main Electrical Power Generation, Number of Channels',
      },
    ]);
  });
});
