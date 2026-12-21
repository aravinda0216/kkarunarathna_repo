import { TestBed } from '@angular/core/testing';
import type { TimelineEntry } from '../../../core/models/application.models';
import type { ApplicationState } from '../../../core/models/enums';
import { StatusTimelineComponent } from './status-timeline.component';

function entries(...states: ApplicationState[]): TimelineEntry[] {
  return states.map((state, index) => ({
    from_state: index === 0 ? null : (states[index - 1] ?? null),
    to_state: state,
    business_date: '2026-12-07',
    changed_at: `2026-12-07T10:4${index}:00Z`,
  }));
}

function render(timeline: TimelineEntry[]): HTMLElement {
  const fixture = TestBed.createComponent(StatusTimelineComponent);
  fixture.componentRef.setInput('entries', timeline);
  fixture.detectChanges();
  return fixture.nativeElement as HTMLElement;
}

function steps(root: HTMLElement): { label: string; cls: string }[] {
  return Array.from(root.querySelectorAll('li')).map((li) => ({
    label: li.querySelector('.label')?.textContent?.trim() ?? '',
    cls: li.className,
  }));
}

describe('StatusTimelineComponent', () => {
  it('lists the states passed through with times, marks the last as current, then upcoming steps', () => {
    const root = render(entries('SUBMITTED', 'SCORED', 'DOCS_PENDING'));
    expect(steps(root)).toEqual([
      { label: 'Submitted', cls: 'done' },
      { label: 'Scored', cls: 'done' },
      { label: 'Documents pending', cls: 'current' },
      { label: 'Documents verified', cls: 'todo' },
      { label: 'Approved', cls: 'todo' },
      { label: 'Disbursed', cls: 'todo' },
      { label: 'Active', cls: 'todo' },
    ]);
    expect(root.querySelector('[aria-current="step"]')?.textContent).toContain('Documents pending');
    expect(root.querySelectorAll('li')[0]?.textContent).toContain('7 Dec 2026, 10:40 UTC');
    expect(root.querySelectorAll('li')[3]?.textContent).toContain('Not yet reached');
  });

  it('adds no upcoming steps after a declined application', () => {
    const root = render(entries('SUBMITTED', 'SCORED', 'AUTO_REJECTED'));
    expect(steps(root).map((s) => s.label)).toEqual(['Submitted', 'Scored', 'Auto rejected']);
  });

  it('only lists steps beyond the furthest one reached', () => {
    const root = render(entries('SUBMITTED', 'APPROVED'));
    expect(steps(root).map((s) => s.label)).toEqual(['Submitted', 'Approved', 'Disbursed', 'Active']);
  });
});
