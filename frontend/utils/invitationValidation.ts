/** Validate registration names using the invitation page's 2–100 character requirement. */
export function isInvitationNameValid(value = ''): boolean {
	const length = Array.from(value.trim()).length;
	return length >= 2 && length <= 100;
}

/** Match both the schema minimum and the service's 72-byte UTF-8 password limit. */
export function isInvitationPasswordValid(value = ''): boolean {
	return (
		Array.from(value).length >= 8 &&
		new TextEncoder().encode(value).length <= 72
	);
}

/** Estimate password variety for guidance; this score is not an acceptance requirement. */
export function invitationPasswordStrength(value = ''): number {
	if (!value) {
		return 0;
	}
	const length = Array.from(value).length;
	const hasNumber = Array.from(value).some(
		(char) => char >= '0' && char <= '9'
	);
	const mixedCase =
		value.toLowerCase() !== value && value.toUpperCase() !== value;
	return Math.min(3, 1 + Number(length >= 12) + Number(hasNumber && mixedCase));
}
