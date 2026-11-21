export type ProjectSummary = {
	id: number;
	name: string;
	budget: string | number | null;
	budget_hours: string | number | null;
	deadline: string | null;
	progress: number;
	preliminary_estimate: string | number;
	tasks: { id: number; title: string; status: string }[];
};
