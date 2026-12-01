export default interface RemoveUserFromTaskRequest {
	assignment_id?: number;
	task_id: number;
	user_id: number;
	remove_reason?: string;
}
