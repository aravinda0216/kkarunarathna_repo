import { TestBed } from '@angular/core/testing';
import { doc, must } from '../../features/applicant/apply/apply.fixtures';
import { ApplicantDocumentsComponent } from './applicant-documents.component';
import type { DocumentUpload } from './document-checklist.component';

describe('ApplicantDocumentsComponent', () => {
  function render(
    documents: ReturnType<typeof doc>[],
    busyId: string | null = null,
  ): { root: HTMLElement; uploads: DocumentUpload[]; detect: () => void } {
    const fixture = TestBed.createComponent(ApplicantDocumentsComponent);
    fixture.componentRef.setInput('documents', documents);
    fixture.componentRef.setInput('busyId', busyId);
    const uploads: DocumentUpload[] = [];
    fixture.componentInstance.upload.subscribe((u) => uploads.push(u));
    fixture.detectChanges();
    return { root: fixture.nativeElement as HTMLElement, uploads, detect: () => fixture.detectChanges() };
  }

  it('shows status text with an icon and an Upload control only for PENDING rows', () => {
    const { root } = render([
      doc('D1', 'ID proof', 'PENDING'),
      doc('D2', 'Address proof', 'UPLOADED'),
      doc('D3', 'Income proof', 'VERIFIED'),
    ]);
    const rows = Array.from(root.querySelectorAll('li.doc'));
    expect(rows.map((r) => r.querySelector('.chip-text')?.textContent)).toEqual([
      'Pending',
      'Uploaded',
      'Verified',
    ]);
    expect(rows.every((r) => r.querySelector('mat-icon') !== null)).toBe(true);
    const buttons = root.querySelectorAll('button');
    expect(buttons).toHaveLength(1);
    expect(buttons[0]?.textContent?.trim()).toBe('Upload');
    expect(buttons[0]?.getAttribute('aria-label')).toBe('Upload ID proof');
  });

  it('shows the reason and a Re-upload control on REJECTED rows', () => {
    const { root } = render([doc('D1', 'Address proof', 'REJECTED', 'Rent agreement expired')]);
    expect(root.querySelector('.doc-reason')?.textContent).toContain('Rent agreement expired');
    expect(root.querySelector('button')?.textContent?.trim()).toBe('Re-upload');
  });

  it('emits the chosen file with its document', () => {
    const { root, uploads } = render([doc('D1', 'ID proof', 'PENDING')]);
    const input = must(root.querySelector<HTMLInputElement>('input[type="file"]'));
    const file = new File(['x'], 'id.pdf', { type: 'application/pdf' });
    Object.defineProperty(input, 'files', { value: { item: () => file } });
    input.dispatchEvent(new Event('change'));
    expect(uploads).toHaveLength(1);
    expect(uploads[0]?.file.name).toBe('id.pdf');
    expect(uploads[0]?.document.id).toBe('D1');
  });

  it('disables the busy row while its upload is in flight', () => {
    const { root } = render([doc('D1', 'ID proof', 'PENDING')], 'D1');
    const button = must(root.querySelector('button'));
    expect(button.disabled).toBe(true);
    expect(button.textContent).toContain('Uploading');
  });

  it('shows a note when there are no documents', () => {
    const { root } = render([]);
    expect(root.textContent).toContain('No documents are needed');
  });

  it('opens the file picker when the Upload button is clicked', () => {
    const { root } = render([doc('D1', 'ID proof', 'PENDING')]);
    const input = must(root.querySelector<HTMLInputElement>('input[type="file"]'));
    const open = vi.spyOn(input, 'click').mockImplementation(() => undefined);
    must(root.querySelector<HTMLButtonElement>('button')).click();
    expect(open).toHaveBeenCalledTimes(1);
  });
});
