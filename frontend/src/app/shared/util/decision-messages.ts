import type { DecisionView } from '../../core/models/application.models';

/**
 * Customer-facing text of a decision: one message per reason code, falling back to the
 * decision's own customer_messages. Internal descriptions are never read.
 */
export function customerMessagesOf(decision: DecisionView): string[] {
  const fromCodes = decision.reason_codes.map((reason) => reason.customer_message).filter((m) => m !== '');
  const messages = fromCodes.length > 0 ? fromCodes : decision.customer_messages;
  return [...new Set(messages)];
}
