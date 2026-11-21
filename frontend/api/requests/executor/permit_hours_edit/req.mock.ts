/** Reject changes because demonstration history is not persisted. */
export default async function mockRequest(): Promise<void> {
	throw new Error('Исправление часов недоступно в демонстрационном режиме');
}
