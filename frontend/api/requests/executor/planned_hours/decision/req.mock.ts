/** Estimate reviews need a connected backend. */
export default async function decisionMock(): Promise<void> {
	throw new Error('Согласование часов недоступно в демонстрационном режиме');
}
