export interface TaskActivity {
	id: number;
	actor_id: number;
	actor_name: string;
	kind:
		| 'hours_added'
		| 'hours_corrected'
		| 'estimation_failed'
		| 'status'
		| 'comment'
		| 'assigned'
		| 'removed'
		| 'reassigned';
	details: {
		hours?: string;
		edit_allowed?: boolean;
		from?: string | null;
		to?: string;
		text?: string;
		user_id?: number;
		name?: string;
		role?: string;
		reason?: string | null;
	};
	can_allow_hours_edit?: boolean;
	can_edit_hours?: boolean;
	created_at: string;
}
