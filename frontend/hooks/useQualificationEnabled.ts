'use client';

import { useEffect, useState } from 'react';
import getFitEstimateOptions from '@/api/requests/task/fit_estimate_options/client/req';

/** Show qualification only after server confirmation; old/unavailable backends stay compatible. */
export default function useQualificationEnabled(canEdit = true) {
	const [enabled, setEnabled] = useState(false);
	useEffect(() => {
		if (!canEdit) {
			return () => {};
		}
		const controller = new AbortController();
		getFitEstimateOptions(controller.signal).then((options) => {
			if (!controller.signal.aborted) {
				setEnabled(options.qualification_enabled === true);
			}
		}).catch(() => {
			if (!controller.signal.aborted) {
				setEnabled(false);
			}
		});
		return () => controller.abort();
	}, [canEdit]);
	return canEdit && enabled;
}
