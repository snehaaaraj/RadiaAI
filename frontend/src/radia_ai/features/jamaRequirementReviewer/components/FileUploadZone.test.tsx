import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { FileUploadZone } from './FileUploadZone';

// pdfjs needs browser-only globals (DOMMatrix) at import time; these tests only read .txt files.
vi.mock('pdfjs-dist', () => ({ GlobalWorkerOptions: {}, getDocument: vi.fn() }));

const label = 'Upload a requirement';

function textFile() {
  return Object.assign(new File(['The aircraft shall fly.'], 'spec.txt'), {
    text: vi.fn().mockResolvedValue('The aircraft shall fly.'),
  });
}

describe('FileUploadZone - disabled', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('ignores clicks, keys and dropped files while disabled', () => {
    const pickerClick = vi.spyOn(HTMLInputElement.prototype, 'click');
    const onFileContent = vi.fn();
    render(<FileUploadZone accept=".txt" label={label} onFileContent={onFileContent} disabled />);
    const zone = screen.getByRole('button', { name: label });
    expect(zone).toHaveAttribute('aria-disabled', 'true');
    expect(zone).toHaveAttribute('tabindex', '-1');

    fireEvent.click(zone);
    fireEvent.keyDown(zone, { key: 'Enter' });
    expect(pickerClick).not.toHaveBeenCalled();

    const file = textFile();
    // The drop is still cancelled so the browser does not open the file instead.
    expect(fireEvent.drop(zone, { dataTransfer: { files: [file] } })).toBe(false);
    expect(file.text).not.toHaveBeenCalled();
    expect(onFileContent).not.toHaveBeenCalled();
  });

  it('still opens the picker and reads dropped files when enabled', async () => {
    const pickerClick = vi.spyOn(HTMLInputElement.prototype, 'click');
    const onFileContent = vi.fn();
    render(<FileUploadZone accept=".txt" label={label} onFileContent={onFileContent} />);
    const zone = screen.getByRole('button', { name: label });

    fireEvent.click(zone);
    expect(pickerClick).toHaveBeenCalledTimes(1);

    fireEvent.drop(zone, { dataTransfer: { files: [textFile()] } });
    await waitFor(() => expect(onFileContent).toHaveBeenCalledWith(expect.any(String), 'spec.txt'));
  });

  it('locks the remove button of a loaded file while disabled', () => {
    const onClear = vi.fn();
    const props = { accept: '.txt', label, onFileContent: vi.fn(), filename: 'spec.txt', onClear };
    const view = render(<FileUploadZone {...props} disabled />);
    expect(screen.getByRole('button', { name: 'remove file' })).toBeDisabled();

    view.rerender(<FileUploadZone {...props} />);
    fireEvent.click(screen.getByRole('button', { name: 'remove file' }));
    expect(onClear).toHaveBeenCalledTimes(1);
  });
});
