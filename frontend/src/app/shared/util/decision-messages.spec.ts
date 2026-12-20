import { detail } from '../../features/applicant/apply/apply.fixtures';
import { customerMessagesOf } from './decision-messages';

describe('customerMessagesOf', () => {
  it('returns each reason code customer message and never the internal description', () => {
    const messages = customerMessagesOf(detail().decision);
    expect(messages).toEqual(['Good news: your application meets our lending criteria.']);
    expect(messages.join(' ')).not.toContain('INTERNAL');
  });

  it('falls back to customer_messages when there are no reason codes', () => {
    const decision = { ...detail().decision, reason_codes: [], customer_messages: ['Fallback text'] };
    expect(customerMessagesOf(decision)).toEqual(['Fallback text']);
  });

  it('lists several reason codes in order without duplicates', () => {
    const base = detail().decision;
    const code = (id: string, text: string) => ({ code: id, customer_message: text, internal_description: 'x' });
    const decision = { ...base, reason_codes: [code('A', 'One'), code('B', 'Two'), code('C', 'One')] };
    expect(customerMessagesOf(decision)).toEqual(['One', 'Two']);
  });
});
