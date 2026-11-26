/** Preserve HTTP status without exposing invitation data or backend responses. */
export default class InvitationAcceptanceError extends Error {
	constructor(
		public readonly status: number,
		message: string
	) {
		super(message);
		this.name = 'InvitationAcceptanceError';
	}
}
