import type { FitEstimateOptions } from './types';

/** Keep qualification hidden while automatic fitting is unavailable in demo mode. */
export default function getFitEstimateOptionsMock(): FitEstimateOptions {
	return { qualification_enabled: false };
}
