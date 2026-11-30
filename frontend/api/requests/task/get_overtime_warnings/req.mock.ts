import type { ProjectOvertimeWarning } from './types';

/** Returns no overtime alerts when demo work has no dated time entries. */
export default async function getOvertimeWarningsMock(): Promise<
	ProjectOvertimeWarning[]
> {
	return [];
}
