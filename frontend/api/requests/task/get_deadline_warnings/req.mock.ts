import type { TaskDeadlineWarning } from './types';

/** Returns an empty notification list in mock mode. */
export default async function getDeadlineWarningsMock(): Promise<TaskDeadlineWarning[]> {
	return [];
}
