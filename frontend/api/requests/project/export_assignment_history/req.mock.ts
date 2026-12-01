import RequestError from '@/api/utils/error';

/** Reports that a backend connection is required for history export. */
export default async function getExportMock(): Promise<Blob> {
	throw new RequestError('Для экспорта требуется подключение к серверу', 'MOCK');
}
