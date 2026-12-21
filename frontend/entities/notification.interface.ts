export interface Notification {
	id: number;
	project_id: number | null;
	notification_type: string;
	title: string;
	payload: Record<string, unknown> | null;
	status: 'open' | 'resolved' | 'cancelled' | string;
	view_at: string | null;
	sent_at: string | null;
	created_at: string;
	resolved_at: string | null;
}
