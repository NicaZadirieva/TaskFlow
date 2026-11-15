/**
 * Приводит значение к конечному числу (finite number) либо к значению по умолчанию.
 */
export default function toNum(value: unknown, fallback = 0): number {
	if (value == null) {
		return fallback;
	}

	let n: number;
	if (typeof value === 'number') {
		n = value;
	} else if (typeof value === 'string') {
		n = Number(value);
	} else {
		return fallback;
	}

	return Number.isFinite(n) ? n : fallback;
}
