import { TestBed } from '@angular/core/testing';
import type { DocumentView } from '../../core/models/application.models';
import type { DocumentStatus } from '../../core/models/enums';
import { DocumentChecklistComponent, type DocumentUpload } from './document-checklist.component';

function doc(id: string, status: DocumentStatus, reason: string | null = null): DocumentView {
  return {
    id,
    application_id: 'APP-1',
    document_type: 'ADDRESS_PROOF',
    label: `Doc ${id}`,
    position: 1,
    status,
    filename: null,
    content_type: null,
    size_bytes: null,
    uploaded_at: null,
    rejection_reason: reason,
    reviewed_by: null,
    reviewed_at: null,
  };
}

function setup(documents: DocumentView[], uploadEnabled = true) {
  const fixture = TestBed.createComponent(DocumentChecklistComponent);
  fixture.componentRef.setInput('documents', documents);
  fixture.componentRef.setInput('uploadEnabled', uploadEnabled);
  const emitted: DocumentUpload[] = [];
  fixture.componentInstance.upload.subscribe((u) => emitted.push(u));
  fixture.detectChanges();
  return { fixture, el: fixture.nativeElement as HTMLElement, emitted };
}

describe('DocumentChecklistComponent', () => {
  it('shows each document with a text status', () => {
    const { el } = setup([
      doc('1', 'PENDING'),
      doc('2', 'UPLOADED'),
      doc('3', 'VERIFIED'),
      doc('4', 'REJECTED', 'Blurry scan'),
    ]);
    const statuses = Array.from(el.querySelectorAll('.chip-text')).map((n) => n.textContent);
    expect(statuses).toEqual(['Pending upload', 'Uploaded', 'Verified', 'Rejected']);
    expect(el.querySelector('.row-reason')?.textContent).toBe('Blurry scan');
  });

  it('offers upload only for pending and rejected documents', () => {
    const { el } = setup([doc('1', 'PENDING'), doc('2', 'UPLOADED'), doc('4', 'REJECTED')]);
    const labels = Array.from(el.querySelectorAll('button')).map((b) => b.textContent?.trim());
    expect(labels).toEqual(['Upload', 'Re-upload']);
  });

  it('hides upload when disabled', () => {
    const { el } = setup([doc('1', 'PENDING')], false);
    expect(el.querySelector('button')).toBeNull();
  });

  it('emits the chosen file', () => {
    const { el, emitted } = setup([doc('1', 'PENDING')]);
    const input = el.querySelector<HTMLInputElement>('input[type="file"]');
    const file = new File(['x'], 'proof.pdf', { type: 'application/pdf' });
    Object.defineProperty(input, 'files', { value: { item: () => file }, configurable: true });
    input?.dispatchEvent(new Event('change'));
    expect(emitted.length).toBe(1);
    expect(emitted[0]?.file).toBe(file);
    expect(emitted[0]?.document.id).toBe('1');
  });

  it('ignores a cancelled file picker', () => {
    const { el, emitted } = setup([doc('1', 'PENDING')]);
    const input = el.querySelector<HTMLInputElement>('input[type="file"]');
    Object.defineProperty(input, 'files', { value: { item: () => null }, configurable: true });
    input?.dispatchEvent(new Event('change'));
    expect(emitted).toEqual([]);
  });

  it('opens the picker from the button', () => {
    const { el } = setup([doc('1', 'PENDING')]);
    const input = el.querySelector<HTMLInputElement>('input[type="file"]');
    const click = vi.spyOn(input as HTMLInputElement, 'click');
    el.querySelector('button')?.click();
    expect(click).toHaveBeenCalled();
  });
});
