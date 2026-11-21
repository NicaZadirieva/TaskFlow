import RequestError from '@/api/utils/error';

/** Export requires a backend; mock mode reports this instead of fabricating a workbook. */
export default async function getTaskExportMock(): Promise<Blob> {
	throw new RequestError('Для экспорта требуется подключение к серверу', 'MOCK');
}
