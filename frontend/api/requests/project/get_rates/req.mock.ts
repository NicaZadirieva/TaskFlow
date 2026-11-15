import type { ProjectRate } from '@/api/types/project-rate.types';

/** Returns the empty project rate list used by demo mode. */
export async function getProjectRates(): Promise<ProjectRate[]> {
	return [];
}
