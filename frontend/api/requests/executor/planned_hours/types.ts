export interface HoursNotification {
	assignment_id: number;
	task_id: number;
	title: string;
	description: string | null;
	user_name: string;
	role_in_task: string;
	planned: string;
	proposed: string | null;
	reason: string | null;
	status: 'assigned' | 'pending' | 'accepted' | 'meeting';
	review_id: number | null;
	version: number;
	can_dispute: boolean;
	can_decide: boolean;
	project_name: string | null;
	project_hours: string | null;
	proposed_project_hours: string | null;
	project_budget: string | null;
	proposed_project_budget: string | null;
}

export interface ProposeHours {
	task_id: number;
	version: number;
	hours: number;
	reason: string;
}

export interface DecideHours {
	task_id: number;
	review_id: number;
	decision: 'accepted' | 'meeting';
}
