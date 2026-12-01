export interface TaskActivity {
	id: number;
	actor_id: number;
	actor_name: string;
	kind:
		| 'planned_hours_review'
		| 'hours_added'
		| 'hours_corrected'
		| 'estimation_failed'
		| 'estimation_failed_cleared'
		| 'status'
		| 'comment'
		| 'assigned'
		| 'removed'
		| 'reassigned';
	details: {
		local_started_at?: string;
		from_local_started_at?: string | null;
		base?: string;
		status?: 'pending' | 'accepted' | 'meeting';
		hours?: string;
		edit_allowed?: boolean;
		from?: string | null;
		to?: string;
		text?: string;
		user_id?: number;
        assignment_id?: number;
		name?: string;
		role?: string;
		reason?: string | null;
	};
	can_allow_hours_edit?: boolean;
	can_edit_hours?: boolean;
	created_at: string;
}
