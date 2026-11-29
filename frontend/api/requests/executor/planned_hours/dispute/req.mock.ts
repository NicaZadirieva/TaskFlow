/** Estimate reviews need a connected backend. */
export default async function disputeMock(): Promise<void> {
	throw new Error('Согласование часов недоступно в демонстрационном режиме');
}
