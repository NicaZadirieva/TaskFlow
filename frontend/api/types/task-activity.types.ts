export interface TaskActivity {
	id: number;
	actor_id: number;
	actor_name: string;
	kind: 'estimation_failed' | 'status' | 'comment' | 'assigned' | 'removed' | 'reassigned';
	details: { from?: string | null; to?: string; text?: string; user_id?: number; name?: string; role?: string; reason?: string | null };
	created_at: string;
}
