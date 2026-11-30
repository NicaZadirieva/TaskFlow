export interface KnowledgeAnswer {
	id: number;
	text: string;
	created_by: number;
	created_at: string;
	is_client: boolean;
	client_name: string | null;
	client_job_title: string | null;
}
export interface KnowledgeQuestion {
	id: number;
	text: string;
	task_id: number | null;
	created_by: number;
	resolved: boolean;
	resolution_reason: string | null;
	accepted_answer_id: number | null;
	resolved_by: number | null;
	resolved_at: string | null;
	answers: KnowledgeAnswer[];
}
export interface Knowledge {
	creator: { name: string; role: import('./user.types').TenantRole };
	viewed: boolean;
	task_ids: number[];
	id: number;
	project_id: number;
	title: string;
	description: string;
	created_by: number;
	questions: KnowledgeQuestion[];
}
export interface KnowledgeContext {
	projectId: number;
	userId: number;
	role: import('./user.types').TenantRole;
	taskId?: number;
}
export interface AnswerInput {
	text: string;
	is_client: boolean;
	client_name?: string;
	client_job_title?: string;
}

export interface KnowledgeNotification {
	task_id: number;
	task_title: string;
	project_id: number;
	executor_id: number;
	executor_name: string;
	knowledge: { id: number; title: string }[];
}


export interface KnowledgeEvent {
	id: number;
	project_id: number;
	knowledge_id: number;
	knowledge_title: string;
	kind: 'knowledge_created' | 'knowledge_updated' | 'question_created' | 'question_resolved';
	actor_name: string;
	executor_name: string | null;
	question_id: number | null;
	created_at: string;
}
