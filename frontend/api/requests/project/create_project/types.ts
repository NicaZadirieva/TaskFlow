export type ProjectClient = {
	user_id: number;
	importance: 'primary' | 'secondary';
	job_title?: string | null;
	contact_topics?: string | null;
	phone?: string | null;
	contact_time?: string | null;
};

export type CreateProjectRequest = {
	name: string;
	description?: string | null;
	budget?: number | null;
	budget_hours?: number | null;
	deadline?: string | null;
	client_id?: number | null;
	clients?: ProjectClient[];
};
export type CreateProjectResponse = { id: number };
