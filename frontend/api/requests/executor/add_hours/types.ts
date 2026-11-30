export interface AddHoursRequest {
	id: number;
	task_id: number;
	user_id: number;
	today_hours_to_add: number;
	comment?: string;
	local_started_at?: string;
}
