export default interface ReassignedUserTaskRequest {
	assignment_id?: number;
	task_id: number;
	user_id: number;
	reassigned_reason?: string;
}
