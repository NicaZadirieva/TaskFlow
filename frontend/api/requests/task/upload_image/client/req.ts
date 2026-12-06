import RequestError from '@/api/utils/error';
import getBackendUrl from '@/utils/getBackendUrl';
import parseErrorMessage from '@/utils/parseErrorMessage';

export default async function uploadTaskImage(
	taskId: number,
	image: File
): Promise<string> {
	const body = new FormData();
	body.append('image', image);
	let response: Response;
	try {
		response = await fetch(`${getBackendUrl()}/task/${taskId}/images`, {
			method: 'POST',
			credentials: 'include',
			body
		});
	} catch {
		throw new RequestError('Ошибка сети', 'NETWORK');
	}
	if (!response.ok) {
		throw new RequestError(
			await parseErrorMessage(response, response.statusText),
			response.status
		);
	}
	return ((await response.json()) as { url: string }).url;
}
