import { type ComponentFixture, TestBed } from '@angular/core/testing';
import type { DocumentView } from '../../core/models/application.models';
import type { DocumentStatus } from '../../core/models/enums';
import { DocumentReviewTableComponent } from './document-review-table.component';

function document(id: string, label: string, status: DocumentStatus): DocumentView {
  return {
    id,
    application_id: 'APP-000011',
    document_type: label.toUpperCase(),
    label,
    position: 1,
    status,
    filename: status === 'PENDING' ? null : `${label}.pdf`,
    content_type: status === 'PENDING' ? null : 'application/pdf',
    size_bytes: status === 'PENDING' ? null : 20480,
    uploaded_at: status === 'PENDING' ? null : '2026-12-11T10:00:00Z',
    rejection_reason: status === 'REJECTED' ? 'Photo is blurred' : null,
    reviewed_by: null,
    reviewed_at: null,
  };
}

const DOCUMENTS: readonly DocumentView[] = [
  document('d1', 'PAN card', 'UPLOADED'),
  document('d2', 'Salary slip', 'VERIFIED'),
  document('d3', 'Bank statement', 'REJECTED'),
  document('d4', 'Address proof', 'PENDING'),
];

describe('DocumentReviewTableComponent', () => {
  let fixture: ComponentFixture<DocumentReviewTableComponent>;
  let root: HTMLElement;

  beforeEach(() => {
    fixture = TestBed.createComponent(DocumentReviewTableComponent);
    fixture.componentRef.setInput('documents', DOCUMENTS);
    fixture.componentRef.setInput('busy', false);
    root = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();
  });

  const button = (name: string): HTMLButtonElement =>
    root.querySelector(`button[aria-label="${name}"]`) as HTMLButtonElement;

  it('shows one row per document with its status text', () => {
    const rows = root.querySelectorAll('tbody tr');
    expect(rows.length).toBe(4);
    expect(rows[0]?.textContent).toContain('Uploaded');
    expect(rows[1]?.textContent).toContain('Verified');
    expect(rows[2]?.textContent).toContain('Rejected');
    expect(rows[2]?.textContent).toContain('Photo is blurred');
    expect(rows[3]?.textContent).toContain('Pending');
  });

  it('enables Verify and Reject only for an Uploaded document', () => {
    expect(button('Verify PAN card').disabled).toBe(false);
    expect(button('Reject PAN card').disabled).toBe(false);
    for (const label of ['Salary slip', 'Bank statement', 'Address proof']) {
      expect(button(`Verify ${label}`).disabled).toBe(true);
      expect(button(`Reject ${label}`).disabled).toBe(true);
    }
  });

  it('disables every action while a request is running', () => {
    fixture.componentRef.setInput('busy', true);
    fixture.detectChanges();
    expect(button('Verify PAN card').disabled).toBe(true);
  });

  it('emits the document when Verify or Reject is clicked', () => {
    const verified: DocumentView[] = [];
    const rejected: DocumentView[] = [];
    fixture.componentInstance.verify.subscribe((d) => verified.push(d));
    fixture.componentInstance.reject.subscribe((d) => rejected.push(d));
    button('Verify PAN card').click();
    button('Reject PAN card').click();
    expect(verified.map((d) => d.id)).toEqual(['d1']);
    expect(rejected.map((d) => d.id)).toEqual(['d1']);
  });
});
