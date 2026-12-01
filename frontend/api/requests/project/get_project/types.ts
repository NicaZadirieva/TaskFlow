import type { ProjectClient } from '../create_project/types';

export type ProjectSummary = {
	clients?: (ProjectClient & { name: string })[];
	id: number;
	name: string;
	description?: string | null;
	budget: string | number | null;
	budget_hours: string | number | null;
	deadline: string | null;
	progress: number;
	preliminary_estimate: string | number;
	tasks: {
		id: number;
		title: string;
		status: string;
		preliminary_estimate?: string | number;
		missing_knowledge_count?: number;
		knowledge_high_risk?: boolean;
	}[];
};
