import { Pipe, type PipeTransform } from '@angular/core';
import { APPLICATION_STATE_LABELS, type ApplicationState } from '../../core/models/enums';

/** Human label for an application state; unknown values pass through. */
@Pipe({ name: 'stateLabel' })
export class StateLabelPipe implements PipeTransform {
  transform(value: ApplicationState | string | null | undefined): string {
    if (value === null || value === undefined) {
      return '';
    }
    return Object.hasOwn(APPLICATION_STATE_LABELS, value)
      ? APPLICATION_STATE_LABELS[value as ApplicationState]
      : value;
  }
}
