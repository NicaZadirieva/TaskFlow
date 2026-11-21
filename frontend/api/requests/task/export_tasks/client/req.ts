import RequestError from '@/api/utils/error';
import getBackendUrl from '@/utils/getBackendUrl';
import parseErrorMessage from '@/utils/parseErrorMessage';
import isMockEnabled from '@/utils/isMockEnabled';
import { toTaskApiSearch } from '../../get_tasks/toTaskApiSearch';
import getTaskExportMock from '../req.mock';
import type { TaskExportFormat } from '@/utils/taskExport';

/** Requests a server-generated CSV/XLSX for the current page; throws on network or API errors. */
export default async function getTaskExport(
	search: URLSearchParams,
	format: TaskExportFormat
): Promise<Blob> {
	if (isMockEnabled()) {
		return getTaskExportMock();
	}
	const params = toTaskApiSearch(search);
	params.set('format', format);
	let response: Response;
	try {
		response = await fetch(`${getBackendUrl()}/task/export?${params}`, {
			credentials: 'include',
			headers: {
				Accept: format === 'csv'
					? 'text/csv'
					: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
			}
		});
	} catch {
		throw new RequestError('Ошибка сети', 'NETWORK');
	}
	if (!response.ok) {
		throw new RequestError(
			await parseErrorMessage(response, `HTTP ${response.status}`),
			response.status
		);
	}
	return response.blob();
}
