/** Reject changes to clients in the read-only demo. */
export default async function saveProjectClientsMock(): Promise<never> {
	throw new Error('Изменение клиентов недоступно в деморежиме');
}
